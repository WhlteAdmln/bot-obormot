# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Run blocking work in a worker thread that a cancellation cannot abandon."""

import asyncio
from collections.abc import Callable
from typing import TypeVar

_T = TypeVar("_T")


async def run_to_end(func: Callable[..., _T], *args: object) -> _T:
    """Run ``func`` in a thread and wait for the thread to end even when cancelled.

    A thread cannot be cancelled, so a cancelled caller waits until the thread has
    finished and then raises the cancellation, or the error of the thread if it
    failed; the cleanup of the caller therefore never runs while the work it
    started still goes on.
    """
    task = asyncio.create_task(asyncio.to_thread(func, *args))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await task
        raise
