# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for running blocking work in a thread to its end."""

import asyncio
import threading

import pytest

from bot_obormot.common.threads import run_to_end


def _raise_value_error(text: str) -> int:
    raise ValueError(text)


async def _cancel_while_running() -> "tuple[asyncio.Task[None], bool]":
    """Cancel a caller while its thread runs, then let the thread end."""
    started = threading.Event()
    release = threading.Event()

    def blocked() -> None:
        started.set()
        release.wait(timeout=5)

    task = asyncio.create_task(run_to_end(blocked))
    await asyncio.to_thread(started.wait, 5)
    task.cancel()
    await asyncio.wait({task}, timeout=0.05)
    ended_early = task.done()
    release.set()
    await asyncio.wait_for(asyncio.wait([task]), 5)
    return task, ended_early


@pytest.mark.asyncio
async def test_run_to_end_returns_the_result_of_the_function() -> None:
    result = await run_to_end(divmod, 47, 6)
    expected = (7, 5)
    assert result == expected, "the result of the thread was not returned"


@pytest.mark.asyncio
async def test_run_to_end_raises_the_error_of_the_function() -> None:
    with pytest.raises(ValueError, match="truncated payload") as caught:
        await run_to_end(_raise_value_error, "truncated payload")
    expected = "truncated payload"
    assert str(caught.value) == expected, "the error of the thread was not raised"


@pytest.mark.asyncio
async def test_run_to_end_keeps_a_cancelled_caller_until_the_thread_ends() -> None:
    _, ended_early = await _cancel_while_running()
    assert ended_early is False, "a cancelled caller did not wait for its thread"


@pytest.mark.asyncio
async def test_run_to_end_propagates_the_cancellation_after_the_thread_ends() -> None:
    task, _ = await _cancel_while_running()
    cancelled = task.cancelled()
    assert cancelled is True, "the cancellation of the caller was swallowed"
