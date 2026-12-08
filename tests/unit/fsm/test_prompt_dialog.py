# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the prompt input dialog."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import DeleteMessage, DeleteMessages
from aiogram.types import Message

from bot_obormot.fsm.prompt_dialog import PromptDialog, PromptPhase, awaiting
from bot_obormot.fsm.temporary_messages import TemporaryMessages
from tests.support.settings import make_settings
from tests.support.telegram import FakeTelegramSession, deleted_messages, make_message


@pytest_asyncio.fixture(name="telegram")
async def fixture_telegram() -> AsyncIterator[tuple[Bot, FakeTelegramSession]]:
    """Create a bot whose fake Telegram session accepts message deletions."""
    session = FakeTelegramSession({DeleteMessages: True})
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        yield bot, session


@pytest.fixture(name="state")
def fixture_state() -> FSMContext:
    """Create the FSM context of one private chat in memory."""
    key = StorageKey(bot_id=7301552, chat_id=318264507, user_id=318264507)
    return FSMContext(storage=MemoryStorage(), key=key)


def _message(bot: Bot, message_id: int, date: datetime) -> Message:
    return make_message(
        message_id=message_id,
        chat_id=318264507,
        user_id=318264507,
        text="Отвечай как пират",
        date=date,
    ).as_(bot)


@pytest.mark.asyncio
async def test_starts_in_the_idle_phase(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    date = datetime(2026, 3, 14, 9, 26, 53, tzinfo=UTC)
    phase = await PromptDialog(state, _message(bot, 412, date)).phase()
    assert phase is PromptPhase.IDLE, "a fresh dialog does not start idle"


@pytest.mark.asyncio
async def test_open_waits_for_the_prompt(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    dialog = PromptDialog(state, _message(bot, 418, datetime(2026, 5, 2, tzinfo=UTC)))
    await dialog.open()
    assert await dialog.phase() is PromptPhase.WAITING, "an opened dialog does not wait"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("later", "expected"),
    [
        pytest.param(
            datetime(2026, 7, 9, 18, 14, 3, tzinfo=UTC), PromptPhase.WAITING, id="edge"
        ),
        pytest.param(
            datetime(2026, 7, 9, 18, 14, 4, tzinfo=UTC), PromptPhase.EXPIRED, id="late"
        ),
        pytest.param(
            datetime(2026, 7, 16, 11, 2, tzinfo=UTC), PromptPhase.EXPIRED, id="week"
        ),
    ],
)
async def test_expires_after_ten_minutes_without_input(
    telegram: tuple[Bot, FakeTelegramSession],
    state: FSMContext,
    later: datetime,
    expected: PromptPhase,
) -> None:
    bot, _ = telegram
    await PromptDialog(
        state, _message(bot, 523, datetime(2026, 7, 9, 18, 4, 3, tzinfo=UTC))
    ).open()
    phase = await PromptDialog(state, _message(bot, 531, later)).phase()
    assert phase is expected, "the dialog expired at a wrong time"


@pytest.mark.asyncio
async def test_counts_the_timeout_from_the_last_input(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    await PromptDialog(
        state, _message(bot, 604, datetime(2026, 9, 21, 7, 0, tzinfo=UTC))
    ).open()
    input_message = _message(bot, 611, datetime(2026, 9, 21, 7, 8, tzinfo=UTC))
    await PromptDialog(state, input_message).track(input_message)
    phase = await PromptDialog(
        state, _message(bot, 619, datetime(2026, 9, 21, 7, 17, tzinfo=UTC))
    ).phase()
    assert phase is PromptPhase.WAITING, "an input did not extend the dialog"


@pytest.mark.asyncio
async def test_close_returns_to_the_idle_phase(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    dialog = PromptDialog(state, _message(bot, 702, datetime(2026, 2, 3, tzinfo=UTC)))
    await dialog.open()
    await dialog.close()
    assert await dialog.phase() is PromptPhase.IDLE, "a closed dialog still waits"


@pytest.mark.asyncio
async def test_close_deletes_the_tracked_and_the_given_messages(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, session = telegram
    date = datetime(2026, 11, 28, 22, 41, tzinfo=UTC)
    dialog = PromptDialog(state, _message(bot, 41, date))
    await dialog.open()
    await dialog.track(_message(bot, 900, date))
    await dialog.close(_message(bot, 47, date))
    expected = [(318264507, 900), (318264507, 47), (318264507, 41)]
    assert deleted_messages(session) == expected, "the dialog messages remain"


@pytest.mark.asyncio
async def test_close_deletes_the_dialog_messages_with_one_request(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, session = telegram
    date = datetime(2026, 10, 17, 6, 52, tzinfo=UTC)
    dialog = PromptDialog(state, _message(bot, 263, date))
    await dialog.open()
    await dialog.track(_message(bot, 270, date))
    await dialog.close(_message(bot, 274, date))
    expected = [DeleteMessages]
    assert [type(request) for request in session.requests] == expected, (
        "the dialog messages were not deleted with one request"
    )


@pytest.mark.asyncio
async def test_close_returns_to_idle_when_a_deletion_fails(
    state: FSMContext,
) -> None:
    session = FakeTelegramSession(
        failures={
            method: TelegramBadRequest(
                DeleteMessage(chat_id=318264507, message_id=86),
                "message to delete not found",
            )
            for method in (DeleteMessage, DeleteMessages)
        }
    )
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        dialog = PromptDialog(
            state, _message(bot, 86, datetime(2026, 4, 8, tzinfo=UTC))
        )
        await dialog.open()
        await dialog.close()
    assert await dialog.phase() is PromptPhase.IDLE, "a failed deletion kept the dialog"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        pytest.param((datetime(2026, 6, 1, 12, 3, tzinfo=UTC), True), id="waiting"),
        pytest.param((datetime(2026, 6, 1, 12, 31, tzinfo=UTC), False), id="expired"),
    ],
)
async def test_awaiting_matches_only_a_dialog_that_waits(
    telegram: tuple[Bot, FakeTelegramSession],
    state: FSMContext,
    case: tuple[datetime, bool],
) -> None:
    bot, _ = telegram
    later, expected = case
    await PromptDialog(
        state, _message(bot, 805, datetime(2026, 6, 1, 12, 0, tzinfo=UTC))
    ).open()
    result = await awaiting(_message(bot, 809, later), state)
    assert result is expected, "the filter misread the dialog phase"


@pytest.mark.asyncio
async def test_awaiting_ignores_an_idle_dialog(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    message = _message(bot, 933, datetime(2026, 8, 30, tzinfo=UTC))
    result = await awaiting(message, state)
    assert result is False, "the filter matched an idle dialog"


@pytest.mark.asyncio
async def test_close_keeps_the_temporary_messages_of_other_handlers(
    telegram: tuple[Bot, FakeTelegramSession], state: FSMContext
) -> None:
    bot, _ = telegram
    date = datetime(2026, 5, 21, 18, 4, 37, tzinfo=UTC)
    await TemporaryMessages(state).add(915)
    await PromptDialog(state, _message(bot, 922, date)).close()
    expected_ids = [915]
    assert await TemporaryMessages(state).take() == expected_ids, (
        "closing the dialog dropped a temporary message of another handler"
    )
