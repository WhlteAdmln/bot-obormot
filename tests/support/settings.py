# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Factories for isolated application settings in tests."""

from dataclasses import replace
from pathlib import Path
from typing import Any

from bot_obormot.settings import Settings


def make_settings(**overrides: object) -> Settings:
    """Build test settings with optional field overrides."""
    defaults = Settings(
        BOT_TOKEN="123456789:" + "A" * 35,
        LOG_LEVEL="WARNING",
        SUPERVISOR_ID=999999999,
        DATABASE_PATH="data/test-bot.db",
        LLM_BASE_URL="http://127.0.0.1:8080/v1",
        LLM_API_KEY="test-key",
        LLM_MODEL="test-model",
    )
    changes: dict[str, Any] = dict(overrides)
    return replace(defaults, **changes)


def make_backend_settings(
    base_url: str,
    transcription_key: str,
    document_key: str,
    **overrides: object,
) -> Settings:
    """Build test settings that send audio and documents to one backend."""
    return make_settings(
        TRANSCRIPTION_BASE_URL=base_url.rstrip("/"),
        TRANSCRIPTION_API_KEY=transcription_key,
        DOCUMENT_BASE_URL=base_url.rstrip("/"),
        DOCUMENT_API_KEY=document_key,
        **overrides,
    )


def make_environ(home: Path, **overrides: str) -> dict[str, str]:
    """Build a valid environment rooted in a temporary home."""
    values = {
        "BOT_OBORMOT_HOME": str(home),
        "HOME": str(home),
        "BOT_TOKEN": "123456789:" + "A" * 35,
        "SUPERVISOR_ID": "42",
    }
    values.update(overrides)
    return values
