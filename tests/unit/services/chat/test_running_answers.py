# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the stop buttons of the running answers."""

import asyncio

import pytest

from bot_obormot.services.chat.stopping import GenerationStop, RunningAnswers


async def _stopped(stop: GenerationStop) -> bool:
    async with stop.guard():
        await asyncio.sleep(0)
    return stop.stopped


@pytest.mark.asyncio
async def test_stops_the_answer_of_the_stopped_draft() -> None:
    answers = RunningAnswers()
    with answers.running(5021, 77) as stop:
        answers.stop(5021, 77)
        actual = await _stopped(stop)
    expected = True
    assert actual is expected, "the answer of the stopped draft kept running"


@pytest.mark.asyncio
async def test_ignores_a_draft_of_another_chat() -> None:
    answers = RunningAnswers()
    with answers.running(6130, 412) as stop:
        answers.stop(6131, 412)
        actual = await _stopped(stop)
    expected = False
    assert actual is expected, "a stop in another chat ended the answer"


@pytest.mark.asyncio
async def test_ignores_another_draft_of_the_chat() -> None:
    answers = RunningAnswers()
    with answers.running(7342, 95) as stop:
        answers.stop(7342, 96)
        actual = await _stopped(stop)
    expected = False
    assert actual is expected, "a stop of another draft ended the answer"


@pytest.mark.asyncio
async def test_forgets_a_finished_answer() -> None:
    answers = RunningAnswers()
    with answers.running(8453, 3) as stop:
        pass
    answers.stop(8453, 3)
    actual = await _stopped(stop)
    expected = False
    assert actual is expected, "a stop reached an answer that had finished"
