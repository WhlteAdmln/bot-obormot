# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Plain text of Telegram rich messages for the LLM."""

from __future__ import annotations

import textwrap
from functools import singledispatch
from typing import TYPE_CHECKING

from aiogram.types import (
    RichBlockAnimation,
    RichBlockAudio,
    RichBlockBlockQuotation,
    RichBlockCollage,
    RichBlockDetails,
    RichBlockDocument,
    RichBlockExpandableBlockQuotation,
    RichBlockList,
    RichBlockMap,
    RichBlockMathematicalExpression,
    RichBlockPhoto,
    RichBlockPreformatted,
    RichBlockPullQuotation,
    RichBlockSlideshow,
    RichBlockTable,
    RichBlockThinking,
    RichBlockVideo,
    RichBlockVoiceNote,
    RichTextButton,
    RichTextCustomEmoji,
    RichTextMathematicalExpression,
    RichTextUrl,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiogram.types import (
        RichBlockCaption,
        RichBlockListItem,
        RichBlockUnion,
        RichMessage,
        RichTextUnion,
    )


def hyperlink(text: str, url: str) -> str:
    """Write a link as its text followed by its address, once when they match."""
    return text if text == url else f"{text} ({url})"


@singledispatch
def _plain(value: object) -> str:
    """Return the words of a formatted span, or nothing for a span without them."""
    text = getattr(value, "text", None)
    return "" if text is None else _plain(text)


@_plain.register(str)
def _string(value: str) -> str:
    """Return plain text as it is."""
    return value


@_plain.register(list)
def _spans(value: list[RichTextUnion]) -> str:
    """Join the words of consecutive spans."""
    return "".join(_plain(item) for item in value)


@_plain.register(RichTextUrl)
def _url(value: RichTextUrl) -> str:
    """Write a link with its address."""
    return hyperlink(_plain(value.text), value.url)


@_plain.register(RichTextCustomEmoji)
def _emoji(value: RichTextCustomEmoji) -> str:
    """Write a custom emoji as the ordinary emoji that stands for it."""
    return value.alternative_text


@_plain.register(RichTextMathematicalExpression)
def _formula(value: RichTextMathematicalExpression) -> str:
    """Write an inline formula as its expression."""
    return value.expression


@_plain.register(RichTextButton)
def _button(value: RichTextButton) -> str:
    """Write an inline button as its label."""
    return _plain(value.button.text)


def _joined(parts: Iterable[str], separator: str = "\n\n") -> str:
    """Join the parts that have text."""
    return separator.join(part for part in parts if part)


def _credit(credit: RichTextUnion | None) -> str:
    """Sign a quotation or a caption with its author, or nothing without one."""
    author = _plain(credit)
    return f"— {author}" if author else ""


def _caption(caption: RichBlockCaption | None) -> str:
    """Return the text and the credit of a media caption."""
    return (
        ""
        if caption is None
        else _joined([_plain(caption.text), _credit(caption.credit)], " ")
    )


def _quote(text: str, credit: RichTextUnion | None) -> str:
    """Mark every line of a quotation and sign it with its credit."""
    return textwrap.indent(_joined([text, _credit(credit)], "\n"), "> ", lambda _: True)


def _blocks(blocks: Iterable[RichBlockUnion], separator: str = "\n\n") -> str:
    """Join the text of consecutive blocks."""
    return _joined((_block(block) for block in blocks), separator)


def _mark(item: RichBlockListItem) -> str:
    """Return the label of a list item with its checkbox, if it has one."""
    if not item.has_checkbox:
        return item.label
    box = "x" if item.is_checked else " "
    return f"{item.label} [{box}]"


def _item(item: RichBlockListItem) -> str:
    """Write a list item after its label, indenting its further lines under it."""
    mark = _mark(item)
    pad = " " * (len(mark) + 1)
    body = textwrap.indent(_blocks(item.blocks, "\n"), pad)
    return f"{mark} {body.removeprefix(pad)}"


@singledispatch
def _block(block: object) -> str:
    """Return the words of a text block, or nothing for a block without them."""
    return _plain(getattr(block, "text", ""))


@_block.register(RichBlockThinking)
def _thinking(_block: RichBlockThinking) -> str:
    """Leave out the reasoning of another model, as the history leaves out its own."""
    return ""


@_block.register(RichBlockPreformatted)
def _code(block: RichBlockPreformatted) -> str:
    """Fence a code block with its language."""
    return f"```{block.language or ''}\n{_plain(block.text)}\n```"


@_block.register(RichBlockMathematicalExpression)
def _expression(block: RichBlockMathematicalExpression) -> str:
    """Write a formula block as its expression."""
    return block.expression


@_block.register(RichBlockList)
def _list(block: RichBlockList) -> str:
    """Write each list item on its own line."""
    return "\n".join(_item(item) for item in block.items)


@_block.register(RichBlockTable)
def _table(block: RichBlockTable) -> str:
    """Write the caption, then each row with its cells apart."""
    rows = "\n".join(
        " | ".join(_plain(cell.text) for cell in row) for row in block.cells
    )
    return _joined([_plain(block.caption), rows])


@_block.register(RichBlockBlockQuotation)
@_block.register(RichBlockExpandableBlockQuotation)
def _quotation(
    block: RichBlockBlockQuotation | RichBlockExpandableBlockQuotation,
) -> str:
    """Quote the blocks of a quotation."""
    return _quote(_blocks(block.blocks), block.credit)


@_block.register(RichBlockPullQuotation)
def _pull_quotation(block: RichBlockPullQuotation) -> str:
    """Quote the text of a pull quotation."""
    return _quote(_plain(block.text), block.credit)


@_block.register(RichBlockDetails)
def _details(block: RichBlockDetails) -> str:
    """Write the summary before the hidden blocks."""
    return _joined([_plain(block.summary), _blocks(block.blocks)])


@_block.register(RichBlockCollage)
@_block.register(RichBlockSlideshow)
def _gallery(block: RichBlockCollage | RichBlockSlideshow) -> str:
    """Write the captions of a gallery's items, then its own caption."""
    return _joined([_blocks(block.blocks), _caption(block.caption)])


@_block.register(RichBlockAnimation)
@_block.register(RichBlockAudio)
@_block.register(RichBlockDocument)
@_block.register(RichBlockMap)
@_block.register(RichBlockPhoto)
@_block.register(RichBlockVideo)
@_block.register(RichBlockVoiceNote)
def _media(
    block: RichBlockAnimation
    | RichBlockAudio
    | RichBlockDocument
    | RichBlockMap
    | RichBlockPhoto
    | RichBlockVideo
    | RichBlockVoiceNote,
) -> str:
    """Write a media block as its caption, since the LLM gets no file of it."""
    return _caption(block.caption)


def rich_message_text(message: RichMessage) -> str:
    """Return the text a reader sees in a rich message, without its formatting."""
    return _blocks(message.blocks)
