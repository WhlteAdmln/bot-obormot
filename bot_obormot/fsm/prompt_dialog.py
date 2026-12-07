# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Explicit state of the personal prompt input dialog."""

import logging
from datetime import timedelta
from enum import Enum
from typing import TYPE_CHECKING, cast

from aiogram.exceptions import TelegramAPIError

from bot_obormot.fsm.keys import PROMPT_FLOW_KEY, PROMPT_INPUT_DATE_KEY
from bot_obormot.fsm.states import PromptStates

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.fsm.context import FSMContext
    from aiogram.types import Message

logger = logging.getLogger("bot_obormot.fsm.prompt_dialog")
PROMPT_INPUT_TIMEOUT = timedelta(minutes=10)


class PromptPhase(Enum):
    """Phase of the prompt input dialog at the date of an incoming message."""

    IDLE = "idle"
    WAITING = "waiting"
    EXPIRED = "expired"


class PromptDialog:
    """Prompt input dialog of one user, seen from one incoming message.

    The dialog is idle until /prompt_set opens it, and then it waits for the
    prompt. A saved prompt, /cancel, /prompt, /prompt_reset, /start and /forget_me
    close it. Ten minutes without input expire it, which the first message after
    that time sees. While the dialog is open, the FSM data keeps the IDs of its
    messages and the date of the last input; closing it deletes those messages.
    """

    def __init__(self, state: "FSMContext", message: "Message") -> None:
        """Bind the dialog to the FSM context and the incoming message."""
        self._state = state
        self._message = message

    async def phase(self) -> PromptPhase:
        """Return the phase of the dialog at the date of the incoming message."""
        if await self._state.get_state() != PromptStates.waiting_for_prompt.state:
            return PromptPhase.IDLE
        data = await self._state.get_data()
        now = self._message.date.timestamp()
        idle = now - data.get(PROMPT_INPUT_DATE_KEY, now)
        if idle > PROMPT_INPUT_TIMEOUT.total_seconds():
            return PromptPhase.EXPIRED
        return PromptPhase.WAITING

    async def open(self) -> None:
        """Start waiting for a prompt and keep the incoming message for deletion."""
        await self._state.set_state(PromptStates.waiting_for_prompt)
        await self.track(self._message)

    async def track(self, *messages: "Message") -> None:
        """Keep the messages for deletion and count the incoming one as input."""
        data = await self._state.get_data()
        ids: list[int] = data.get(PROMPT_FLOW_KEY, [])
        ids.extend(
            message.message_id for message in messages if message.message_id not in ids
        )
        await self._state.update_data(
            {
                PROMPT_FLOW_KEY: ids,
                PROMPT_INPUT_DATE_KEY: self._message.date.timestamp(),
            }
        )

    async def close(self, *messages: "Message") -> None:
        """Return to idle and delete the dialog messages and the given ones."""
        data = await self._state.get_data()
        ids = set(data.get(PROMPT_FLOW_KEY, []))
        ids.update(message.message_id for message in messages)
        await self._state.set_state(None)
        await self._state.set_data(
            {
                key: value
                for key, value in data.items()
                if key not in {PROMPT_FLOW_KEY, PROMPT_INPUT_DATE_KEY}
            }
        )
        bot = cast("Bot", self._message.bot)
        for message_id in sorted(ids, reverse=True):
            try:
                await bot.delete_message(
                    chat_id=self._message.chat.id, message_id=message_id
                )
            except TelegramAPIError:
                logger.warning(
                    "Could not delete prompt dialog message %s in chat %s",
                    message_id,
                    self._message.chat.id,
                    exc_info=True,
                )


async def awaiting(message: "Message", state: "FSMContext") -> bool:
    """Tell a handler filter whether the dialog waits for a prompt."""
    return await PromptDialog(state, message).phase() is PromptPhase.WAITING
