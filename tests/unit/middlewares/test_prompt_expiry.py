# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the prompt expiry middleware."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import DeleteMessage, SendMessage
from aiogram.types import Message, MessageEntity, Update

from bot_obormot.fsm.keys import PROMPT_STATUS_MESSAGE_KEY
from bot_obormot.fsm.prompt_dialog import PromptDialog, PromptPhase
from bot_obormot.middlewares.prompt_expiry import PromptExpiryMiddleware
from tests.support.dispatcher import sent_texts
from tests.support.middleware_handler import RecordingHandler
from tests.support.settings import make_settings
from tests.support.telegram import FakeTelegramSession, deleted_messages, make_message


@pytest_asyncio.fixture(name="telegram")
async def fixture_telegram() -> AsyncIterator[tuple[Bot, FakeTelegramSession]]:
    """Create a bot whose fake Telegram session deletes and sends messages."""
    session = FakeTelegramSession(
        {DeleteMessage: True, SendMessage: make_message(message_id=977)}
    )
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        yield bot, session


@pytest.fixture(name="state")
def fixture_state() -> FSMContext:
    """Create the FSM context of one private chat in memory."""
    key = StorageKey(bot_id=7301552, chat_id=264109385, user_id=264109385)
    return FSMContext(storage=MemoryStorage(), key=key)


def _message(bot: Bot, message_id: int, text: str, date: datetime) -> Message:
    entities = (
        [MessageEntity(type="bot_command", offset=0, length=len(text))]
        if text.startswith("/")
        else None
    )
    return make_message(
        message_id=message_id,
        chat_id=264109385,
        user_id=264109385,
        text=text,
        date=date,
        entities=entities,
    ).as_(bot)


async def _open(bot: Bot, state: FSMContext, date: datetime) -> None:
    await PromptDialog(state, _message(bot, 51, "/prompt_set", date)).open()


@pytest.mark.asyncio
async def test_deletes_the_messages_of_an_expired_dialog(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, session = telegram
    await _open(bot, state, datetime(2026, 1, 19, 8, 0, tzinfo=UTC))
    message = _message(bot, 58, "Как дела?", datetime(2026, 1, 19, 8, 13, tzinfo=UTC))
    await PromptExpiryMiddleware()(RecordingHandler(), message, {"state": state})
    expected = [(264109385, 51)]
    assert deleted_messages(session) == expected, "the expired dialog stayed in chat"


@pytest.mark.asyncio
async def test_returns_an_expired_dialog_to_idle(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    await _open(bot, state, datetime(2026, 2, 7, 15, 30, tzinfo=UTC))
    message = _message(bot, 63, "Привет", datetime(2026, 2, 7, 16, 2, tzinfo=UTC))
    await PromptExpiryMiddleware()(RecordingHandler(), message, {"state": state})
    phase = await PromptDialog(state, message).phase()
    assert phase is PromptPhase.IDLE, "the expired dialog still waits"


@pytest.mark.asyncio
async def test_tells_that_the_input_expired_when_a_text_arrives(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, session = telegram
    await _open(bot, state, datetime(2026, 3, 3, 21, 45, tzinfo=UTC))
    message = _message(bot, 72, "Что почитать?", datetime(2026, 3, 4, 9, tzinfo=UTC))
    await PromptExpiryMiddleware()(RecordingHandler(), message, {"state": state})
    expected = [
        (
            "⌛ Время ввода системного промпта истекло, поэтому сообщение обработано "
            "как обычный запрос."
        )
    ]
    assert sent_texts(session) == expected, "the user was not told of the expiry"


@pytest.mark.asyncio
async def test_keeps_the_expiry_notice_as_a_temporary_message(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    await _open(bot, state, datetime(2026, 4, 11, 6, 20, tzinfo=UTC))
    date = datetime(2026, 4, 11, 6, 50, tzinfo=UTC)
    message = _message(bot, 79, "Найди рецепт", date)
    await PromptExpiryMiddleware()(RecordingHandler(), message, {"state": state})
    data = await state.get_data()
    expected_id = 977
    assert data[PROMPT_STATUS_MESSAGE_KEY] == expected_id, "the notice is not temporary"


@pytest.mark.asyncio
async def test_sends_no_notice_for_a_command_after_the_expiry(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, session = telegram
    await _open(bot, state, datetime(2026, 5, 25, 13, 5, tzinfo=UTC))
    message = _message(bot, 84, "/history", datetime(2026, 5, 25, 14, tzinfo=UTC))
    await PromptExpiryMiddleware()(RecordingHandler(), message, {"state": state})
    expected_empty: list[str] = []
    assert sent_texts(session) == expected_empty, "a command got the expiry notice"


@pytest.mark.asyncio
async def test_keeps_a_dialog_that_still_waits(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, session = telegram
    await _open(bot, state, datetime(2026, 6, 14, 10, 10, tzinfo=UTC))
    date = datetime(2026, 6, 14, 10, 19, tzinfo=UTC)
    message = _message(bot, 91, "Будь краток", date)
    await PromptExpiryMiddleware()(RecordingHandler(), message, {"state": state})
    expected_empty: list[tuple[int | str, int]] = []
    assert deleted_messages(session) == expected_empty, "a waiting dialog was closed"


@pytest.mark.asyncio
async def test_passes_the_message_to_the_handler_after_the_expiry(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    await _open(bot, state, datetime(2026, 8, 2, 23, 1, tzinfo=UTC))
    handler = RecordingHandler()
    message = _message(bot, 97, "Который час?", datetime(2026, 8, 3, 0, 5, tzinfo=UTC))
    await PromptExpiryMiddleware()(handler, message, {"state": state})
    expected_events = [message]
    assert handler.events == expected_events, "the expired text did not go on"


@pytest.mark.asyncio
async def test_returns_the_handler_result(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    expected = "результат обработчика"
    message = _message(bot, 103, "Погода?", datetime(2026, 10, 6, tzinfo=UTC))
    result = await PromptExpiryMiddleware()(
        RecordingHandler(expected), message, {"state": state}
    )
    assert result == expected, "the middleware lost the handler result"


@pytest.mark.asyncio
async def test_passes_a_message_without_fsm_state_to_the_handler(
    telegram: tuple[Bot, FakeTelegramSession],
) -> None:
    bot, _ = telegram
    handler = RecordingHandler()
    message = _message(bot, 108, "Ау", datetime(2026, 12, 1, tzinfo=UTC))
    await PromptExpiryMiddleware()(handler, message, {})
    expected_events = [message]
    assert handler.events == expected_events, "a message without state was lost"


@pytest.mark.asyncio
async def test_passes_a_non_message_event_to_the_handler() -> None:
    event = Update(update_id=8164)
    handler = RecordingHandler()
    await PromptExpiryMiddleware()(handler, event, {})
    expected_events = [event]
    assert handler.events == expected_events, "a non-message event was lost"
