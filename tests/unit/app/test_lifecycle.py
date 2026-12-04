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

    async def fake_periodic_cleanup(database: object) -> None:
        own_database = database is result.database
        result.calls.append("cleanup.start" if own_database else "cleanup.foreign")
        try:
            await asyncio.Future()
        finally:
            result.calls.append("cleanup.stop")

    monkeypatch.setattr(
        lifecycle,
        "periodic_image_cleanup",
        fake_periodic_cleanup,
    )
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
    expected = [
        "handler.finished",
        "cleanup.stop",
        "database.close",
        "llm.close",
        "telegram.close",
    ]
    assert harness.calls[-5:] == expected, "resources closed under a running handler"


def test_lifecycle_preserves_startup_polling_and_shutdown_order(
    harness: LifecycleHarness,
) -> None:
    expected_calls = [
        "database.connect",
        "llm.start",
        "polling",
        "cleanup.start",
        "cleanup.stop",
        "database.close",
        "llm.close",
        "telegram.close",
    ]

    asyncio.run(
        lifecycle.run_application(
            harness.bot,
            harness.dispatcher,
            harness.llm,
            harness.database,
        )
    )

    assert harness.calls == expected_calls, "lifecycle steps ran in another order"


def test_lifecycle_closes_database_and_resources_when_llm_startup_fails(
    harness: LifecycleHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_calls = [
        "database.connect",
        "llm.start",
        "database.close",
        "llm.close",
        "telegram.close",
    ]

    async def fail_start() -> None:
        harness.calls.append("llm.start")
        msg = "LLM startup failed"
        raise RuntimeError(msg)

    monkeypatch.setattr(harness.llm, "start", fail_start)

    with pytest.raises(RuntimeError, match="LLM startup failed"):
        asyncio.run(
            lifecycle.run_application(
                harness.bot,
                harness.dispatcher,
                harness.llm,
                harness.database,
            )
        )

    assert harness.calls == expected_calls, "resources were not closed after failure"


def test_lifecycle_closes_remaining_resources_when_database_startup_fails(
    harness: LifecycleHarness,
) -> None:
    expected_calls = ["database.connect", "llm.close", "telegram.close"]
    harness.database.fail_on_enter = True

    with pytest.raises(RuntimeError, match="application database unavailable"):
        asyncio.run(
            lifecycle.run_application(
                harness.bot,
                harness.dispatcher,
                harness.llm,
                harness.database,
            )
        )

    assert harness.calls == expected_calls, "remaining resources were not closed"


def test_lifecycle_continues_closing_after_one_cleanup_error(
    harness: LifecycleHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_tail = ["llm.close", "telegram.close"]

    async def fail_llm_close() -> None:
        harness.calls.append("llm.close")
        msg = "LLM close failed"
        raise RuntimeError(msg)

    monkeypatch.setattr(harness.llm, "close", fail_llm_close)

    asyncio.run(
        lifecycle.run_application(
            harness.bot,
            harness.dispatcher,
            harness.llm,
            harness.database,
        )
    )

    assert harness.calls[-2:] == expected_tail, "closing stopped after an error"


def _cancel_running_application(
    harness: LifecycleHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> asyncio.Event:
    """Cancel the application while a request is running; return its cancel flag."""
    request_started = asyncio.Event()
    request_cancelled = asyncio.Event()

    async def blocked_polling(_bot: object, **_kwargs: object) -> None:
        harness.calls.append("polling")
        await asyncio.sleep(0)
        request_started.set()
        try:
            await asyncio.Future()
        finally:
            harness.calls.append("request.cancelled")
            request_cancelled.set()

    monkeypatch.setattr(harness.dispatcher, "start_polling", blocked_polling)

    async def cancel_application() -> None:
        application_task = asyncio.create_task(
            lifecycle.run_application(
                harness.bot,
                harness.dispatcher,
                harness.llm,
                harness.database,
            )
        )
        await request_started.wait()
        application_task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await application_task

    asyncio.run(cancel_application())
    return request_cancelled


def test_lifecycle_cancels_running_request_on_shutdown(
    harness: LifecycleHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request_cancelled = _cancel_running_application(harness, monkeypatch)
    assert request_cancelled.is_set(), "the running request was not cancelled"


def test_lifecycle_stops_background_task_and_closes_resources_on_shutdown(
    harness: LifecycleHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_calls = [
        "database.connect",
        "llm.start",
        "polling",
        "cleanup.start",
        "request.cancelled",
        "cleanup.stop",
        "database.close",
        "llm.close",
        "telegram.close",
    ]
    _cancel_running_application(harness, monkeypatch)
    assert harness.calls == expected_calls, "shutdown steps ran in another order"
