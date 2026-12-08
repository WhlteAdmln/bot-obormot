# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for setting the bot descriptions at startup."""

import logging
from collections.abc import Mapping

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.methods import (
    GetMyDescription,
    GetMyShortDescription,
    SetMyDescription,
    SetMyShortDescription,
    TelegramMethod,
)
from aiogram.types import BotDescription, BotShortDescription

from bot_obormot.app.description import describe_bot
from bot_obormot.services.capabilities import Capabilities
from bot_obormot.services.database import Database
from bot_obormot.services.telegram import description
from tests.support.settings import make_settings
from tests.support.telegram import FakeTelegramSession


def _session(
    current: str,
    short: str,
    failures: Mapping[type[TelegramMethod[object]], Exception] | None = None,
) -> FakeTelegramSession:
    """Return a session with the current texts and accepting new ones."""
    return FakeTelegramSession(
        {
            GetMyDescription: BotDescription(description=current),
            GetMyShortDescription: BotShortDescription(short_description=short),
            SetMyDescription: True,
            SetMyShortDescription: True,
        },
        failures=failures,
    )


def _bot(session: FakeTelegramSession) -> Bot:
    """Return a bot that talks to the fake session."""
    return Bot(token=make_settings().BOT_TOKEN, session=session)


def _descriptions(session: FakeTelegramSession) -> list[str | None]:
    """Return the descriptions the bot set."""
    return [
        request.description
        for request in session.requests
        if isinstance(request, SetMyDescription)
    ]


def _summaries(session: FakeTelegramSession) -> list[str | None]:
    """Return the short descriptions the bot set."""
    return [
        request.short_description
        for request in session.requests
        if isinstance(request, SetMyShortDescription)
    ]


@pytest.mark.asyncio
async def test_describe_bot_sets_the_description_of_a_bot_without_one(
    test_db: Database,
) -> None:
    capabilities = Capabilities(audio=True, documents=False, video=True)
    session = _session("", "")
    expected = [description.text(capabilities)]
    await describe_bot(_bot(session), test_db, capabilities)
    assert _descriptions(session) == expected, "an empty description stayed empty"


@pytest.mark.asyncio
async def test_describe_bot_sets_the_short_description_of_a_bot_without_one(
    test_db: Database,
) -> None:
    capabilities = Capabilities(audio=False, documents=True, video=False)
    session = _session("", "")
    expected = [description.summary(capabilities)]
    await describe_bot(_bot(session), test_db, capabilities)
    assert _summaries(session) == expected, "an empty short description stayed empty"


@pytest.mark.asyncio
async def test_describe_bot_replaces_the_description_it_set_before(
    test_db: Database,
) -> None:
    capabilities = Capabilities(audio=True, documents=True, video=False)
    previous = "Описание, которое бот поставил без документов"
    await test_db.set_bot_text("description", previous)
    session = _session(previous, "")
    expected = [description.text(capabilities)]
    await describe_bot(_bot(session), test_db, capabilities)
    assert _descriptions(session) == expected, "the old description of the bot stayed"


@pytest.mark.asyncio
async def test_describe_bot_keeps_the_description_the_owner_wrote(
    test_db: Database,
) -> None:
    capabilities = Capabilities(audio=False, documents=False, video=True)
    await test_db.set_bot_text("description", "Описание, которое поставил бот")
    session = _session("Описание, которое владелец написал в BotFather", "")
    expected_empty: list[str | None] = []
    await describe_bot(_bot(session), test_db, capabilities)
    assert _descriptions(session) == expected_empty, "the owner's description was lost"


@pytest.mark.asyncio
async def test_describe_bot_keeps_the_short_description_of_a_new_installation(
    test_db: Database,
) -> None:
    capabilities = Capabilities(audio=True, documents=True, video=True)
    session = _session("", "Мой домашний бот")
    expected_empty: list[str | None] = []
    await describe_bot(_bot(session), test_db, capabilities)
    assert _summaries(session) == expected_empty, "the owner's short text was lost"


@pytest.mark.asyncio
async def test_describe_bot_logs_the_kept_description(
    test_db: Database,
    caplog: pytest.LogCaptureFixture,
) -> None:
    capabilities = Capabilities(audio=False, documents=True, video=True)
    session = _session("Бот семьи Ивановых", "")
    expected = "Kept the description of the bot, which differs from the text it set"
    with caplog.at_level(logging.INFO, logger="bot_obormot.main"):
        await describe_bot(_bot(session), test_db, capabilities)
    assert expected in caplog.messages, "the kept description was not logged"


@pytest.mark.asyncio
async def test_describe_bot_leaves_a_description_that_is_already_right(
    test_db: Database,
) -> None:
    capabilities = Capabilities(audio=True, documents=False, video=False)
    session = _session(description.text(capabilities), "")
    expected_empty: list[str | None] = []
    await describe_bot(_bot(session), test_db, capabilities)
    assert _descriptions(session) == expected_empty, "a right description was set again"


@pytest.mark.asyncio
async def test_describe_bot_records_the_description_it_set(test_db: Database) -> None:
    capabilities = Capabilities(audio=False, documents=True, video=False)
    session = _session("", "")
    expected = description.text(capabilities)
    await describe_bot(_bot(session), test_db, capabilities)
    stored = await test_db.get_bot_text("description")
    assert stored == expected, "the description the bot set was not recorded"


@pytest.mark.asyncio
async def test_describe_bot_records_a_short_description_that_is_already_right(
    test_db: Database,
) -> None:
    capabilities = Capabilities(audio=True, documents=True, video=False)
    expected = description.summary(capabilities)
    session = _session("", expected)
    await describe_bot(_bot(session), test_db, capabilities)
    stored = await test_db.get_bot_text("short description")
    assert stored == expected, "a matching short description was not recorded"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "error"),
    [
        (
            GetMyDescription,
            TelegramNetworkError(GetMyDescription(), "Request timeout error"),
        ),
        (
            SetMyDescription,
            TelegramBadRequest(SetMyDescription(), "Bad Request: text is too long"),
        ),
    ],
)
async def test_describe_bot_warns_when_telegram_fails(
    test_db: Database,
    caplog: pytest.LogCaptureFixture,
    method: type[TelegramMethod[object]],
    error: Exception,
) -> None:
    capabilities = Capabilities(audio=False, documents=False, video=False)
    session = _session("", "", failures={method: error})
    expected = (
        "bot_obormot.main",
        logging.WARNING,
        f"Could not set the description of the bot: {error}",
    )
    with caplog.at_level(logging.WARNING, logger="bot_obormot.main"):
        await describe_bot(_bot(session), test_db, capabilities)
    assert expected in caplog.record_tuples, "a Telegram failure was not a warning"


@pytest.mark.asyncio
async def test_describe_bot_sets_the_short_description_when_the_description_fails(
    test_db: Database,
) -> None:
    capabilities = Capabilities(audio=True, documents=False, video=True)
    error = TelegramNetworkError(GetMyDescription(), "Request timeout error")
    session = _session("", "", failures={GetMyDescription: error})
    expected = [description.summary(capabilities)]
    await describe_bot(_bot(session), test_db, capabilities)
    assert _summaries(session) == expected, "one failure skipped the short description"


@pytest.mark.asyncio
async def test_describe_bot_warns_when_the_database_fails(
    test_db: Database,
    caplog: pytest.LogCaptureFixture,
) -> None:
    capabilities = Capabilities(audio=True, documents=True, video=True)
    if test_db.connection is None:
        message = "the test database has no open connection"
        raise RuntimeError(message)
    await test_db.connection.execute("DROP TABLE bot_texts")
    session = _session("Текст, который поставил кто-то другой", "")
    expected = (
        "bot_obormot.main",
        logging.WARNING,
        (
            "Could not set the description of the bot: "
            "Database operation failed: get_bot_text"
        ),
    )
    with caplog.at_level(logging.WARNING, logger="bot_obormot.main"):
        await describe_bot(_bot(session), test_db, capabilities)
    assert expected in caplog.record_tuples, "a database failure was not a warning"
