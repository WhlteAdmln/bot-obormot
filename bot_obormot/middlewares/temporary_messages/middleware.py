# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Middleware that removes temporary service messages of the bot."""

from typing import TYPE_CHECKING, cast

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from bot_obormot.fsm.keys import PROMPT_FLOW_KEY
from bot_obormot.fsm.states import PromptStates
from bot_obormot.fsm.temporary_messages import TemporaryMessages
from bot_obormot.middlewares.aliases import MiddlewareData, NextHandler
from bot_obormot.services.telegram.deletion import delete_messages

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.fsm.context import FSMContext


class TemporaryMessagesCleanupMiddleware(BaseMiddleware):
    """Delete temporary service messages when the user sends another message."""

    async def __call__(
        self,
        handler: NextHandler,
        event: TelegramObject,
        data: MiddlewareData,
    ) -> object:
        """Deletes pending temporary messages before the next handler runs."""
        if not isinstance(event, Message):
            return await handler(event, data)

        state: FSMContext | None = data.get("state")

        if state is None:
            return await handler(event, data)

        temporary_ids = await TemporaryMessages(state).take()
        waiting_for_prompt = (
            await state.get_state() == PromptStates.waiting_for_prompt.state
        )
        # Preserve process messages while the user enters a new prompt.
        # Otherwise, clear the /prompt result and setup messages.
        prompt_flow_ids: list[int] = []
        if not waiting_for_prompt:
            prompt_flow_ids = (await state.get_data()).get(PROMPT_FLOW_KEY, [])
            await state.update_data({PROMPT_FLOW_KEY: []})
        # Delete prompt viewing messages or messages from a completed setup flow.
        await delete_messages(
            cast("Bot", event.bot),
            event.chat.id,
            dict.fromkeys(temporary_ids, "temporary message")
            | dict.fromkeys(
                sorted(prompt_flow_ids, reverse=True), "prompt setup flow message"
            ),
        )

        return await handler(event, data)
