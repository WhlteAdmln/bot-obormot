# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Diagnostics of the local installation: Python, files, settings and tools."""

import os
import shutil
import stat
import sys
from collections.abc import Mapping
from pathlib import Path

from bot_obormot.config.token import is_valid_bot_token
from bot_obormot.doctor.result import DiagnosticCheck
from bot_obormot.env_readers import env_file_paths
from bot_obormot.services.media.animation.tgs import tgs_support_available
from bot_obormot.settings import ConfigError, Settings, load_settings

MIN_PYTHON = (3, 11)
PRIVATE_MODE_MASK = 0o077
PLACEHOLDER_PREFIXES = ("YOUR_", "REPLACE_WITH")
_ENVIRONMENT_FILE = "Environment file"
_TELEGRAM_CHECK_NAME = "Telegram token"


def check_python_version() -> DiagnosticCheck:
    """Check that the running Python version is supported."""
    major, minor = sys.version_info[:2]
    if (major, minor) < MIN_PYTHON:
        return DiagnosticCheck(
            "Python",
            "FAIL",
            f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer is required; "
            f"found {major}.{minor}.",
        )
    return DiagnosticCheck("Python", "OK", f"Python {major}.{minor} is supported.")


def check_env_files(
    environ: Mapping[str, str], env_file: Path | None = None
) -> list[DiagnosticCheck]:
    """Check every environment file the bot loads, one result per existing file.

    A missing default file is only a warning, and only when no file exists,
    because Docker and systemd can provide the settings through the process
    environment. A missing explicit file fails.
    """
    explicit = None if env_file is None else env_file.expanduser()
    paths = env_file_paths(env_file, environ)
    checks = [
        check
        for path in paths
        if (check := _check_env_path(path, required=path == explicit)) is not None
    ]
    return checks or [
        DiagnosticCheck(
            _ENVIRONMENT_FILE,
            "WARN",
            f"Not found: {', '.join(str(path) for path in paths)}. Using the process "
            "environment only. Run 'bot-obormot init' to create it.",
        )
    ]


def _check_env_path(path: Path, *, required: bool) -> DiagnosticCheck | None:
    """Check one environment file; a missing optional file gives no result."""
    try:
        metadata = path.stat()
    except (FileNotFoundError, NotADirectoryError):
        return (
            DiagnosticCheck(_ENVIRONMENT_FILE, "FAIL", f"Not found: {path}.")
            if required
            else None
        )
    except OSError as error:
        return DiagnosticCheck(
            _ENVIRONMENT_FILE, "FAIL", f"Cannot inspect {path}: {error}."
        )
    return _check_env_file_mode(path, metadata)


def _check_env_file_mode(env_path: Path, metadata: os.stat_result) -> DiagnosticCheck:
    """Check that the existing file is a regular file the bot can read."""
    if not stat.S_ISREG(metadata.st_mode):
        return DiagnosticCheck(
            _ENVIRONMENT_FILE, "FAIL", f"{env_path} is not a regular file."
        )
    if not os.access(env_path, os.R_OK):
        return DiagnosticCheck(
            _ENVIRONMENT_FILE,
            "FAIL",
            f"Cannot read {env_path}; run: chmod 600 {env_path}",
        )
    return _check_env_file_privacy(env_path, stat.S_IMODE(metadata.st_mode))


def _check_env_file_privacy(env_path: Path, mode: int) -> DiagnosticCheck:
    """Check that only the owner can read the file."""
    if mode & PRIVATE_MODE_MASK:
        return DiagnosticCheck(
            _ENVIRONMENT_FILE,
            "WARN",
            f"{env_path} is readable by other users (mode {mode:03o}); "
            f"run: chmod 600 {env_path}",
        )
    return DiagnosticCheck(
        _ENVIRONMENT_FILE, "OK", f"Found {env_path} (mode {mode:03o})."
    )


def check_settings(
    environ: Mapping[str, str],
) -> tuple[DiagnosticCheck, Settings | None]:
    """Load the settings and report every problem without printing secrets."""
    try:
        settings = load_settings(environ)
    except ConfigError as error:
        problems = [message.partition(" Got:")[0] for message in error.errors]
        return (
            DiagnosticCheck(
                "Settings",
                "FAIL",
                f"{len(problems)} problem(s): " + "; ".join(problems),
            ),
            None,
        )
    return DiagnosticCheck("Settings", "OK", "All settings are valid."), settings


def check_bot_token(environ: Mapping[str, str]) -> DiagnosticCheck:
    """Check the Telegram token format without printing it."""
    token = environ.get("BOT_TOKEN", "").strip()
    if not token:
        problem = "BOT_TOKEN is not set."
    elif token.startswith(PLACEHOLDER_PREFIXES):
        problem = "BOT_TOKEN still contains the template value."
    elif not is_valid_bot_token(token):
        problem = "BOT_TOKEN has an invalid format."
    else:
        return DiagnosticCheck(
            _TELEGRAM_CHECK_NAME, "OK", "BOT_TOKEN has a valid format."
        )
    return DiagnosticCheck(_TELEGRAM_CHECK_NAME, "FAIL", problem)


def check_ffmpeg() -> DiagnosticCheck:
    """Check that ffmpeg and ffprobe are available for video processing."""
    missing = [name for name in ("ffmpeg", "ffprobe") if shutil.which(name) is None]
    if missing:
        return DiagnosticCheck(
            "ffmpeg",
            "WARN",
            f"Missing: {', '.join(missing)}. Video and animation are unavailable, "
            "and video stickers use only their thumbnail.",
        )
    return DiagnosticCheck("ffmpeg", "OK", "ffmpeg and ffprobe are available.")


def check_tgs_support() -> DiagnosticCheck:
    """Report whether the optional animated-sticker decoder is installed."""
    if tgs_support_available():
        return DiagnosticCheck(
            "Animated stickers", "OK", "rlottie-python is installed."
        )
    return DiagnosticCheck(
        "Animated stickers",
        "WARN",
        "Animated stickers use only their thumbnail. Install the optional extra: "
        'pip install "bot-obormot[tgs]" (needs a C compiler and CMake).',
    )


def _nearest_existing_parent(path: Path) -> Path:
    """Return the closest existing ancestor of a path."""
    current = path
    while not current.exists() and current != current.parent:
        current = current.parent
    return current


def _database_targets(database_path: Path) -> list[tuple[Path, int]]:
    """Return the paths SQLite writes with WAL and the access each one needs."""
    if database_path.exists():
        return [(database_path, os.W_OK), (database_path.parent, os.W_OK | os.X_OK)]
    return [(_nearest_existing_parent(database_path.parent), os.W_OK | os.X_OK)]


def check_database_path(settings: Settings) -> DiagnosticCheck:
    """Check that the SQLite database and its WAL files can be created or written."""
    database_path = Path(settings.DATABASE_PATH)
    denied = next(
        (
            path
            for path, mode in _database_targets(database_path)
            if not os.access(path, mode)
        ),
        None,
    )
    if denied is not None:
        return DiagnosticCheck(
            "Database", "FAIL", f"{denied} is not writable (DATABASE_PATH)."
        )
    return DiagnosticCheck(
        "Database", "OK", f"Database path is writable: {database_path}."
    )
