# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the middleware that records the arrival order of messages."""

import asyncio
from types import SimpleNamespace

import pytest

from bot_obormot.middlewares.arrival_order import ArrivalOrderMiddleware
from bot_obormot.services.arrival import ArrivalOrder, ArrivalTurn
from tests.support.middleware_handler import RecordingHandler


@pytest.mark.asyncio
async def test_passes_the_turn_of_the_message_to_the_handler() -> None:
    handler = RecordingHandler()
    data: dict[str, object] = {"event_from_user": SimpleNamespace(id=5150)}
    await ArrivalOrderMiddleware(ArrivalOrder(5.0))(handler, "привет", data)
    turn = handler.data[0].get("arrival")
    assert isinstance(turn, ArrivalTurn), "the handler got no arrival turn"


@pytest.mark.asyncio
async def test_releases_the_turn_once_the_message_is_handled() -> None:
    order = ArrivalOrder(5.0)
    data: dict[str, object] = {"event_from_user": SimpleNamespace(id=812)}
    await ArrivalOrderMiddleware(order)(RecordingHandler(), "сообщение", data)
    later = asyncio.create_task(order.enter(812).wait())
    done, _ = await asyncio.wait({later}, timeout=1)
    assert later in done, "the handled message kept its turn"


@pytest.mark.asyncio
async def test_releases_the_turn_when_the_handler_fails() -> None:
    order = ArrivalOrder(5.0)
    handler = RecordingHandler(error=RuntimeError("сбой обработчика"))
    data: dict[str, object] = {"event_from_user": SimpleNamespace(id=4096)}
    middleware = ArrivalOrderMiddleware(order)
    with pytest.raises(RuntimeError):
        await middleware(handler, "текст", data)
    later = asyncio.create_task(order.enter(4096).wait())
    done, _ = await asyncio.wait({later}, timeout=1)
    assert later in done, "the failed message kept its turn"


@pytest.mark.asyncio
async def test_passes_an_event_without_a_sender_on_without_a_turn() -> None:
    handler = RecordingHandler()
    data: dict[str, object] = {"event_chat": SimpleNamespace(id=-100)}
    key = "arrival"
    await ArrivalOrderMiddleware(ArrivalOrder(5.0))(handler, "канал", data)
    assert key not in handler.data[0], "an event without a sender got a turn"
