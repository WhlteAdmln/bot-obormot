# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the runtime of the chat handler."""

import pytest

from bot_obormot.errors import MediaError
from bot_obormot.handlers.chat.handler import ChatRuntime
from bot_obormot.services.chat.aggregation import MessageAggregator
from bot_obormot.services.chat.aggregation.media_group import MediaGroupCollector
from bot_obormot.services.chat.locks import UserLocks
from bot_obormot.services.media import MediaSlots
from bot_obormot.services.telegram.limit import FileLimit
from tests.support.settings import make_settings
from tests.support.telegram_downloads import FakeDownloadBot, make_message


def _runtime(limit: FileLimit) -> ChatRuntime:
    return ChatRuntime(
        message_aggregator=MessageAggregator(),
        media_groups=MediaGroupCollector(),
        user_locks=UserLocks(),
        limit=limit,
        media_slots=MediaSlots(),
        settings=make_settings(),
    )


@pytest.mark.asyncio
async def test_downloader_refuses_a_file_over_the_runtime_limit() -> None:
    downloader = _runtime(FileLimit(7)).downloader
    message = make_message(FakeDownloadBot(file_size=7 * 1024 * 1024 + 3))
    expected = "Файл слишком большой (максимум 7 МБ)."
    with pytest.raises(MediaError) as error:
        await downloader(message, "over-the-limit")
    assert str(error.value) == expected, "the downloader ignored the runtime limit"


def test_keeps_one_downloader_for_its_bot() -> None:
    runtime = _runtime(FileLimit(12))
    first = runtime.downloader
    assert runtime.downloader is first, "the runtime made a new downloader"
