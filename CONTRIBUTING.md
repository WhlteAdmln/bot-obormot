# Contributing

1. Clone the repository and enter the `bot-obormot` directory.
2. Use Python 3.11 or newer, GNU Make, and FFmpeg. ShellCheck is installed with development dependencies.
3. Create a focused branch for your change.
4. Create a virtual environment with `make venv` (Python 3.13 by default; override `PYTHON_VERSION` for another supported version).
5. Install development dependencies with `make install-dev`.
6. Keep changes focused and preserve existing application behavior unless the task requires otherwise.
7. Add or update tests for changed behavior. Tests must not require network access, a GPU, or real secrets.
8. Run `make fix` to apply Ruff fixes and formatting.
9. Run `make check` before opening a pull request.
10. LLM agents must also follow the rules in [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md). Planned work is tracked in GitHub issues; one issue is one session and one pull request.
11. Follow the [development principles](docs/development-principles.md): they explain the reasons behind these rules.
12. Open a pull request describing the change and the checks you ran. Do not include secrets, local environments, or generated build artifacts.

## Useful commands

| Command | What it does |
| --- | --- |
| `make check` | Every CI gate that needs only Python and network access, except the integration tests (see [Checks and CI](#checks-and-ci)). |
| `make integration` | Integration tests (tests marked `integration`); they use the fake LLM and backend servers of `tests/support/` and run locally too. |
| `make installer` | Real-shell installer tests (`tests/unit/project/test_installer.py`); `make test` runs them too, and CI runs them again in its installer smoke test. |
| `make docs-check` | `scripts/check_docs.py` (see [Documentation checks](#documentation-checks)) and the pre-commit hooks on every file. |
| `make docker` | Validate `compose.yaml` and build the image. |

## Checks and CI

`make check` runs every CI gate that needs only Python and network access, except the integration tests: lint and documentation checks, mypy, pylint, deptry, vulture, import contracts, `pip check`, unit tests with coverage that fail when a test is skipped (`make test-no-skips`), `pip-audit` of the lock (`make audit`) and a release build with verified checksums (`make release-check`). The test dependencies are the `test` extra of `pyproject.toml`; the `dev` extra includes it, and the CI job with the latest allowed dependencies installs it.

`make lint` runs the documentation checks (`make docs-check`), the ruff lint and format checks, `scripts/check_lock.py`, `scripts/check_test_layout.py`, `scripts/check_test_rules.py`, shfmt and shellcheck of the shell scripts. `scripts/check_test_rules.py` fails when a `test_*.py` or `conftest.py` module under `tests/` uses mocks (`unittest.mock`, `mock`, the `mocker` fixture or `assert_called*`), defines a class inside a function, imports `tempfile` or `time.sleep`, when a test function calls `time.sleep`, when a comment inside a test function is not a `# noqa`, `# pylint:`, `# type:` or `# pragma:` pragma followed by a reason, or when a test function has a docstring. It also fails when a test does not have exactly one assert or an assert has no failure message.

`make check` does not run the integration tests (`make integration`): they start the bot flows in process against the fake LLM and backend servers of `tests/support/`, need no LLM server and run locally too; without a server the token counting falls back to an estimate. CI runs them in its `integration` job, which starts no LLM server.

Only CI runs the jobs that need system tools or services: the Docker image (`make docker`), the installer smoke test against a locally served release, and the package metadata check that installs the wheel into a clean virtual environment.

CI jobs install the system packages listed in `.github/apt-packages.txt` with the shared step `.github/actions/install-apt-packages`. The `apt-cache.yml` workflow runs nightly and on demand: it downloads the package files with `apt-get install --download-only` and saves them with `actions/cache` under a key of the runner image operating system (`ImageOS`), the package list hash and the date, so jobs on every runner image of one operating system share the cache. The shared step restores the newest matching cache, copies its package files into the apt archive directory, runs `apt-get update` and installs the packages, so apt takes the cached files whose versions match and downloads only the rest; when no cache matches, it installs the packages from the network. Run the workflow by hand after a change to the package list.

On a pull request the `pr-size` CI job runs `scripts/report_pr_size.py --base HEAD^1` and prints the number of changed lines (insertions plus deletions) next to the 256-line limit of [the development principles](docs/development-principles.md). `requirements-lock.txt` and `*.ru.md` translations are not counted; files marked `linguist-generated` in `.gitattributes` would not be counted either, but the repository has no `.gitattributes`. The job only reports and never fails.

SonarQube Cloud analyzes every pull request with automatic analysis, configured by `.sonarcloud.properties` (sources in `bot_obormot/` and `scripts/`, tests in `tests/`, Python 3.11 to 3.14), and its GitHub App posts the quality gate result in the pull request. The quality profiles activate every rule, and the quality gate fails on any new issue, on an unreviewed security hotspot, on a rating worse than A and on any new duplicated line. Automatic analysis does not import coverage reports, so coverage stays enforced by pytest.

## Documentation checks

`make docs-check` runs `scripts/check_docs.py`. It runs the changelog check and the modules of `scripts/docs_checks/`: `links.py` (local links and their anchors), `russian.py` (H2 section parity and Cyrillic text of `.ru.md` twins), `settings.py` (settings against `.env.example` and `docs/configuration.md`), `cli_commands.py` (documented CLI commands against the real parser), the project-specific `telegram_commands.py` (Telegram commands against `docs/commands.md`) and `code_paths.py` (inline code paths in `README*.md`, `CONTRIBUTING*.md` and `docs/` that start with `bot_obormot/`, `scripts/` or `tests/` exist), and `markdown.py` (helpers the others share). Each module has its tests in `tests/unit/scripts/docs_checks/`. After that, `make docs-check` runs `pre-commit run --all-files` with the hooks of `.pre-commit-config.yaml`: whitespace, end-of-file, merge-conflict, YAML, TOML, JSON, large-file, case-conflict, symlink, shebang and private-key checks, codespell, actionlint, zizmor, yamllint, markdownlint-cli2, validate-pyproject and the GitHub workflow schema check.

`code_paths.py` takes the package directory from `project.name` in `pyproject.toml`, skips fenced code blocks and skips inline code with a `<placeholder>`. `settings.py` reads `bot_obormot.settings.Settings`, skips the computed fields `DEFAULT_HISTORY_EXCHANGES` and `DEFAULT_SYSTEM_PROMPT`, also checks `SYSTEM_PROMPT_PATH`, which the loader reads but `Settings` does not store, and accepts `BOT_OBORMOT_HOME` and the deprecated `AUDIODOC_*` names, which are documented but are not settings. `cli_commands.py` checks the `bot-obormot` command against the parser of `bot_obormot.cli`.

## Dependency updates

Renovate is the only tool that updates dependencies, opens pull requests and merges them; its configuration is `.github/renovate.json5`. Minor and patch updates are merged automatically after every check passes, except for the parsers and network libraries listed in the configuration, which are merged automatically only for patches. A human merges every update that can run code with more trust than the application: major updates, `0.x` releases, GitHub Actions, pre-commit hooks and the build tooling (`setuptools`, `wheel`, `build`, `packaging`). Renovate does not propose major and minor updates of Python and the image base, so they are changed by hand. Their versions name no patch release (`python:3.12-slim` in `Dockerfile`, `python-version: "3.12"` in the workflows), so Renovate proposes no patch updates either: the image base gets new patch releases through digest updates, and the workflows use the newest 3.12 release that `actions/setup-python` provides. `requirements-lock.txt` is compiled from `pyproject.toml` without extras, so it pins only the dependencies of the base package: the test and development tools are pinned in `pyproject.toml`, but their own dependencies and the `tgs` extra are not pinned. The lock is generated by `make lock` (it needs `uv`) and is never edited by hand; `make lock` skips releases younger than 14 days (`make lock LOCK_MIN_RELEASE_AGE_DAYS=0` turns the cutoff off when `pyproject.toml` already requires a newer release). Renovate regenerates the lock with the `uv pip compile` command from its header, without the age cutoff. Its lock refresh runs on the first day of each month in `renovate/pip-compile-refresh` and updates the transitive packages of the lock; since it cannot apply the release age, a human merges it. A release must be 14 days old before it is proposed; security fixes are not delayed.

Dependabot alerts and the dependency graph stay enabled as a second source of vulnerability reports, and Renovate reads the alerts. Dependabot security updates and version updates are disabled so that only one tool opens pull requests.

## Code style

Use the assignment expression `:=` only when the value is needed for the condition and is used again inside the block, as in `while chunk := file.read(size):`. Use a plain assignment when the name is used once, when the expression becomes nested or hard to read, or when two separate lines show the order of steps better. The goal is to avoid computing the same value twice, not to save lines.

## Open questions

- Abandoned dependencies reported by Renovate (for example `defusedxml` of the `test` extra, `rlottie-python` of the `tgs` extra and `shellcheck-py` of the `dev` extra): review whether to replace them.
- `max-try-statements = 1` in the pylint configuration is reported for existing long `try` blocks; they are split gradually.
