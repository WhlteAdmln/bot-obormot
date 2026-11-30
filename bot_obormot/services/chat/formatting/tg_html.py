# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Validation and sanitizing of the Telegram HTML subset."""

import html
import re
from collections.abc import Callable, Iterator

from bot_obormot.services.chat.formatting.links import is_safe_url

_NUMERIC_ENTITY_MARKER = "#"
_SPOILER_CLASS = "tg-spoiler"

# Tags supported by Telegram ``parse_mode=HTML``.
SUPPORTED_TAGS: tuple[str, ...] = (
    _SPOILER_CLASS,
    "tg-emoji",
    "blockquote",
    "strong",
    "strike",
    "span",
    "pre",
    "code",
    "ins",
    "del",
    "em",
    "a",
    "b",
    "i",
    "u",
    "s",
)

TAG_PATTERN = re.compile(
    r"<(/?)(" + "|".join(SUPPORTED_TAGS) + r")(\s[^<>]*)?>",
    re.IGNORECASE,
)
_ATTRIBUTE_NAME = re.compile(r"[a-zA-Z][a-zA-Z0-9-]*")
_ATTRIBUTE_VALUE = re.compile(r"\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'>]+))")
_ENTITY = re.compile(r"&(?:#\d+|#[xX][0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);", re.ASCII)
_TELEGRAM_NAMED_ENTITIES = frozenset({"&lt;", "&gt;", "&amp;", "&quot;"})
_LANGUAGE_CLASS = re.compile(r"^language-[A-Za-z0-9_+#.-]+$")
_DIGITS = re.compile(r"^\d+$", re.ASCII)
_PREFORMATTED = re.compile(
    r"<(pre|code)\b[^<>]*>.*?</\1\s*>",
    re.DOTALL | re.IGNORECASE,
)
_BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)
_PRE = "pre"
_CODE = "code"
_CODE_TAGS = frozenset({_PRE, _CODE})


def mask_preformatted(text: str) -> str:
    """Replace the content of ``<pre>``/``<code>`` with empty tags."""
    return _PREFORMATTED.sub(lambda m: f"<{m.group(1)}></{m.group(1)}>", text)


def is_balanced(text: str) -> bool:
    """Return True when every supported tag is properly opened and closed."""
    stack: list[str] = []

    for match in TAG_PATTERN.finditer(text):
        name = match.group(2).lower()

        if not match.group(1):
            stack.append(name)
        elif stack and stack[-1] == name:
            stack.pop()
        else:
            return False

    return not stack


def has_supported_tags(text: str) -> bool:
    """Return True when the text contains at least one supported tag."""
    return TAG_PATTERN.search(text) is not None


def _escape_text(text: str) -> str:
    """Escape text so that Telegram reads it literally."""
    result: list[str] = []
    position = 0

    for match in _ENTITY.finditer(text):
        result.append(_escape_plain(text[position : match.start()]))
        token = match.group(0)

        if token in _TELEGRAM_NAMED_ENTITIES or token[1] == _NUMERIC_ENTITY_MARKER:
            result.append(token)
        else:
            decoded = html.unescape(token)
            result.append(
                _escape_plain(decoded) if decoded != token else _escape_plain(token)
            )

        position = match.end()

    result.append(_escape_plain(text[position:]))
    return "".join(result)


def _escape_plain(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _attributes(text: str) -> Iterator[tuple[str, re.Match[str] | None]]:
    """Yield every attribute name with the match of its value, if it has one."""
    position = 0

    while (name := _ATTRIBUTE_NAME.search(text, position)) is not None:
        value = _ATTRIBUTE_VALUE.match(text, name.end())
        position = name.end() if value is None else value.end()
        yield name.group(), value


def _attribute_value(text: str, name: str) -> str | None:
    for attribute, value in _attributes(text):
        if attribute.lower() != name:
            continue

        if value is None:
            return ""

        return html.unescape(
            next(group for group in value.groups() if group is not None)
        )

    return None


def _has_attribute(text: str, name: str) -> bool:
    return any(attribute.lower() == name for attribute, _ in _attributes(text))


def _quote_value(value: str) -> str:
    return _escape_text(value).replace('"', "&quot;")


def _anchor(raw_attributes: str) -> str | None:
    href = _attribute_value(raw_attributes, "href")

    if href is None or not is_safe_url(href.strip()):
        return None

    return f'<a href="{_quote_value(href.strip())}">'


def _span(raw_attributes: str) -> str | None:
    css = _attribute_value(raw_attributes, "class")
    return '<span class="tg-spoiler">' if css == _SPOILER_CLASS else None


def _emoji(raw_attributes: str) -> str | None:
    emoji_id = _attribute_value(raw_attributes, "emoji-id")

    if emoji_id is None or not _DIGITS.match(emoji_id):
        return None

    return f'<tg-emoji emoji-id="{emoji_id}">'


def _code(raw_attributes: str) -> str | None:
    css = _attribute_value(raw_attributes, "class")

    if css is not None and _LANGUAGE_CLASS.match(css):
        return f'<code class="{css}">'

    return "<code>"


def _blockquote(raw_attributes: str) -> str | None:
    if _has_attribute(raw_attributes, "expandable"):
        return "<blockquote expandable>"

    return "<blockquote>"


_OPENERS: dict[str, Callable[[str], str | None]] = {
    "a": _anchor,
    "span": _span,
    "tg-emoji": _emoji,
    "code": _code,
    "blockquote": _blockquote,
}


def _is_literal(stack: list[tuple[str, bool]], name: str) -> bool:
    """Return True when an opening tag lies inside code and must be shown as text.

    Telegram allows no entities inside ``<pre>`` and ``<code>`` except a
    ``<code>`` directly inside ``<pre>`` that names the language.
    """
    if not stack:
        return False

    parent, kept = stack[-1]

    if not kept or parent not in _CODE_TAGS:
        return False

    return not (parent == _PRE and name == _CODE)


def _close_tag(stack: list[tuple[str, bool]], name: str, raw_tag: str) -> str:
    """Return the closing tag for the innermost open tag, or the escaped text."""
    if not stack or stack[-1][0] != name:
        return _escape_text(raw_tag)

    _, kept = stack.pop()
    return f"</{name}>" if kept else ""


def _open_tag(name: str, raw_attributes: str) -> str | None:
    """Return a clean opening tag or None when the tag must be dropped."""
    opener = _OPENERS.get(name)
    return f"<{name}>" if opener is None else opener(raw_attributes)


def sanitize_html(text: str) -> str:
    """Return Telegram-safe HTML.

    Supported tags are kept with whitelisted attributes, ``<br>`` becomes a
    newline, everything else is escaped and shown as text. Tags inside
    ``<pre>`` and ``<code>`` are shown as text as well.
    """
    text = _BREAK.sub("\n", text)
    result: list[str] = []
    stack: list[tuple[str, bool]] = []
    position = 0

    for match in TAG_PATTERN.finditer(text):
        result.append(_escape_text(text[position : match.start()]))
        position = match.end()
        name = match.group(2).lower()

        if match.group(1):
            result.append(_close_tag(stack, name, match.group(0)))
            continue

        if _is_literal(stack, name):
            result.append(_escape_text(match.group(0)))
            continue

        opening = _open_tag(name, match.group(3) or "")
        stack.append((name, opening is not None))
        if opening is not None:
            result.append(opening)

    result.append(_escape_text(text[position:]))

    # Close tags that were left open so Telegram never rejects the message.
    result.extend(f"</{name}>" for name, kept in reversed(stack) if kept)
    return "".join(result)


__all__ = [
    "SUPPORTED_TAGS",
    "TAG_PATTERN",
    "has_supported_tags",
    "is_balanced",
    "mask_preformatted",
    "sanitize_html",
]
