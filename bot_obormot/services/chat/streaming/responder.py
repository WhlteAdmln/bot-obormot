# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Show the answer of the model as a Telegram draft while it is generated."""

import asyncio
import contextlib
import logging
import secrets
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, cast

from aiogram.types import InputRichBlockThinking, InputRichMessage, Message

from bot_obormot.services.chat.formatting import prepare_response
from bot_obormot.services.chat.formatting.prepare import MAX_RICH_MESSAGE_LENGTH
from bot_obormot.services.chat.reply import ReplyTarget
from bot_obormot.services.chat.streaming.sending import answer_plain
from bot_obormot.services.chat.streaming.settings import (
    DRAFT_KEEPALIVE_INTERVAL,
    STREAM_UPDATE_INTERVAL,
)
from bot_obormot.services.chat.streaming.texts import REQUEST_CANCELLED_TEXT

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger("bot_obormot.handlers.chat")

_MAX_DRAFT_ID = 2**31 - 1
_CUT_MARK = "…"


class ResponderState(Enum):
    """Stage of the draft of one answer.

    ``IDLE`` shows nothing yet, ``DRAFTING`` shows a draft, ``FAILED`` stopped
    the drafts after a Telegram error and ``FINISHED`` sends no more drafts.
    """

    IDLE = "idle"
    DRAFTING = "drafting"
    FAILED = "failed"
    FINISHED = "finished"


@dataclass(frozen=True)
class StreamingResponderOptions:
    """Timing of the drafts.

    A draft is sent no more often than every ``update_interval`` seconds and
    at least every ``keepalive_interval`` seconds, so it does not expire.
    """

    update_interval: float = STREAM_UPDATE_INTERVAL
    keepalive_interval: float = DRAFT_KEEPALIVE_INTERVAL


_DEFAULT_STREAMING_RESPONDER_OPTIONS: StreamingResponderOptions = (
    StreamingResponderOptions()
)


def _ending(text: str) -> str:
    """Return the end of *text* that fits into a rich message, marking a cut."""
    if len(text) <= MAX_RICH_MESSAGE_LENGTH:
        return text
    return _CUT_MARK + text[len(_CUT_MARK) - MAX_RICH_MESSAGE_LENGTH :]


async def _pause(event: asyncio.Event, seconds: float) -> None:
    """Wait until *event* is set, at most *seconds*."""
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(event.wait(), max(seconds, 0))


# pylint: disable-next=too-many-instance-attributes  # draft state and timing
class StreamingResponder:
    """Show the answer of the model as a draft in the chat while it is generated.

    The draft shows Telegram's placeholder until the first text arrives, then
    the neutralized text up to the rich message limits. While the model
    reasons and no text has arrived, the draft shows the end of the reasoning
    as plain text in a thinking block instead. The draft disappears when the
    bot sends the final answer, which is not the job of this class.
    """

    def __init__(
        self,
        message: Message,
        user_id: int,
        *,
        reply_to: ReplyTarget | None = None,
        options: StreamingResponderOptions = _DEFAULT_STREAMING_RESPONDER_OPTIONS,
    ) -> None:
        """Store the dependencies and start without a draft."""
        self.message = message
        self.user_id = user_id
        self.reply_to = reply_to
        self.options = options
        self.state = ResponderState.IDLE
        self._draft_id = secrets.randbelow(_MAX_DRAFT_ID) + 1
        self._text = ""
        self._reasoning = ""
        self._wake = asyncio.Event()
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Show the placeholder draft and keep the draft alive until the finish."""
        if self.state is ResponderState.IDLE:
            await self._draft()
        if self.state is ResponderState.DRAFTING and self._task is None:
            self._task = asyncio.create_task(self._run())

    @property
    def draft_id(self) -> int:
        """Return the identifier of the drafts of this answer."""
        return self._draft_id

    def on_update(self, current_text: str) -> None:
        """Remember the text generated so far for the next draft."""
        if self.state in {ResponderState.IDLE, ResponderState.DRAFTING}:
            self._text = current_text
            self._wake.set()

    def on_reasoning(self, current_reasoning: str) -> None:
        """Remember the reasoning generated so far for the next draft."""
        if self.state in {ResponderState.IDLE, ResponderState.DRAFTING}:
            self._reasoning = current_reasoning
            self._wake.set()

    async def finish(self) -> None:
        """Stop the drafts and wait for a draft that is being sent."""
        self._stop.set()
        self._wake.set()
        if self._task is not None:
            await self._task
        self._enter(ResponderState.FINISHED)

    async def cancel(self) -> None:
        """Stop the drafts and replace a shown draft with the cancellation text."""
        try:
            await asyncio.shield(self._cancel())
        except asyncio.CancelledError:
            logger.debug("Cancellation of the draft was cancelled", exc_info=True)
            raise

    async def _cancel(self) -> None:
        """Stop the drafts and send the cancellation text if a draft was shown."""
        shown = self.state is ResponderState.DRAFTING
        await self.finish()
        if not shown:
            return
        try:
            await answer_plain(self.message, [REQUEST_CANCELLED_TEXT], self.reply_to)
        except Exception:
            logger.debug("Could not send the cancellation text", exc_info=True)

    async def _run(self) -> None:
        """Send the latest text when it changes or the draft is about to expire."""
        options = self.options
        while self.state is ResponderState.DRAFTING:
            await _pause(self._stop, options.update_interval)
            await _pause(
                self._wake, options.keepalive_interval - options.update_interval
            )
            self._wake.clear()
            if self._stop.is_set():
                return
            await self._draft()

    async def _draft(self) -> None:
        """Send the current draft; a Telegram error ends the drafts of the answer."""
        try:
            await self._send()
        except Exception:
            self._enter(ResponderState.FAILED)
            logger.warning(
                "Could not send the answer draft for user_id=%s",
                self.user_id,
                exc_info=True,
            )
            return
        self._enter(ResponderState.DRAFTING)

    def _enter(self, state: ResponderState) -> None:
        """Move to *state*."""
        self.state = state

    def _rich_message(self) -> InputRichMessage | None:
        """Return the first rich part of the text, else the reasoning, if any."""
        parts = prepare_response(self._text)
        if parts:
            return InputRichMessage(markdown=parts[0].markdown)
        reasoning = self._reasoning.strip()
        if not reasoning:
            return None
        return InputRichMessage(
            blocks=[InputRichBlockThinking(text=_ending(reasoning))]
        )

    async def _send(self) -> None:
        """Send the placeholder, the text or the reasoning as the draft.

        The draft shows the stop button and stays in the chat after a stop.
        """
        bot = cast("Bot", self.message.bot)
        chat_id = self.message.chat.id
        rich_message = self._rich_message()
        if rich_message is None:
            await bot.send_message_draft(
                chat_id=chat_id,
                draft_id=self._draft_id,
                text="",
                can_stop=True,
                keep_on_stop=True,
            )
            return
        await bot.send_rich_message_draft(
            chat_id=chat_id,
            draft_id=self._draft_id,
            rich_message=rich_message,
            can_stop=True,
            keep_on_stop=True,
        )


__all__ = ["ResponderState", "StreamingResponder", "StreamingResponderOptions"]
