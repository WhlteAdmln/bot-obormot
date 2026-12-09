# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Installation diagnostics: every check is a small function with a result object."""

import os
import shutil
import stat
import sys
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from bot_obormot.config.token import is_valid_bot_token
from bot_obormot.env_readers import env_file_paths
from bot_obormot.services.llm.session import auth_headers
from bot_obormot.services.media.animation.tgs import tgs_support_available
from bot_obormot.settings import ConfigError, Settings, load_settings

CheckStatus = Literal["OK", "WARN", "FAIL"]
OK_STATUS: CheckStatus = "OK"
FAIL_STATUS: CheckStatus = "FAIL"

MIN_PYTHON = (3, 11)
HTTP_TIMEOUT_SECONDS = 3.0
HTTP_OK_LIMIT = 400
PRIVATE_MODE_MASK = 0o077
MISSING_ENDPOINT_CODES = frozenset({404, 405})
PLACEHOLDER_PREFIXES = ("YOUR_", "REPLACE_WITH")
_SKIPPED_OFFLINE = "Skipped (--offline)."
_SKIPPED_INVALID = "Skipped because the configuration is invalid."
_TRANSCRIPTION_BACKEND = "Transcription backend"
_DOCUMENT_BACKEND = "Document backend"
_ENVIRONMENT_FILE = "Environment file"
_TELEGRAM_CHECK_NAME = "Telegram token"
_LLM_SERVER = "LLM server"
_TELEGRAM_SERVER = "Telegram Bot API server"


@dataclass(frozen=True, slots=True)
class DiagnosticCheck:
    """Describe the result of one diagnostic check."""

    name: str
    status: CheckStatus
    message: str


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


def _require_http(scheme: str) -> None:
    """Raise ValueError unless the URL scheme is http or https."""
    if scheme not in {"http", "https"}:
        message = "Only http and https URLs are supported."
        raise ValueError(message)


def _display_url(url: str) -> str:
    """Return scheme, host and port only, so credentials never reach the output.

    Raise ValueError for a URL that is not http or https or has an invalid port.
    """
    parts = urlsplit(url)
    _require_http(parts.scheme)
    port = f":{parts.port}" if parts.port else ""
    return f"{parts.scheme}://{parts.hostname}{port}"


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, so the request headers never reach another URL."""

    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        """Return no new request; urllib then raises the redirect as HTTPError."""


def _open_status(request: urllib.request.Request, timeout: float) -> int:
    """Open the request without following redirects and return its HTTP status."""
    opener = urllib.request.build_opener(_NoRedirectHandler)
    with opener.open(request, timeout=timeout) as response:
        return int(response.status)


def fetch_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
    """Return the HTTP status of a GET request; raise OSError when unreachable."""
    _require_http(urlsplit(url).scheme)
    request = urllib.request.Request(  # noqa: S310 - scheme checked above.
        url, headers=dict(headers), method="GET"
    )
    try:
        return _open_status(request, timeout)
    except urllib.error.HTTPError as error:
        error.close()
        return int(error.code)
    except urllib.error.URLError as error:
        message = str(error.reason)
        raise OSError(message) from error


def _status_check(
    name: str,
    shown: str,
    status: int,
    *,
    failure: CheckStatus,
    missing: CheckStatus,
) -> DiagnosticCheck:
    """Map the HTTP status of one probe to the result of its check."""
    if status in MISSING_ENDPOINT_CODES:
        return DiagnosticCheck(
            name,
            missing,
            f"{shown} returned HTTP {status}; the optional endpoint is missing.",
        )
    if status >= HTTP_OK_LIMIT:
        return DiagnosticCheck(name, failure, f"{shown} returned HTTP {status}.")
    return DiagnosticCheck(name, "OK", f"{shown} is reachable (HTTP {status}).")


def _probe(
    name: str,
    url: str,
    headers: Mapping[str, str],
    *,
    failure: CheckStatus,
    missing: CheckStatus,
) -> DiagnosticCheck:
    """Request a valid URL and map an unreachable server to the failure status."""
    shown = _display_url(url)
    try:
        status = fetch_status(url, headers, HTTP_TIMEOUT_SECONDS)
    except (OSError, ValueError) as error:
        return DiagnosticCheck(name, failure, f"{shown} is unreachable: {error}.")
    return _status_check(name, shown, status, failure=failure, missing=missing)


def _check_http(
    name: str,
    url: str,
    headers: Mapping[str, str],
    *,
    failure: CheckStatus,
    missing: CheckStatus,
) -> DiagnosticCheck:
    """Run one reachability probe; an invalid URL always fails."""
    try:
        _display_url(url)
    except ValueError as error:
        return DiagnosticCheck(name, "FAIL", f"The URL is invalid: {error}")
    return _probe(name, url, headers, failure=failure, missing=missing)


def check_llm_server(settings: Settings, *, offline: bool) -> DiagnosticCheck:
    """Check that the OpenAI-compatible server answers on /models.

    The endpoint is optional, so a server without it only gets a warning.
    """
    if offline:
        return DiagnosticCheck(_LLM_SERVER, "OK", _SKIPPED_OFFLINE)
    return _check_http(
        _LLM_SERVER,
        f"{settings.LLM_BASE_URL}/models",
        auth_headers(settings),
        failure="FAIL",
        missing="WARN",
    )


def _get_me(settings: Settings, shown: str) -> DiagnosticCheck:
    """Request getMe through the server and report the result without the token."""
    try:
        status = fetch_status(
            f"{settings.TELEGRAM_API_URL}/bot{settings.BOT_TOKEN}/getMe",
            {},
            HTTP_TIMEOUT_SECONDS,
        )
    except (OSError, ValueError) as error:
        return DiagnosticCheck(
            _TELEGRAM_SERVER, "FAIL", f"{shown} is unreachable: {error}."
        )
    if status >= HTTP_OK_LIMIT:
        return DiagnosticCheck(
            _TELEGRAM_SERVER, "FAIL", f"{shown} rejected getMe with HTTP {status}."
        )
    return DiagnosticCheck(
        _TELEGRAM_SERVER, "OK", f"{shown} answers getMe (HTTP {status})."
    )


def _ask_telegram_server(settings: Settings) -> DiagnosticCheck:
    """Request getMe from a server whose URL is valid; an invalid URL fails."""
    try:
        shown = _display_url(settings.TELEGRAM_API_URL)
    except ValueError as error:
        return DiagnosticCheck(_TELEGRAM_SERVER, "FAIL", f"The URL is invalid: {error}")
    return _get_me(settings, shown)


def check_telegram_server(settings: Settings, *, offline: bool) -> DiagnosticCheck:
    """Check that the configured Bot API server answers getMe for this bot."""
    if not settings.TELEGRAM_API_URL:
        return DiagnosticCheck(
            _TELEGRAM_SERVER, "OK", "Not configured; the bot uses the cloud Bot API."
        )
    if offline:
        return DiagnosticCheck(_TELEGRAM_SERVER, "OK", _SKIPPED_OFFLINE)
    return _ask_telegram_server(settings)


def _check_backend(
    name: str, base_url: str, feature: str, *, offline: bool
) -> DiagnosticCheck:
    """Check that an optional backend answers on /health."""
    if not base_url:
        return DiagnosticCheck(name, "OK", f"Not configured; {feature} is disabled.")
    if offline:
        return DiagnosticCheck(name, "OK", _SKIPPED_OFFLINE)
    return _check_http(name, f"{base_url}/health", {}, failure="WARN", missing="WARN")


def check_transcription_backend(
    settings: Settings, *, offline: bool
) -> DiagnosticCheck:
    """Check that the optional transcription backend answers on /health."""
    return _check_backend(
        _TRANSCRIPTION_BACKEND,
        settings.TRANSCRIPTION_BASE_URL,
        "audio processing",
        offline=offline,
    )


def check_document_backend(settings: Settings, *, offline: bool) -> DiagnosticCheck:
    """Check that the optional document backend answers on /health."""
    return _check_backend(
        _DOCUMENT_BACKEND,
        settings.DOCUMENT_BASE_URL,
        "document processing",
        offline=offline,
    )


def collect_doctor_checks(
    environ: Mapping[str, str],
    *,
    offline: bool = False,
    env_file: Path | None = None,
) -> list[DiagnosticCheck]:
    """Run all diagnostics and return their results in display order."""
    settings_check, settings = check_settings(environ)
    checks = [
        check_python_version(),
        *check_env_files(environ, env_file),
        settings_check,
        check_bot_token(environ),
        check_ffmpeg(),
        check_tgs_support(),
    ]
    if settings is None:
        checks.extend(
            DiagnosticCheck(name, "WARN", _SKIPPED_INVALID)
            for name in (
                "Database",
                _TELEGRAM_SERVER,
                _LLM_SERVER,
                _TRANSCRIPTION_BACKEND,
                _DOCUMENT_BACKEND,
            )
        )
        return checks

    checks.extend(
        (
            check_database_path(settings),
            check_telegram_server(settings, offline=offline),
            check_llm_server(settings, offline=offline),
            check_transcription_backend(settings, offline=offline),
            check_document_backend(settings, offline=offline),
        )
    )
    return checks
