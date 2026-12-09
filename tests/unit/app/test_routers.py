# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the dispatcher configuration of middleware and routers."""

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from aiogram import Bot, Dispatcher, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramNetworkError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import (
    GetMe,
    GetMyDescription,
    GetMyShortDescription,
    SetMySettings,
)
from aiogram.types import (
    Chat,
    Message,
    MessageGenerationStopped,
    MessageOriginHiddenUser,
    Update,
    User,
)

from bot_obormot.app import routers as app_routers
from bot_obormot.app.routers import configure_dispatcher
from bot_obormot.handlers.chat.handler import ChatRuntime
from bot_obormot.services.capabilities import Capabilities, detect_capabilities
from bot_obormot.services.telegram.limit import FileLimit
from tests.support.chat_handler import RecordingAggregator
from tests.support.dispatcher import SETTINGS, USER_ID, AccessDatabase
from tests.support.settings import make_settings
from tests.support.telegram import (
    FakeTelegramSession,
    make_bot_info,
    make_message,
    make_update,
)


def _shared_chat_update(update_id: int, chat_type: str, text: str) -> Update:
    return Update(
        update_id=update_id,
        message=Message(
            message_id=update_id,
            date=datetime(2026, 12, 6, 9, 41, tzinfo=UTC),
            chat=Chat(id=-1002417730955, type=chat_type),
            from_user=User(id=USER_ID, is_bot=False, first_name="Участник"),
            text=text,
        ),
    )


@pytest.fixture(name="aggregator")
def fixture_aggregator() -> RecordingAggregator:
    """Record the texts registered for aggregation, each as a continuation."""
    aggregator = RecordingAggregator([])
    aggregator.result = None
    return aggregator


@pytest.fixture(name="dispatcher")
def fixture_dispatcher(aggregator: RecordingAggregator) -> Dispatcher:
    """Create a configured dispatcher that aggregates through the recorder."""
    return configure_dispatcher(
        Dispatcher(storage=MemoryStorage()),
        SETTINGS,
        message_aggregator=aggregator,
    )


@pytest.fixture(name="chat_runtimes")
def fixture_chat_runtimes(monkeypatch: pytest.MonkeyPatch) -> list[ChatRuntime]:
    """Record the runtime that the configured dispatcher gives the chat router."""
    runtimes: list[ChatRuntime] = []

    def create_router(runtime: ChatRuntime) -> Router:
        runtimes.append(runtime)
        return Router()

    monkeypatch.setattr(
        app_routers, "chat", SimpleNamespace(create_router=create_router)
    )
    return runtimes


def test_configure_dispatcher_gives_the_chat_the_configured_file_limit(
    chat_runtimes: list[ChatRuntime],
) -> None:
    settings = make_settings(
        TELEGRAM_API_URL="http://172.18.0.5:8081",
        TELEGRAM_API_LOCAL=True,
        TELEGRAM_MAX_FILE_MB=640,
    )
    configure_dispatcher(Dispatcher(storage=MemoryStorage()), settings)
    expected = [FileLimit(640)]
    actual = [runtime.limit for runtime in chat_runtimes]
    assert actual == expected, "the chat did not get the configured file limit"


def test_configured_dispatcher_receives_stopped_generations(
    dispatcher: Dispatcher,
) -> None:
    update_type = "stopped_message_generation"
    assert update_type in dispatcher.resolve_used_update_types(), (
        "the bot does not ask Telegram for stopped generations"
    )


@pytest.mark.asyncio
async def test_configured_dispatcher_checks_access_of_a_stopped_generation(
    dispatcher: Dispatcher,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    access_database: AccessDatabase,
) -> None:
    _, bot, _ = dispatcher_runtime
    await dispatcher.feed_update(
        bot,
        Update(
            update_id=61,
            stopped_message_generation=MessageGenerationStopped(
                chat=Chat(id=USER_ID, type="private"), draft_id=3917
            ),
        ),
    )
    expected = 1
    assert access_database.scenario.lookups == expected, "access was not checked"


@pytest.mark.asyncio
async def test_configured_dispatcher_registers_text_parts_in_arrival_order(
    dispatcher: Dispatcher,
    aggregator: RecordingAggregator,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    access_database: AccessDatabase,
) -> None:
    long_part = ("Длинная часть, строка девять; " * 140)[:4080]
    short_part = ("хвост сообщения 17 " * 70)[:1159]
    access_database.scenario.overtaken = True
    _, bot, _ = dispatcher_runtime
    await asyncio.gather(
        dispatcher.feed_update(
            bot,
            make_update(
                update_id=51,
                message=make_message(
                    message_id=71, chat_id=USER_ID, user_id=USER_ID, text=long_part
                ),
            ),
        ),
        dispatcher.feed_update(
            bot,
            make_update(
                update_id=52,
                message=make_message(
                    message_id=72, chat_id=USER_ID, user_id=USER_ID, text=short_part
                ),
            ),
        ),
    )
    expected = [long_part, short_part]
    assert aggregator.texts == expected, "a later part reached the aggregator first"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_configured_dispatcher_forbids_groups_at_startup(
    dispatcher: Dispatcher,
) -> None:
    session = FakeTelegramSession(
        {GetMe: make_bot_info(can_join_groups=True), SetMySettings: True},
        failures={
            GetMyDescription: TelegramNetworkError(GetMyDescription(), "Timeout"),
            GetMyShortDescription: TelegramNetworkError(
                GetMyShortDescription(), "Timeout"
            ),
        },
    )
    expected = [False]
    await dispatcher.emit_startup(
        bot=Bot(token=SETTINGS.BOT_TOKEN, session=session), **dispatcher.workflow_data
    )

    assert [
        request.can_join_groups
        for request in session.requests
        if isinstance(request, SetMySettings)
    ] == expected, "the startup did not forbid adding the bot to groups"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_configured_dispatcher_keeps_group_messages_out_of_the_rate_limit(
    dispatcher: Dispatcher,
    aggregator: RecordingAggregator,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    _, bot, _ = dispatcher_runtime
    for update_id in range(301, 312):
        await dispatcher.feed_update(
            bot,
            _shared_chat_update(update_id, ChatType.SUPERGROUP, f"флуд №{update_id}"),
        )
    private_text = "Личный вопрос после болтовни в группе"
    await dispatcher.feed_update(
        bot,
        make_update(
            update_id=312,
            message=make_message(
                message_id=312, chat_id=USER_ID, user_id=USER_ID, text=private_text
            ),
        ),
    )
    expected = [private_text]
    assert aggregator.texts == expected, "group messages used up the private limit"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "chat_type",
    [ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL, "unknown_chat_type"],
    ids=["group", "supergroup", "channel", "unknown-type"],
)
async def test_configured_dispatcher_ignores_shared_chat_messages_before_the_database(
    dispatcher: Dispatcher,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    access_database: AccessDatabase,
    chat_type: str,
) -> None:
    _, bot, _ = dispatcher_runtime
    await dispatcher.feed_update(
        bot, _shared_chat_update(457, chat_type, "Бот, ответь всем здесь!")
    )
    expected = 0
    assert access_database.scenario.lookups == expected, "a shared chat was processed"


@pytest.mark.asyncio
async def test_configured_dispatcher_ignores_a_stopped_generation_outside_private_chat(
    dispatcher: Dispatcher,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    access_database: AccessDatabase,
) -> None:
    _, bot, _ = dispatcher_runtime
    await dispatcher.feed_update(
        bot,
        Update(
            update_id=62,
            stopped_message_generation=MessageGenerationStopped(
                chat=Chat(id=-1003152004417, type="group"), draft_id=5081
            ),
        ),
    )
    expected = 0
    assert access_database.scenario.lookups == expected, "a group stop was processed"


def test_configured_dispatcher_keeps_the_given_capabilities() -> None:
    capabilities = Capabilities(audio=True, documents=False, video=True)
    dispatcher = configure_dispatcher(
        Dispatcher(storage=MemoryStorage(), capabilities=capabilities), SETTINGS
    )
    assert dispatcher.workflow_data["capabilities"] is capabilities, (
        "the given capabilities were replaced"
    )


def test_configured_dispatcher_detects_the_capabilities_by_default() -> None:
    settings = make_settings(TRANSCRIPTION_BASE_URL="http://10.9.8.7:5000")
    dispatcher = configure_dispatcher(Dispatcher(storage=MemoryStorage()), settings)
    assert dispatcher.workflow_data["capabilities"] == detect_capabilities(settings), (
        "the dispatcher does not hold the detected capabilities"
    )


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_configured_dispatcher_registers_a_forwarded_text_after_its_origin(
    dispatcher: Dispatcher,
    aggregator: RecordingAggregator,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    _, bot, _ = dispatcher_runtime
    origin = MessageOriginHiddenUser(
        date=datetime(2026, 8, 8, tzinfo=UTC), sender_user_name="Юля"
    )
    message = make_message(
        message_id=418, chat_id=USER_ID, user_id=USER_ID, text="Что скажешь?"
    ).model_copy(update={"forward_origin": origin})
    await dispatcher.feed_update(bot, make_update(update_id=418, message=message))
    expected = ["[Пересланное сообщение от: Юля]\nЧто скажешь?"]
    assert aggregator.texts == expected, "the origin did not reach the aggregator"
