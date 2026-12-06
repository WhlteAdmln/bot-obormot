# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Middleware that ends a prompt input dialog after its timeout."""

from typing import TYPE_CHECKING

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from bot_obormot.fsm.keys import PROMPT_STATUS_MESSAGE_KEY
from bot_obormot.fsm.prompt_dialog import PromptDialog, PromptPhase
from bot_obormot.middlewares.aliases import MiddlewareData, NextHandler
from bot_obormot.middlewares.texts import PROMPT_INPUT_EXPIRED
from bot_obormot.services.telegram.command import is_command

if TYPE_CHECKING:
    from aiogram.fsm.context import FSMContext


class PromptExpiryMiddleware(BaseMiddleware):
    """Close an expired prompt input dialog before the handler runs.

    The handler filters already passed the message by a dialog that no longer
    waits, so a text goes to the LLM; the middleware deletes the dialog messages
    and tells the user why that text is not the prompt.
    """

    async def __call__(
        self,
        handler: NextHandler,
        event: TelegramObject,
        data: MiddlewareData,
    ) -> object:
        """Close the expired dialog of the message and pass the message on."""
        state: FSMContext | None = data.get("state")
        if isinstance(event, Message) and state is not None:
            await self._expire(event, state)
        return await handler(event, data)

    @staticmethod
    async def _expire(message: Message, state: "FSMContext") -> None:
        dialog = PromptDialog(state, message)
        if await dialog.phase() is not PromptPhase.EXPIRED:
            return
        await dialog.close()
        if message.text is None or is_command(message):
            return
        response = await message.answer(PROMPT_INPUT_EXPIRED)
        await state.update_data({PROMPT_STATUS_MESSAGE_KEY: response.message_id})
