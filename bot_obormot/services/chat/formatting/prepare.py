# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Prepare an LLM answer for delivery as Telegram rich messages."""

from dataclasses import dataclass

from bot_obormot.services.chat.formatting.blocks import count_blocks
from bot_obormot.services.chat.formatting.neutralizer import neutralize
from bot_obormot.services.chat.formatting.rich_splitter import split_rich_message

MAX_RICH_MESSAGE_LENGTH = 32768
MAX_RICH_MESSAGE_BLOCKS = 500


@dataclass(frozen=True, slots=True)
class RichPart:
    """One rich message: its neutralized Markdown and the original text."""

    markdown: str
    text: str


def _fits(part: str) -> bool:
    """Return whether the neutralized *part* stays within the rich message limits."""
    markdown = neutralize(part)
    return (
        len(markdown) <= MAX_RICH_MESSAGE_LENGTH
        and count_blocks(markdown) <= MAX_RICH_MESSAGE_BLOCKS
    )


def prepare_response(text: str) -> list[RichPart]:
    """Split an answer into rich messages within the Telegram limits.

    ``text`` keeps the original part of the answer for the plain-text fallback.
    """
    return [
        RichPart(markdown=neutralize(part), text=part)
        for part in split_rich_message(text, _fits)
    ]


__all__ = [
    "MAX_RICH_MESSAGE_BLOCKS",
    "MAX_RICH_MESSAGE_LENGTH",
    "RichPart",
    "prepare_response",
]
