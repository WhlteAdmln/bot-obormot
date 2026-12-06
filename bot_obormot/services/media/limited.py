# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Run blocking media work in a worker thread under a concurrency limit."""

import asyncio
from collections.abc import Callable
from typing import TypeVar

from bot_obormot.common.threads import run_to_end

_T = TypeVar("_T")


async def run_limited(
    semaphore: asyncio.Semaphore,
    func: Callable[..., _T],
    *args: object,
) -> _T:
    """Run ``func`` in a thread while holding one slot of ``semaphore``.

    A cancelled caller keeps the slot until the thread has finished; the semaphore
    therefore never under-counts running work.
    """
    async with semaphore:
        return await run_to_end(func, *args)
