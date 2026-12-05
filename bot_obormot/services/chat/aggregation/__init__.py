# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Aggregate consecutive text messages and the messages of an album."""

from bot_obormot.services.chat.aggregation.aggregator import (
    AggregatedText,
    MessageAggregator,
)
from bot_obormot.services.chat.aggregation.config import (
    MEDIA_GROUP_WINDOW,
    MESSAGE_AGGREGATION_WINDOW,
    MESSAGE_LENGTH_THRESHOLD,
)
from bot_obormot.services.chat.aggregation.media_group import MediaGroupCollector

__all__ = [
    "MEDIA_GROUP_WINDOW",
    "MESSAGE_AGGREGATION_WINDOW",
    "MESSAGE_LENGTH_THRESHOLD",
    "AggregatedText",
    "MediaGroupCollector",
    "MessageAggregator",
]
