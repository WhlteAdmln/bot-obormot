# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Diagnostics of the servers the bot talks to: Telegram, the LLM and the backends."""

from collections.abc import Callable, Mapping
from functools import partial
from urllib.parse import quote, urlencode

from bot_obormot.config.token import is_valid_bot_token
from bot_obormot.doctor import probes
from bot_obormot.doctor.result import CheckStatus, DiagnosticCheck
from bot_obormot.services.llm.context_size import (
    extract_context_size,
    models_context_size,
)
from bot_obormot.services.llm.endpoints import server_url
from bot_obormot.services.llm.session import auth_headers
from bot_obormot.settings import Settings

TRANSCRIPTION_BACKEND = "Transcription backend"
DOCUMENT_BACKEND = "Document backend"
LLM_SERVER = "LLM server"
CONTEXT_SIZE = "LLM context size"
TELEGRAM_SERVER = "Telegram Bot API server"
_SKIPPED_OFFLINE = "Skipped (--offline)."


def _probe(
    name: str,
    url: str,
    headers: Mapping[str, str],
    *,
    failure: CheckStatus,
    missing: CheckStatus,
) -> DiagnosticCheck:
    """Request a valid URL and map an unreachable server to the failure status."""
    shown = probes.display_url(url)
    try:
        status = probes.fetch_status(url, headers, probes.HTTP_TIMEOUT_SECONDS)
    except (OSError, ValueError) as error:
        return DiagnosticCheck(name, failure, f"{shown} is unreachable: {error}.")
    return probes.status_check(name, shown, status, failure=failure, missing=missing)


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
        probes.display_url(url)
    except ValueError as error:
        return DiagnosticCheck(name, "FAIL", f"The URL is invalid: {error}")
    return _probe(name, url, headers, failure=failure, missing=missing)


def check_llm_server(settings: Settings, *, offline: bool) -> DiagnosticCheck:
    """Check that the OpenAI-compatible server answers on /models.

    The endpoint is optional, so a server without it only gets a warning.
    """
    if offline:
        return DiagnosticCheck(LLM_SERVER, "OK", _SKIPPED_OFFLINE)
    return _check_http(
        LLM_SERVER,
        f"{settings.LLM_BASE_URL}/models",
        auth_headers(settings),
        failure="FAIL",
        missing="WARN",
    )


def _reported_size(
    url: str,
    headers: Mapping[str, str],
    extract: Callable[[dict[str, object]], int | None],
) -> int | None:
    """Return the context size that one endpoint reports, or None."""
    try:
        data = probes.fetch_json(url, headers, probes.HTTP_TIMEOUT_SECONDS)
    except (OSError, ValueError):
        return None
    return extract(data) if isinstance(data, dict) else None


def _ask_context_size(settings: Settings) -> DiagnosticCheck:
    """Ask /props and then /models for the context size without loading a model."""
    headers = auth_headers(settings)
    query = urlencode(
        {"model": settings.LLM_MODEL, "autoload": "false"}, quote_via=quote
    )
    lookups = (
        ("/props", f"{server_url(settings)}/props?{query}", extract_context_size),
        (
            "/models",
            f"{settings.LLM_BASE_URL}/models",
            partial(models_context_size, model_name=settings.LLM_MODEL),
        ),
    )
    for endpoint, url, extract in lookups:
        size = _reported_size(url, headers, extract)
        if size is not None:
            return DiagnosticCheck(
                CONTEXT_SIZE, "OK", f"{endpoint} reports {size} tokens."
            )
    return DiagnosticCheck(
        CONTEXT_SIZE,
        "WARN",
        "Neither /props nor /models reports the context size, so the bot answers "
        "without history; set LLM_CONTEXT_SIZE, or load the model first when the "
        "server loads models on demand.",
    )


def check_context_size(settings: Settings, *, offline: bool) -> DiagnosticCheck:
    """Check that the bot knows the context size it needs to send the history."""
    if settings.LLM_CONTEXT_SIZE is not None:
        return DiagnosticCheck(
            CONTEXT_SIZE,
            "OK",
            f"LLM_CONTEXT_SIZE sets {settings.LLM_CONTEXT_SIZE} tokens.",
        )
    if offline:
        return DiagnosticCheck(CONTEXT_SIZE, "OK", _SKIPPED_OFFLINE)
    return _ask_context_size(settings)


def _get_me(settings: Settings, shown: str) -> DiagnosticCheck:
    """Request getMe through the server and report the result without the token."""
    try:
        status = probes.fetch_status(
            f"{settings.TELEGRAM_API_URL}/bot{settings.BOT_TOKEN}/getMe",
            {},
            probes.HTTP_TIMEOUT_SECONDS,
        )
    except (OSError, ValueError) as error:
        return DiagnosticCheck(
            TELEGRAM_SERVER, "FAIL", f"{shown} is unreachable: {error}."
        )
    if status >= probes.HTTP_OK_LIMIT:
        return DiagnosticCheck(
            TELEGRAM_SERVER, "FAIL", f"{shown} rejected getMe with HTTP {status}."
        )
    return DiagnosticCheck(
        TELEGRAM_SERVER, "OK", f"{shown} answers getMe (HTTP {status})."
    )


def _ask_telegram_server(settings: Settings) -> DiagnosticCheck:
    """Request getMe from a server only when its URL and token are valid."""
    if not is_valid_bot_token(settings.BOT_TOKEN):
        return DiagnosticCheck(
            TELEGRAM_SERVER,
            "FAIL",
            "The bot token has an invalid format, so getMe was not requested.",
        )
    try:
        shown = probes.display_url(settings.TELEGRAM_API_URL)
    except ValueError as error:
        return DiagnosticCheck(TELEGRAM_SERVER, "FAIL", f"The URL is invalid: {error}")
    return _get_me(settings, shown)


def check_telegram_server(settings: Settings, *, offline: bool) -> DiagnosticCheck:
    """Check that the configured Bot API server answers getMe for this bot."""
    if not settings.TELEGRAM_API_URL:
        return DiagnosticCheck(
            TELEGRAM_SERVER, "OK", "Not configured; the bot uses the cloud Bot API."
        )
    if offline:
        return DiagnosticCheck(TELEGRAM_SERVER, "OK", _SKIPPED_OFFLINE)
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
        TRANSCRIPTION_BACKEND,
        settings.TRANSCRIPTION_BASE_URL,
        "audio processing",
        offline=offline,
    )


def check_document_backend(settings: Settings, *, offline: bool) -> DiagnosticCheck:
    """Check that the optional document backend answers on /health."""
    return _check_backend(
        DOCUMENT_BACKEND,
        settings.DOCUMENT_BASE_URL,
        "document processing",
        offline=offline,
    )
