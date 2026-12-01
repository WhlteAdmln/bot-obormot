# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Configuration for displaying streaming responses in Telegram."""

from bot_obormot.services.chat.formatting.text_splitter import MAX_MESSAGE_LENGTH

STREAM_TOKEN_THRESHOLD = 150
STREAM_UPDATE_INTERVAL = 0.8

__all__ = [
    "MAX_MESSAGE_LENGTH",
    "STREAM_TOKEN_THRESHOLD",
    "STREAM_UPDATE_INTERVAL",
]
