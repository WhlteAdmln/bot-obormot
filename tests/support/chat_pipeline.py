# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Fakes for the chat pipeline dependencies."""

import asyncio
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from contextlib import contextmanager

from bot_obormot.services.llm.fitting import ContextFit


class FakePipelineDatabase:
    """Record the pipeline's database calls and return configured values."""

    def __init__(
        self,
        *,
        history_limit: int = 10,
        prune_error: Exception | None = None,
    ) -> None:
        """Store the history limit and the optional pruning failure."""
        self.history_limit = history_limit
        self.prune_error = prune_error
        self.calls: list[tuple[object, ...]] = []

    async def get_system_prompt(self, user_id: int) -> str:
        """Return a fixed system prompt."""
        self.calls.append(("system_prompt", user_id))
        return "system"

    async def get_history_limit(self, user_id: int) -> int:
        """Return the configured history limit."""
        self.calls.append(("history_limit", user_id))
        return self.history_limit

    async def get_history(self, user_id: int, limit: int | None) -> list[object]:
        """Record the requested limit and return a one-message history."""
        self.calls.append(("history", user_id, limit))
        return [{"role": "user", "content": "old"}]

    async def add_exchange(self, *args: object, **kwargs: object) -> None:
        """Record a saved exchange."""
        self.calls.append(("save", args, kwargs))

    async def prune_history(self, user_id: int) -> None:
        """Record pruning or raise the configured failure."""
        self.calls.append(("prune", user_id))
        if self.prune_error is not None:
            raise self.prune_error

    def calls_named(self, name: str) -> list[tuple[object, ...]]:
        """Return the recorded calls with the given name."""
        return [call for call in self.calls if call[0] == name]


class FakePipelineLLM:
    """Stream configured chunks and record the fitted messages.

    The reasoning pieces go to the reasoning follower before the chunks. An
    endless stream waits for more text after its chunks until it is closed.
    """

    def __init__(
        self,
        chunks: Sequence[str],
        *,
        endless: bool = False,
        reasoning: Sequence[str] = (),
        context_size: int | None = 8192,
    ) -> None:
        """Store the chunks, the reasoning, whether the stream ends and the size."""
        self.chunks = tuple(chunks)
        self.context_size = context_size
        self.endless = endless
        self.reasoning = tuple(reasoning)
        self.streamed: list[object] = []
        self.fit_arguments: dict[str, object] = {}
        self.closed = False

    async def fit_messages_to_context(self, **kwargs: object) -> ContextFit:
        """Return the fitted messages as one marker with the configured size."""
        self.fit_arguments = dict(kwargs)
        return ContextFit(
            messages=[kwargs["history"]],
            prompt_tokens=0,
            dropped_history_messages=0,
            context_size=self.context_size,
        )

    async def stream(
        self,
        messages: object,
        *,
        on_reasoning: Callable[[str], None] | None = None,
    ) -> AsyncIterator[str]:
        """Record the messages, report the reasoning and yield the chunks."""
        self.streamed.append(messages)
        with self._closing():
            for piece in self.reasoning:
                if on_reasoning is not None:
                    on_reasoning(piece)
            for chunk in self.chunks:
                yield chunk
            if self.endless:
                await asyncio.Future()

    @contextmanager
    def _closing(self) -> Iterator[None]:
        try:
            yield
        finally:
            self.closed = True
