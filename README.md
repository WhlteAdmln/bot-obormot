# bot-obormot

An asynchronous Telegram bot (Python 3.11+, aiogram 3) that gives private-chat access to a language model through an OpenAI-compatible API. Conversation history lives in SQLite. Audio and documents can optionally be processed by a transcription and document backend, such as [audiodoc](https://github.com/WhlteAdmln/audiodoc).

Russian version: [README.ru.md](README.ru.md).

## Features

- Streaming answers from any OpenAI-compatible server, such as llama.cpp or vLLM, shown as a formatted draft in the chat while the model writes.
- A stop button on the draft ends a long answer: the text written so far stays as the answer and in the history.
- Replies to your message with a Telegram rich message, so headings, lists, tables, task lists, code blocks and formulas in the answer are shown as formatting, and an answer of up to 32,768 characters arrives as one message.
- Per-user history with adjustable limits and per-user system prompts.
- The timestamp of the current Telegram message is included as UTC metadata in the system prompt, without changing user content.
- Images, GIFs, video and animated stickers are handled locally. Animated stickers need the optional `tgs` extra, which the Docker image does not install, and video stickers need `ffmpeg`; without them the LLM sees only the sticker thumbnail.
- Voice messages, audio files and documents through a transcription and document backend (optional).
- Forwarded messages reach the LLM with the name of their author or chat, hidden links keep their addresses, and a forwarded rich message, such as an answer of another AI bot, is read as text.
- Supervisor, administrators and an allowlist control who can use the bot.
- At every start the bot sets its Telegram description and short description from the enabled capabilities and keeps a text the owner wrote in BotFather.
- `bot-obormot doctor` checks the installation; the installer upgrades it safely.

## Installation

You need a glibc-based Linux distribution (the installer stops on Alpine, where `apk` is present, since CI does not test musl-based distributions), Python 3.11+ with `venv`, `curl`, `sha256sum` and a bot token from [@BotFather](https://t.me/BotFather). Install `ffmpeg` for videos, MP4 and WebM animations and video stickers.

### Installer (recommended)

```bash
curl -fsSL https://raw.githubusercontent.com/WhlteAdmln/bot-obormot/main/install.sh | sh
```

The installer downloads the latest GitHub Release wheel, verifies its SHA-256 checksum, creates `~/bot-obormot` with a virtual environment and a protected `.env`, and never installs system packages. Options go after `-s --`: `--version X`, `--nightly` (newest prerelease), `--systemd` (user unit, not started), `--with-tgs` (animated stickers, needs a C compiler and CMake).

```bash
nano ~/bot-obormot/.env                      # set BOT_TOKEN and SUPERVISOR_ID
~/bot-obormot/.venv/bin/bot-obormot doctor   # check the installation
~/bot-obormot/.venv/bin/bot-obormot run      # or: service install, see below
```

To upgrade, run the same command with `-s -- --upgrade`. The upgrade keeps `.env`, `data/` and the unit, swaps the virtual environment only after a staged check passes, and rolls back on failure. It refuses to run while the `bot-obormot` user service is active, so stop the service first.

### Docker Compose

```bash
cp .env.example .env                 # set BOT_TOKEN and SUPERVISOR_ID
docker compose up -d
```

The image runs as an unprivileged user, keeps data in the `bot_obormot_data` volume and checks itself with `bot-obormot doctor --offline`. It builds from `python:3.12-slim` pinned by digest in `Dockerfile`; Renovate proposes digest updates as pull requests.

Inside the container `127.0.0.1` is the container itself, so the default `LLM_BASE_URL` does not reach an LLM server on the host. To reach the host, put the snippet below into `compose.override.yaml`, which Compose merges with `compose.yaml`, and set `LLM_BASE_URL=http://host.docker.internal:8080/v1`, or use the address of the host. The server must listen on that address, not only on `127.0.0.1`. The same applies to `TRANSCRIPTION_BASE_URL` and `DOCUMENT_BASE_URL`.

```yaml
services:
  bot-obormot:
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

The health check skips the network checks, so a healthy container does not mean that the servers are reachable; check them with `docker compose exec bot-obormot bot-obormot doctor`.

### From source

```bash
python3 -m venv .venv && .venv/bin/pip install -c requirements-lock.txt .
.venv/bin/bot-obormot init           # creates ~/bot-obormot/.env
.venv/bin/bot-obormot run
```

To run the bot under systemd, use `.venv/bin/bot-obormot service install` (add `--system` for a system unit). It only writes the unit; you enable and start it yourself. The unit starts the `bot-obormot` of the virtual environment that ran the command, and the command stops with an error when that program is missing. A configuration error, such as an invalid `BOT_TOKEN`, stops the service instead of restarting it every 5 seconds.

A user unit starts at boot and keeps running after you log out only when lingering is on: `sudo loginctl enable-linger "$USER"`. A system unit needs a `bot-obormot` account and a home that this account owns; see [docs/security.md](docs/security.md#installation) for the steps.

## Configuration

Settings come from `.env` in `BOT_OBORMOT_HOME` (default `~/bot-obormot`) and the environment. See [docs/configuration.md](docs/configuration.md) for all of them.

| Setting | Meaning |
| --- | --- |
| `BOT_TOKEN` | Telegram bot token (required) |
| `SUPERVISOR_ID` | Numeric Telegram ID of the owner (required) |
| `ALLOWED_USERS` | Static allowlist; administrators are managed with `/admin_add` |
| `ALLOW_ALL_USERS` | `true` opens the bot to every user who is not blocked |
| `LLM_BASE_URL`, `LLM_MODEL` | OpenAI-compatible server and model name |
| `LLM_API_KEY` | API key for the LLM server |
| `LLM_CONTEXT_SIZE` | Set it if the server does not report its context size |
| `DATABASE_PATH` | SQLite file, relative to the home directory |
| `TRANSCRIPTION_BASE_URL`, `DOCUMENT_BASE_URL` | Base URLs of the transcription and document backends; empty disables audio or documents |

LLM server details are in [docs/llm-servers.md](docs/llm-servers.md).

## Commands

Everyone: `/start`, `/history`, `/history_limit`, `/history_clear`, `/forget_me`, `/prompt`, `/prompt_set`, `/prompt_reset`, `/cancel`. Administrators: `/health`, `/ban`, `/unban`. Supervisor: `/admin`, `/admins`, `/admin_add`, `/admin_remove`. Console commands: `run`, `version`, `init`, `config check`, `doctor` and `service`. Details are in [docs/commands.md](docs/commands.md).

## Connecting a transcription and document backend

The backend can be any server that follows the [backend API](docs/backend-api.md); [audiodoc](https://github.com/WhlteAdmln/audiodoc) is one implementation, and the steps below use it as the example.

1. Install and start audiodoc on a host the bot can reach.
2. In audiodoc, create separate API keys for audio and for documents.
3. Set `TRANSCRIPTION_BASE_URL` and `DOCUMENT_BASE_URL` to the backend base URL, for example `http://127.0.0.1:8000`.
4. Set `TRANSCRIPTION_API_KEY` and `DOCUMENT_API_KEY` to the keys from step 2.
5. Run `bot-obormot doctor`; the `Transcription backend` and `Document backend` lines should be `OK`. They only show that the backend answers on `/health`, which needs no key, so wrong keys also show `OK`; a voice message or a document checks the keys.
6. Restart the bot.

Use a private network or HTTPS between the two services. Network layout, key rotation and troubleshooting are described in audiodoc's [connecting the bot](https://github.com/WhlteAdmln/audiodoc/blob/main/docs/connecting-the-bot.md) guide.

## Documentation

- [Configuration](docs/configuration.md) and [commands](docs/commands.md)
- [LLM servers](docs/llm-servers.md), [backend API](docs/backend-api.md) and [security](docs/security.md)
- [Architecture](docs/architecture.md) ([Russian](docs/architecture.ru.md))
- [Contributing](CONTRIBUTING.md), [security policy](SECURITY.md) and [changelog](CHANGELOG.md)

MIT license. Run `make install-dev` and `make check` to develop.
