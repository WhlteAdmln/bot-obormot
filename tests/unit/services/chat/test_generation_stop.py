# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the stop button of one answer."""

import asyncio

import pytest

from bot_obormot.services.chat.stopping import GenerationStop


async def _wait_forever(stop: GenerationStop, started: asyncio.Event) -> None:
    async with stop.guard():
        started.set()
        await asyncio.Future()


async def _raise_in_guard(stop: GenerationStop, reason: str) -> None:
    async with stop.guard():
        raise TimeoutError(reason)


async def _pressed_while_running(presses: int) -> GenerationStop:
    stop = GenerationStop()
    started = asyncio.Event()
    task = asyncio.create_task(_wait_forever(stop, started))
    await asyncio.wait_for(started.wait(), timeout=1)
    for _ in range(presses):
        stop.press()
    await asyncio.wait_for(task, timeout=1)
    return stop


@pytest.mark.asyncio
async def test_marks_the_answer_stopped_after_a_press_in_the_guard() -> None:
    stop = await _pressed_while_running(1)
    expected = True
    assert stop.stopped is expected, "a press did not stop the guarded body"


@pytest.mark.asyncio
async def test_accepts_a_second_press_in_the_guard() -> None:
    stop = await _pressed_while_running(2)
    expected = True
    assert stop.stopped is expected, "a second press broke the stop"


@pytest.mark.asyncio
async def test_ends_the_guarded_body_at_once_after_an_early_press() -> None:
    stop = GenerationStop()
    stop.press()
    await asyncio.wait_for(_wait_forever(stop, asyncio.Event()), timeout=1)
    expected = True
    assert stop.stopped is expected, "an early press did not stop the body"


@pytest.mark.asyncio
async def test_leaves_the_answer_unstopped_after_a_late_press() -> None:
    stop = GenerationStop()
    async with stop.guard():
        await asyncio.sleep(0)
    stop.press()
    expected = False
    assert stop.stopped is expected, "a press after the guard stopped the answer"


@pytest.mark.asyncio
async def test_leaves_the_answer_unstopped_without_a_press() -> None:
    stop = GenerationStop()
    async with stop.guard():
        await asyncio.sleep(0)
    expected = False
    assert stop.stopped is expected, "an answer without a press is stopped"


@pytest.mark.asyncio
async def test_reraises_a_timeout_of_the_guarded_body() -> None:
    stop = GenerationStop()
    reason = "сервер молчит 31 секунду"
    with pytest.raises(TimeoutError) as excinfo:
        await _raise_in_guard(stop, reason)
    assert str(excinfo.value) == reason, "the timeout of the body was swallowed"


@pytest.mark.asyncio
async def test_propagates_the_cancellation_of_its_task() -> None:
    started = asyncio.Event()
    task = asyncio.create_task(_wait_forever(GenerationStop(), started))
    await asyncio.wait_for(started.wait(), timeout=1)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    expected = True
    assert task.cancelled() is expected, "the guard swallowed a cancellation"
