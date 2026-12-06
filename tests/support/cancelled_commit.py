# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Cancel a database write while it waits for its commit."""

import asyncio
from collections.abc import Coroutine
from typing import Any

import aiosqlite
import pytest


async def cancel_during_commit(
    connection: aiosqlite.Connection,
    monkeypatch: pytest.MonkeyPatch,
    write: Coroutine[Any, Any, None],
) -> "asyncio.Task[None]":
    """Run the write until its commit hangs, cancel it and return the ended task."""
    started = asyncio.Event()

    async def hang_commit() -> None:
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(connection, "commit", hang_commit)
    task = asyncio.create_task(write)
    await asyncio.wait_for(started.wait(), 1)
    task.cancel()
    await asyncio.wait_for(asyncio.wait([task]), 1)
    return task
