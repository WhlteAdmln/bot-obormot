# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the application lifecycle."""

import asyncio

import pytest
from aiogram.types import TelegramObject

from bot_obormot.app import lifecycle
from bot_obormot.middlewares.aliases import MiddlewareData
from tests.support.lifecycle import LifecycleHarness


@pytest.fixture(name="harness")
def fixture_harness(monkeypatch: pytest.MonkeyPatch) -> LifecycleHarness:
    """Replace the lifecycle resources and the image cleanup with recording fakes."""
    result = LifecycleHarness()

    async def idle_cleanup(_database: object) -> None:
        await asyncio.Future()

    monkeypatch.setattr(lifecycle, "periodic_image_cleanup", idle_cleanup)
    return result


def test_finishes_running_handlers_before_closing_resources(
    harness: LifecycleHarness,
) -> None:
    async def streaming_handler(_event: TelegramObject, _data: MiddlewareData) -> None:
        for _ in range(3):
            await asyncio.sleep(0)
        harness.calls.append("handler.finished")

    harness.dispatcher.handlers.append(streaming_handler)
    asyncio.run(
        lifecycle.run_application(
            bot=harness.bot,
            dispatcher=harness.dispatcher,
            llm_client=harness.llm,
            database=harness.database,
        )
    )
    expected = ["handler.finished", "database.close", "llm.close", "telegram.close"]
    assert harness.calls[-4:] == expected, "resources closed under a running handler"
