# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for tracking the tasks of running Telegram updates."""

import asyncio

import pytest
from aiogram.types import TelegramObject, Update

from bot_obormot.middlewares.aliases import MiddlewareData
from bot_obormot.middlewares.update_tasks import UpdateTaskMiddleware
from tests.support.middleware_handler import RecordingHandler


@pytest.mark.asyncio
async def test_returns_the_handler_result() -> None:
    result = await UpdateTaskMiddleware(3.0)(
        RecordingHandler("ответ готов"), Update(update_id=17), {}
    )
    expected = "ответ готов"
    assert result == expected, "the handler result was lost"


@pytest.mark.asyncio
async def test_lets_a_handler_finish_within_the_timeout() -> None:
    middleware = UpdateTaskMiddleware(5.0)
    finished: list[str] = []

    async def handler(_event: TelegramObject, _data: MiddlewareData) -> None:
        await asyncio.sleep(0.01)
        finished.append("streamed to the end")

    task = asyncio.create_task(middleware(handler, Update(update_id=31), {}))
    await asyncio.sleep(0)
    await middleware.drain()
    await asyncio.gather(task, return_exceptions=True)
    expected = ["streamed to the end"]
    assert finished == expected, "a handler was not allowed to finish on drain"


@pytest.mark.asyncio
async def test_cancels_a_handler_that_outlives_the_timeout() -> None:
    middleware = UpdateTaskMiddleware(0.01)

    async def handler(_event: TelegramObject, _data: MiddlewareData) -> None:
        await asyncio.Future()

    task = asyncio.create_task(middleware(handler, Update(update_id=404), {}))
    await asyncio.sleep(0)
    await middleware.drain()
    assert task.cancelled(), "a handler past the timeout was not cancelled"


@pytest.mark.asyncio
async def test_handles_an_update_outside_a_task() -> None:
    loop = asyncio.get_running_loop()
    outcome: asyncio.Future[object] = loop.create_future()

    def step() -> None:
        coroutine = UpdateTaskMiddleware(1.5)(
            RecordingHandler("без задачи"), Update(update_id=9), {}
        )
        try:
            coroutine.send(None)
        except StopIteration as stop:
            outcome.set_result(stop.value)

    loop.call_soon(step)
    result = await outcome
    expected = "без задачи"
    assert result == expected, "an update outside a task was not handled"
