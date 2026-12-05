# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for streaming settings."""

from bot_obormot.services.chat.streaming.settings import (
    DRAFT_KEEPALIVE_INTERVAL,
    MAX_MESSAGE_LENGTH,
    STREAM_UPDATE_INTERVAL,
)


def test_renews_the_draft_before_it_expires() -> None:
    draft_lifetime = 30
    assert draft_lifetime > DRAFT_KEEPALIVE_INTERVAL, (
        "the draft expires before it is renewed"
    )


def test_keeps_the_stream_update_interval() -> None:
    expected_stream_update_interval = 0.8
    assert expected_stream_update_interval == STREAM_UPDATE_INTERVAL, (
        "the stream update interval changed"
    )


def test_keeps_the_max_message_length() -> None:
    expected_max_message_length = 3900
    assert expected_max_message_length == MAX_MESSAGE_LENGTH, (
        "the max message length changed"
    )
