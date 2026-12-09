# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Retrieve the model context window size."""

import logging
from collections.abc import Awaitable
from http import HTTPStatus
from typing import Protocol

import aiohttp

from bot_obormot.common.text import log_safe
from bot_obormot.settings import Settings

logger = logging.getLogger(__name__)

_CONTEXT_FIELDS = (
    "max_model_len",
    "context_length",
    "max_context_length",
    "model_max_length",
    "max_position_embeddings",
    "n_ctx",
)


class ContextSizeClient(Protocol):
    """Minimal client interface for determining the context size."""

    @property
    def settings(self) -> Settings:
        """Return the client settings."""
        ...

    async def get_session(self) -> aiohttp.ClientSession:
        """Return the shared HTTP session."""
        ...

    def get_server_url(self) -> str:
        """Return the configured LLM server URL."""
        ...


async def _read_json(response: aiohttp.ClientResponse) -> dict[str, object] | None:
    try:
        data = await response.json()
    except (aiohttp.ClientError, ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _positive_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return None
    return value


def extract_context_size(data: dict[str, object]) -> int | None:
    """Extract known context fields from the server response."""
    for field in _CONTEXT_FIELDS:
        value = _positive_int(data.get(field))
        if value is not None:
            return value

    for nested_name in "default_generation_settings", "metadata", "meta", "config":
        nested = data.get(nested_name)
        if isinstance(nested, dict):
            value = extract_context_size(nested)
            if value is not None:
                return value

    return None


def models_context_size(data: dict[str, object], model_name: str) -> int | None:
    """Extract the context size of the configured model from a /models payload."""
    models = data.get("data") or data.get("models")
    if not isinstance(models, list) or not models:
        return None

    model = next(
        (
            item
            for item in models
            if isinstance(item, dict) and item.get("id") == model_name
        ),
        None,
    )
    if model is None and len(models) == 1 and isinstance(models[0], dict):
        model = models[0]
    return extract_context_size(model) if isinstance(model, dict) else None


async def _context_size_from_props(
    client: ContextSizeClient,
    session: aiohttp.ClientSession,
) -> int | None:
    """Read the context size from the llama.cpp /props endpoint, if available.

    The request waits up to the full LLM timeout, since in router mode it loads
    an unloaded model before the answer.
    """
    settings = client.settings
    async with session.get(
        f"{client.get_server_url()}/props",
        params={"model": settings.LLM_MODEL},
        timeout=aiohttp.ClientTimeout(total=settings.LLM_TIMEOUT),
    ) as response:
        if response.status != HTTPStatus.OK:
            detail = await response.text()
            logger.debug(
                "Optional /props endpoint unavailable: HTTP %s: %s",
                response.status,
                log_safe(detail, 200),
            )
            return None
        data = await _read_json(response)
        context_size = extract_context_size(data or {})
        if context_size is not None:
            logger.debug(
                "LLM context size detected via /props: %s",
                context_size,
            )
        return context_size


async def _context_size_from_models(
    settings: Settings,
    session: aiohttp.ClientSession,
) -> int | None:
    """Read ``max_model_len`` and similar fields from the /models model card."""
    async with session.get(
        f"{settings.LLM_BASE_URL}/models",
        timeout=aiohttp.ClientTimeout(total=min(5, settings.LLM_TIMEOUT)),
    ) as response:
        if response.status != HTTPStatus.OK:
            logger.debug(
                "Could not detect context via /models: HTTP %s",
                response.status,
            )
            return None
        data = await _read_json(response)
        context_size = models_context_size(data or {}, settings.LLM_MODEL)
        if context_size is not None:
            logger.debug(
                "LLM context size detected via /models: %s",
                context_size,
            )
        return context_size


async def _best_effort(lookup: Awaitable[int | None], endpoint: str) -> int | None:
    """Await an optional lookup and treat a network failure as no size."""
    try:
        return await lookup
    except (TimeoutError, aiohttp.ClientError) as error:
        logger.debug(
            "Could not query %s for context size: %s", endpoint, type(error).__name__
        )
        return None


async def get_context_size(client: ContextSizeClient) -> int | None:
    """Return the context size from settings, llama.cpp /props, or OpenAI /models.

    Both endpoints are optional: /props is a llama.cpp extension, and only some
    servers, such as certain vLLM builds, add a field like ``max_model_len`` to
    the model card of /models. Return ``None`` when none of them reports a size.
    """
    settings = client.settings
    configured_size = settings.LLM_CONTEXT_SIZE
    if configured_size is not None:
        logger.debug("LLM context size configured: %s tokens", configured_size)
        return configured_size
    session = await client.get_session()
    return await _best_effort(
        _context_size_from_props(client, session), "/props"
    ) or await _best_effort(_context_size_from_models(settings, session), "/models")
