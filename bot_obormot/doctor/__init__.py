# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Installation diagnostics: every check is a small function with a result object."""

from collections.abc import Mapping
from pathlib import Path

from bot_obormot.doctor.installation import (
    check_bot_token,
    check_database_path,
    check_env_files,
    check_ffmpeg,
    check_python_version,
    check_settings,
    check_tgs_support,
)
from bot_obormot.doctor.result import FAIL_STATUS, OK_STATUS, DiagnosticCheck
from bot_obormot.doctor.servers import (
    CONTEXT_SIZE,
    DOCUMENT_BACKEND,
    LLM_SERVER,
    TELEGRAM_SERVER,
    TRANSCRIPTION_BACKEND,
    check_context_size,
    check_document_backend,
    check_llm_server,
    check_telegram_server,
    check_transcription_backend,
)

__all__ = [
    "FAIL_STATUS",
    "OK_STATUS",
    "DiagnosticCheck",
    "check_bot_token",
    "collect_doctor_checks",
]

_SKIPPED_INVALID = "Skipped because the configuration is invalid."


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
                TELEGRAM_SERVER,
                LLM_SERVER,
                CONTEXT_SIZE,
                TRANSCRIPTION_BACKEND,
                DOCUMENT_BACKEND,
            )
        )
        return checks

    checks.extend(
        (
            check_database_path(settings),
            check_telegram_server(settings, offline=offline),
            check_llm_server(settings, offline=offline),
            check_context_size(settings, offline=offline),
            check_transcription_backend(settings, offline=offline),
            check_document_backend(settings, offline=offline),
        )
    )
    return checks
