# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the release build script."""

import os
import shutil
import subprocess
from pathlib import Path

from tests.support.fake_build import create_build_stub

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "build_release.sh"


def _build(project: Path, stub: Path) -> subprocess.CompletedProcess[str]:
    bash = shutil.which("bash")
    if bash is None:
        message = "The bash shell is required."
        raise RuntimeError(message)
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bot-obormot"\n', encoding="utf-8"
    )
    (project / "requirements-lock.txt").write_text(
        "aiogram==3.27.1\n", encoding="utf-8"
    )
    environment = os.environ.copy()
    environment["PATH"] = f"{stub}{os.pathsep}{environment['PATH']}"
    return subprocess.run(  # noqa: S603 - resolved bash runs the local script.
        [bash, str(SCRIPT)],
        cwd=project,
        check=False,
        capture_output=True,
        text=True,
        env=environment,
        timeout=60,
    )


def test_builds_a_prerelease_with_a_normalized_archive_root(tmp_path: Path) -> None:
    stub = create_build_stub(
        tmp_path / "bin", "bot_obormot-0.7.3rc2", [".env.example", "README.md"]
    )
    project = tmp_path / "project"
    project.mkdir()
    assert _build(project, stub).returncode == 0, "the prerelease build did not pass"


def test_rejects_a_source_distribution_without_the_env_example(tmp_path: Path) -> None:
    stub = create_build_stub(tmp_path / "bin", "bot_obormot-1.4.9", ["LICENSE"])
    project = tmp_path / "project"
    project.mkdir()
    expected_error = "Source distribution is missing .env.example."
    assert expected_error in _build(project, stub).stderr, (
        "a source distribution without .env.example was not rejected"
    )


def test_rejects_a_source_distribution_with_the_env(tmp_path: Path) -> None:
    stub = create_build_stub(
        tmp_path / "bin", "bot_obormot-2.0.0.dev5", [".env.example", ".env"]
    )
    project = tmp_path / "project"
    project.mkdir()
    expected_error = "Source distribution must not contain .env."
    assert expected_error in _build(project, stub).stderr, (
        "a source distribution with .env was not rejected"
    )
