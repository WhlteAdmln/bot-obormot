# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Stop buttons of the answers that are being generated."""

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager


class GenerationStop:
    """The stop button of one answer, which ends the generation of the answer.

    The generation runs in ``guard``. A press during it cancels its body, a
    press before it ends the body at once, and a press after it changes
    nothing. ``stopped`` tells whether a press cut the body short.
    """

    def __init__(self) -> None:
        """Start without a press."""
        self.stopped = False
        self._pressed = False
        self._scope: asyncio.Timeout | None = None

    def press(self) -> None:
        """End the guarded body as soon as possible; a repeated press is ignored."""
        if self._pressed:
            return
        self._pressed = True
        if self._scope is not None:
            self._scope.reschedule(asyncio.get_running_loop().time())

    @asynccontextmanager
    async def guard(self) -> AsyncIterator[None]:
        """Run the body until it ends or the button is pressed."""
        scope = asyncio.timeout(0 if self._pressed else None)
        self._scope = scope
        async with self._outcome(scope), scope:
            yield

    @asynccontextmanager
    async def _outcome(self, scope: asyncio.Timeout) -> AsyncIterator[None]:
        """Mark the answer stopped when *scope* expired; re-raise other timeouts."""
        try:
            yield
        except TimeoutError:
            if not scope.expired():
                raise
            self.stopped = True
        finally:
            self._scope = None


class RunningAnswers:
    """The stop buttons of the answers being generated, by chat and draft."""

    def __init__(self) -> None:
        """Start without running answers."""
        self._stops: dict[tuple[int, int], GenerationStop] = {}

    @contextmanager
    def running(self, chat_id: int, draft_id: int) -> Iterator[GenerationStop]:
        """Keep the stop button of an answer while the answer is generated."""
        key = (chat_id, draft_id)
        self._stops[key] = GenerationStop()
        try:
            yield self._stops[key]
        finally:
            del self._stops[key]

    def stop(self, chat_id: int, draft_id: int) -> None:
        """Press the stop button of a running answer; ignore an unknown one."""
        stop = self._stops.get((chat_id, draft_id))
        if stop is not None:
            stop.press()


__all__ = ["GenerationStop", "RunningAnswers"]
