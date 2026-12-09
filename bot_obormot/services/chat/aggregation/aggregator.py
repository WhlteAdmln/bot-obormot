# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Aggregation of consecutive text messages from one user."""

import asyncio
import logging
import time
from typing import Self

from aiogram.types import Message

from bot_obormot.common.text import utf16_length
from bot_obormot.common.validation import MAX_INPUT_TEXT_LENGTH
from bot_obormot.services.chat.aggregation.config import (
    MESSAGE_AGGREGATION_WINDOW,
    MESSAGE_LENGTH_THRESHOLD,
)
from bot_obormot.services.chat.aggregation.state import _AggregationState

logger = logging.getLogger("bot_obormot.services.chat.aggregation.aggregator")
_utf16_length = utf16_length


class AggregatedText(str):
    """Collected text that remembers the last message it was built from.

    It behaves exactly like ``str``; ``last_message`` is the message that
    the response must be linked to (``reply_parameters``).
    """

    __slots__ = ("last_message",)

    last_message: Message | None

    def __new__(
        cls,
        text: str,
        last_message: Message | None = None,
    ) -> Self:
        """Create the text together with its last source message."""
        instance = super().__new__(cls, text)
        instance.last_message = last_message
        return instance


def _joined(state: _AggregationState) -> AggregatedText:
    return AggregatedText("\n".join(state.parts), state.last_message)


def _split_length(message: Message) -> int:
    """Return the length Telegram counts when it splits a long text into parts."""
    return _utf16_length(message.text or "")


class MessageAggregator:
    """Aggregate consecutive text messages from one user."""

    def __init__(self) -> None:
        """Create empty per-user aggregation state."""
        self._states: dict[int, _AggregationState] = {}
        self._lock = asyncio.Lock()
        self._tasks: set[asyncio.Task[None]] = set()

    async def collect(self, message: Message) -> str | None:
        """Return collected text or None for a continuation part.

        Return None when the message is accepted as a continuation. For
        aggregated text the result is an :class:`AggregatedText` that knows
        the last message of the request.
        """
        text = message.text

        if not text or message.from_user is None:
            return text

        pending = await self.register(message, message.from_user.id, text)
        return None if pending is None else await pending

    async def register(
        self, message: Message, user_id: int, text: str
    ) -> asyncio.Future[str] | None:
        """Return the future text of a request, or None for a continuation part.

        The request collects the given text of each part, while the threshold
        measures the text Telegram split. The future resolves at once for a
        short message and after the aggregation window for a long one. It is
        shielded, so cancelling a waiter does not cancel the shared aggregation.
        """
        outcome = await self._register_part(message, text, user_id)
        if outcome is None:
            return None
        if isinstance(outcome, asyncio.Future):
            return asyncio.shield(outcome)
        future: asyncio.Future[str] = asyncio.get_running_loop().create_future()
        future.set_result(outcome)
        return future

    async def _register_part(
        self,
        message: Message,
        text: str,
        user_id: int,
    ) -> asyncio.Future[str] | str | None:
        """Return the shared future of a new aggregation or the immediate result."""
        part_length = _split_length(message)
        now = time.monotonic()

        async with self._lock:
            state = self._states.get(user_id)

            if state is None:
                logger.info(
                    "Message aggregation: incoming first part, "
                    "user_id=%s, length_utf16=%s",
                    user_id,
                    part_length,
                )
            elif self._absorb_continuation(user_id, state, message, text, now):
                return None

            # Do not delay short standalone messages.
            if part_length < MESSAGE_LENGTH_THRESHOLD:
                logger.debug(
                    "Message aggregation: threshold not reached, "
                    "user_id=%s, length_utf16=%s, threshold=%s",
                    user_id,
                    part_length,
                    MESSAGE_LENGTH_THRESHOLD,
                )
                return text

            return self._start_aggregation(user_id, message, text, now)

    def _absorb_continuation(
        self,
        user_id: int,
        state: _AggregationState,
        message: Message,
        text: str,
        now: float,
    ) -> bool:
        """Add a part to the active aggregation; return False if it expired."""
        elapsed = now - state.last_activity
        part_length = _split_length(message)

        logger.info(
            "Message aggregation: incoming part, "
            "user_id=%s, length_utf16=%s, "
            "interval=%.3fs, current_parts=%s",
            user_id,
            part_length,
            elapsed,
            len(state.parts),
        )

        if elapsed <= MESSAGE_AGGREGATION_WINDOW:
            collected = sum(len(part) for part in state.parts)

            # Final validation notifies the user about an oversized text.
            if collected > MAX_INPUT_TEXT_LENGTH:
                return True

            state.parts.append(text)
            state.last_message = message
            state.last_activity = now
            state.event.set()

            logger.info(
                "Message aggregation: part accepted, "
                "user_id=%s, part_number=%s, length_utf16=%s",
                user_id,
                len(state.parts),
                part_length,
            )
            return True

        # The wait window has expired. Complete the previous aggregation.
        self._states.pop(user_id, None)

        if state.future and not state.future.done():
            state.future.set_result(_joined(state))
        return False

    def _start_aggregation(
        self,
        user_id: int,
        message: Message,
        text: str,
        now: float,
    ) -> asyncio.Future[str]:
        """Register a new aggregation and its waiter task; the lock is held."""
        loop = asyncio.get_running_loop()
        future: asyncio.Future[str] = loop.create_future()
        part_length = _split_length(message)

        state = _AggregationState(
            parts=[text],
            last_activity=now,
            future=future,
            last_message=message,
        )

        self._states[user_id] = state

        logger.info(
            "Message aggregation: started, "
            "user_id=%s, first_part_length_utf16=%s, "
            "threshold=%s, waiting=%.1fs",
            user_id,
            part_length,
            MESSAGE_LENGTH_THRESHOLD,
            MESSAGE_AGGREGATION_WINDOW,
        )

        task = asyncio.create_task(
            self._wait_for_continuation(user_id, state),
            name=f"message_aggregation_{user_id}",
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return future

    async def _remaining_wait(
        self,
        user_id: int,
        state: _AggregationState,
    ) -> float | None:
        """Return the time left in the window, or None once aggregation ended."""
        async with self._lock:
            if self._states.get(user_id) is not state:
                return None

            elapsed = time.monotonic() - state.last_activity
            remaining = MESSAGE_AGGREGATION_WINDOW - elapsed

            if remaining <= 0:
                self._states.pop(user_id, None)

                result = _joined(state)

                if state.future and not state.future.done():
                    state.future.set_result(result)

                logger.info(
                    "Message aggregation: completed, "
                    "user_id=%s, parts=%s, characters=%s, "
                    "length_utf16=%s",
                    user_id,
                    len(state.parts),
                    len(result),
                    _utf16_length(result),
                )

                return None

            # Clear the event while holding the lock
            # to avoid missing a signal from the next part.
            state.event.clear()
            return remaining

    async def _abort_aggregation(self, user_id: int, state: _AggregationState) -> None:
        """Release waiters with the text collected so far after a failure."""
        async with self._lock:
            if self._states.get(user_id) is state:
                self._states.pop(user_id, None)

            if state.future and not state.future.done():
                state.future.set_result(_joined(state))

    async def _wait_until_quiet(
        self,
        user_id: int,
        state: _AggregationState,
    ) -> None:
        """Wait until no continuation arrives before the aggregation deadline."""
        while True:
            remaining = await self._remaining_wait(user_id, state)
            if remaining is None:
                return

            try:
                await asyncio.wait_for(
                    state.event.wait(),
                    timeout=remaining,
                )

            except TimeoutError:
                continue

    async def _wait_for_continuation(
        self,
        user_id: int,
        state: _AggregationState,
    ) -> None:
        """Wait for continuation and finalize aggregation after the timeout."""
        try:
            await self._wait_until_quiet(user_id, state)

        except Exception:
            logger.exception(
                "Message aggregation failed: user_id=%s",
                user_id,
            )
            await self._abort_aggregation(user_id, state)
