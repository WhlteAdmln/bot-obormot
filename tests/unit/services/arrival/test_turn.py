# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the turn of one message in the arrival order."""

import asyncio

import pytest

from bot_obormot.services.arrival import ArrivalTurn


@pytest.mark.asyncio
async def test_goes_ahead_once_the_timeout_expires() -> None:
    held = ArrivalTurn((), 5.0, lambda _turn: None)
    waiting = asyncio.create_task(ArrivalTurn((held,), 0.01, lambda _turn: None).wait())
    done, _ = await asyncio.wait({waiting}, timeout=2)
    assert waiting in done, "the turn kept waiting after its timeout"


@pytest.mark.asyncio
async def test_leaves_the_order_once_on_repeated_release() -> None:
    left: list[ArrivalTurn] = []
    turn = ArrivalTurn((), 3.5, left.append)
    turn.release()
    turn.release()
    assert left == [turn], "the turn did not leave the order exactly once"


@pytest.mark.asyncio
async def test_reports_the_release_to_its_waiters() -> None:
    turn = ArrivalTurn((), 2.5, lambda _turn: None)
    waiter = asyncio.create_task(turn.released())
    turn.release()
    done, _ = await asyncio.wait({waiter}, timeout=1)
    assert waiter in done, "a waiter missed the release"
