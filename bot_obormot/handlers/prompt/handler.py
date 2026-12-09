# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Handlers for viewing, changing and resetting the personal system prompt."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import ForceReply, Message

from bot_obormot.common.text import utf16_length
from bot_obormot.fsm.prompt_dialog import PromptDialog, awaiting
from bot_obormot.fsm.temporary_messages import TemporaryMessages
from bot_obormot.handlers.prompt import texts
from bot_obormot.services.arrival import ORDER_FLAG, ArrivalTurn
from bot_obormot.services.chat.aggregation import MessageAggregator
from bot_obormot.services.database import Database
from bot_obormot.services.telegram.command import is_command

MAX_SYSTEM_PROMPT_LENGTH = 4000
MAX_DISPLAY_LENGTH = 3500


def format_prompt(prompt: str) -> str:
    """Limit the displayed prompt to the UTF-16 units that Telegram counts."""
    if utf16_length(prompt) > MAX_DISPLAY_LENGTH:
        return (
            prompt.encode("utf-16-le")[: MAX_DISPLAY_LENGTH * 2].decode(
                "utf-16-le", errors="ignore"
            )
            + texts.PROMPT_TRUNCATION_SUFFIX
        )
    return prompt


async def send_prompt_status(
    message: Message,
    state: FSMContext,
    text: str,
) -> None:
    """Send a temporary notification and store its ID."""
    response = await message.answer(text)
    await TemporaryMessages(state).add(response.message_id)


async def show_prompt(message: Message, state: FSMContext, database: Database) -> None:
    """Display the current system prompt."""
    dialog = PromptDialog(state, message)
    await dialog.close()
    await dialog.track(message)

    if message.from_user is None:
        return

    user_id = message.from_user.id
    user_prompt = await database.get_user_system_prompt(user_id)
    current_prompt = await database.get_system_prompt(user_id)

    source = (
        texts.PERSONAL_PROMPT_SOURCE
        if user_prompt is not None
        else texts.DEFAULT_PROMPT_SOURCE
    )

    response = await message.answer(
        texts.PROMPT_DISPLAY_TEMPLATE.format(
            source=source,
            prompt=format_prompt(current_prompt),
        )
    )

    await dialog.track(response)


async def cmd_prompt(message: Message, state: FSMContext, database: Database) -> None:
    """Shows the current system prompt."""
    await show_prompt(message, state, database)


async def cmd_prompt_set(message: Message, state: FSMContext) -> None:
    """Asks the user to send a new system prompt."""
    dialog = PromptDialog(state, message)
    await dialog.open()
    response = await message.answer(
        texts.PROMPT_INPUT_TEMPLATE.format(max_length=MAX_SYSTEM_PROMPT_LENGTH),
        reply_markup=ForceReply(
            force_reply=True, input_field_placeholder=texts.PROMPT_INPUT_PLACEHOLDER
        ),
    )
    await dialog.track(response)


def _prompt_error(prompt: str) -> str | None:
    """Return the error text for an empty or too long prompt."""
    if not prompt:
        return texts.PROMPT_EMPTY_ERROR
    if len(prompt) > MAX_SYSTEM_PROMPT_LENGTH:
        return texts.PROMPT_TOO_LONG_ERROR.format(max_length=MAX_SYSTEM_PROMPT_LENGTH)
    return None


async def save_prompt(
    message: Message,
    state: FSMContext,
    database: Database,
    message_aggregator: MessageAggregator,
    arrival: ArrivalTurn,
) -> None:
    """Validates and saves the personal system prompt sent by the user."""
    if message.text is None or message.from_user is None:
        return

    await arrival.wait()
    try:
        pending = await message_aggregator.register(
            message, message.from_user.id, message.text
        )
    finally:
        arrival.release()

    dialog = PromptDialog(state, message)
    if pending is None:
        await dialog.track(message)
        return

    prompt = (await pending).strip()
    error = _prompt_error(prompt)

    if error is not None:
        await dialog.track(message)
        await send_prompt_status(message, state, error)
        return

    await database.set_system_prompt(message.from_user.id, prompt)
    await dialog.close(message)
    await send_prompt_status(message, state, texts.PROMPT_SAVED)


async def reset_prompt(message: Message, state: FSMContext, database: Database) -> None:
    """Reset the personal prompt and clear technical messages."""
    if message.from_user is None:
        return

    user_id = message.from_user.id
    user_prompt = await database.get_user_system_prompt(user_id)

    if user_prompt is not None:
        await database.delete_system_prompt(user_id)

    await PromptDialog(state, message).close(message)

    if user_prompt is None:
        await send_prompt_status(
            message,
            state,
            texts.PROMPT_RESET_ALREADY_DEFAULT,
        )
        return

    await send_prompt_status(
        message,
        state,
        texts.PROMPT_RESET_DONE,
    )


async def cmd_prompt_reset(
    message: Message, state: FSMContext, database: Database
) -> None:
    """Resets the personal system prompt to the default one."""
    await reset_prompt(message, state, database)


async def cmd_cancel(message: Message, state: FSMContext) -> None:
    """Cancels the system prompt input."""
    await PromptDialog(state, message).close(message)

    await send_prompt_status(
        message,
        state,
        texts.PROMPT_CANCELLED,
    )


async def cmd_cancel_idle(message: Message, state: FSMContext) -> None:
    """Tells the user that no input waits to be cancelled."""
    await send_prompt_status(message, state, texts.NOTHING_TO_CANCEL)


def create_router() -> Router:
    """Build a router with the system prompt commands."""
    router = Router()
    router.message.register(cmd_prompt, Command("prompt"))
    router.message.register(cmd_prompt_set, Command("prompt_set"))
    router.message.register(
        save_prompt,
        F.text,
        ~F.func(is_command),
        awaiting,
        flags={ORDER_FLAG: True},
    )
    router.message.register(cmd_prompt_reset, Command("prompt_reset"))
    router.message.register(cmd_cancel, Command("cancel"), awaiting)
    router.message.register(cmd_cancel_idle, Command("cancel"))
    return router
