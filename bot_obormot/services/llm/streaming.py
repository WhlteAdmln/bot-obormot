# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Stream generation through the OpenAI-compatible API."""

import json
import logging
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from http import HTTPStatus
from typing import NotRequired, Protocol, TypedDict, TypeGuard

import aiohttp

from bot_obormot.common.llm_messages import ChatMessage
from bot_obormot.common.text import log_safe
from bot_obormot.errors import (
    LLMAPIError,
    LLMEmptyResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from bot_obormot.services.llm.constants import FINISH_REASON_LENGTH
from bot_obormot.settings import Settings

_STREAM_DONE = "[DONE]"

logger = logging.getLogger(__name__)


class _ChunkDelta(TypedDict):
    """The part of a streamed choice delta that the stream reads."""

    content: NotRequired[str | None]
    reasoning_content: NotRequired[str | None]
    reasoning: NotRequired[str | None]


class _ChunkChoice(TypedDict):
    """The part of a streamed choice that the stream reads."""

    delta: NotRequired[_ChunkDelta]
    finish_reason: NotRequired[str | None]


class _StreamChunk(TypedDict):
    """The part of a server-sent chat/completions chunk that the stream reads."""

    choices: NotRequired[list[_ChunkChoice]]


class _CompletionPayload(TypedDict):
    """The chat/completions request body of a streamed generation."""

    model: str
    messages: list[ChatMessage]
    temperature: float
    top_p: float
    max_tokens: int
    stream: bool


class StreamingClient(Protocol):
    """Minimal client interface for streaming generation."""

    @property
    def settings(self) -> Settings:
        """Return the client settings."""
        ...

    async def get_session(self) -> aiohttp.ClientSession:
        """Return the shared HTTP session."""
        ...

    def normalize_messages(
        self,
        messages: Sequence[object],
    ) -> list[ChatMessage]:
        """Normalize messages for the LLM API."""
        ...


@dataclass
class _StreamState:
    """Tracks what the server produced while the response is streamed.

    Each piece of reasoning text goes to ``on_reasoning``, if it is set.
    """

    on_reasoning: Callable[[str], None] | None = None
    answered: bool = False
    reasoned: bool = False
    finish_reason: str | None = None

    def read(self, chunk: _StreamChunk) -> str | None:
        """Return the answer text of a chunk and remember how it went."""
        choices = chunk.get("choices", [])

        if not choices:
            return None

        choice = choices[0]
        delta = choice.get("delta", {})

        finish_reason = choice.get("finish_reason")

        if finish_reason:
            self.finish_reason = finish_reason

        self._reason(delta.get("reasoning_content") or delta.get("reasoning"))

        content = delta.get("content")

        if isinstance(content, str) and content:
            self.answered = True
            return content

        return None

    def _reason(self, reasoning: object) -> None:
        """Remember that the model reasoned and pass on a reasoning text."""
        if not reasoning:
            return

        self.reasoned = True

        if isinstance(reasoning, str) and self.on_reasoning is not None:
            self.on_reasoning(reasoning)

    def check_finished(self) -> None:
        """Report a response that was cut by the max_tokens limit."""
        if self.finish_reason != FINISH_REASON_LENGTH:
            return

        logger.warning(
            "LLM stopped at the max_tokens limit: answer_produced=%s, "
            "reasoning_seen=%s. Consider raising LLM_MAX_TOKENS.",
            self.answered,
            self.reasoned,
        )

        if not self.answered:
            raise LLMEmptyResponseError(self.finish_reason)


def _has_chunk_shape(chunk: object) -> TypeGuard[_StreamChunk]:
    """Return whether a decoded chunk has the objects the stream reads."""
    if not isinstance(chunk, dict):
        return False

    choices = chunk.get("choices") or []
    first = choices[0] if isinstance(choices, list) and choices else {}

    return (
        isinstance(choices, list)
        and isinstance(first, dict)
        and isinstance(first.get("delta", {}), dict)
    )


@contextmanager
def _translated_transport_errors() -> Iterator[None]:
    """Translate transport failures into the application's LLM errors."""
    try:
        yield
    except TimeoutError as error:
        msg = "LLM generation timed out"
        raise LLMTimeoutError(msg) from error
    except aiohttp.ClientError as error:
        msg = "Could not connect to LLM server"
        raise LLMUnavailableError(msg) from error


def _completion_payload(
    settings: Settings,
    messages: list[ChatMessage],
) -> _CompletionPayload:
    """Build the chat/completions request body for a streamed generation."""
    return {
        "model": settings.LLM_MODEL,
        "messages": messages,
        "temperature": settings.LLM_TEMPERATURE,
        "top_p": settings.LLM_TOP_P,
        "max_tokens": settings.LLM_MAX_TOKENS,
        "stream": True,
    }


async def _check_status(response: aiohttp.ClientResponse) -> None:
    """Raise the API error of a response that did not succeed."""
    if response.status != HTTPStatus.OK:
        detail = await response.text()
        logger.error(
            "chat/completions failed: HTTP %s: %s",
            response.status,
            log_safe(detail, 300),
        )
        raise LLMAPIError(response.status, detail)


def _event_data(raw_line: bytes) -> str | None:
    """Return the data of a server-sent ``data:`` line, or None for other lines."""
    line = raw_line.decode("utf-8").strip()

    if not line or not line.startswith("data:"):
        return None

    return line[5:].strip()


def _decode_chunk(data: str, status: int) -> _StreamChunk | None:
    """Decode a stream chunk; return None for invalid JSON, raise for bad shape."""
    try:
        chunk: object = json.loads(data)
    except json.JSONDecodeError:
        logger.warning("Invalid LLM stream chunk: %s", log_safe(data, 300))
        return None

    if not _has_chunk_shape(chunk):
        logger.error("Malformed LLM stream chunk: %s", log_safe(data, 300))
        raise LLMAPIError(status, "Malformed stream chunk")

    return chunk


async def _stream_contents(
    client: StreamingClient,
    url: str,
    payload: _CompletionPayload,
    on_reasoning: Callable[[str], None] | None,
) -> AsyncIterator[str]:
    """Post the request and yield the answer text of each server-sent chunk."""
    state = _StreamState(on_reasoning=on_reasoning)
    session = await client.get_session()

    async with session.post(url, json=payload) as response:
        await _check_status(response)

        async for raw_line in response.content:
            data = _event_data(raw_line)

            if data is None:
                continue

            if data == _STREAM_DONE:
                break

            chunk = _decode_chunk(data, response.status)

            if chunk is None:
                continue

            content = state.read(chunk)

            if content:
                yield content

        state.check_finished()


async def stream_unlimited(
    client: StreamingClient,
    messages: list[ChatMessage],
    on_reasoning: Callable[[str], None] | None = None,
) -> AsyncIterator[str]:
    """Yield response chunks without semaphore management.

    Each piece of reasoning text goes to *on_reasoning* instead, if it is set.
    """
    settings = client.settings
    url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
    payload = _completion_payload(settings, client.normalize_messages(messages))

    with _translated_transport_errors():
        async for content in _stream_contents(client, url, payload, on_reasoning):
            yield content
