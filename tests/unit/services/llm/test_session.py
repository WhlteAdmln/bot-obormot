# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the LLM client's HTTP session."""

from dataclasses import replace

import pytest

from bot_obormot.services.llm import LLMClient
from bot_obormot.services.llm.session import get_session
from bot_obormot.settings import Settings


@pytest.mark.asyncio
async def test_waits_for_the_connection_at_most_the_request_timeout() -> None:
    timeout = 41
    client = LLMClient(replace(Settings(), LLM_TIMEOUT=timeout))
    async with await get_session(client) as session:
        connect = session.timeout.connect
    assert connect == timeout, "the connection wait is not limited by LLM_TIMEOUT"


@pytest.mark.asyncio
async def test_waits_between_streamed_chunks_at_most_the_request_timeout() -> None:
    timeout = 23
    client = LLMClient(replace(Settings(), LLM_TIMEOUT=timeout))
    async with await get_session(client) as session:
        read = session.timeout.sock_read
    assert read == timeout, "the wait between chunks is not limited by LLM_TIMEOUT"


@pytest.mark.asyncio
async def test_sets_no_limit_on_the_whole_generation() -> None:
    client = LLMClient(replace(Settings(), LLM_TIMEOUT=13))
    async with await get_session(client) as session:
        total = session.timeout.total
    assert total is None, "LLM_TIMEOUT still cuts off a generation that streams"
