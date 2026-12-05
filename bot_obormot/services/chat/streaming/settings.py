# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Configuration for displaying streaming responses in Telegram."""

from bot_obormot.services.chat.formatting.text_splitter import MAX_MESSAGE_LENGTH

STREAM_UPDATE_INTERVAL = 0.8
DRAFT_KEEPALIVE_INTERVAL = 20.0

__all__ = [
    "DRAFT_KEEPALIVE_INTERVAL",
    "MAX_MESSAGE_LENGTH",
    "STREAM_UPDATE_INTERVAL",
]
