# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Neutralizing of untrusted Markdown before it becomes a rich message.

A rich message can show media, maps and buttons and link to files; an answer
of the LLM may repeat a document or a web page, so it may only format text.
Every construct outside an allow list is turned into text with an HTML
entity: a ``<`` that starts a tag other than a formatting tag or a link with
another scheme, every ``![`` of a media block, and the ``[`` of a link that
is not an allowed URL. Code is left as it is, except an indented code block
and a fenced block without a closing fence, whose borders another Markdown
parser may see differently.
"""

import re
from dataclasses import dataclass

from markdown_it import MarkdownIt
from markdown_it.parser_inline import RuleFuncInlineType
from markdown_it.rules_inline import StateInline, backtick, link
from markdown_it.token import Token
from typing_extensions import override

from bot_obormot.services.chat.formatting.blocks import markdown_parser
from bot_obormot.services.chat.formatting.links import is_safe_url

_FORMATTING_TAGS = frozenset(
    {
        "a", "aside", "b", "blockquote", "br", "caption", "cite", "code", "del",
        "details", "em", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i",
        "ins", "li", "mark", "ol", "p", "pre", "s", "strike", "strong", "sub",
        "summary", "sup", "table", "td", "tg-emoji", "tg-math", "tg-math-block",
        "tg-reference", "tg-spoiler", "tg-time", "th", "tr", "u", "ul",
    }
)  # fmt: skip
_FILE_LINK = re.compile(r"tg://(?:photo|video|document|audio)\b", re.IGNORECASE)
_ANGLE = re.compile(r"(?<!\\)((?:\\\\)*)<(/?)([A-Za-z][A-Za-z0-9+.-]*)")
_MEDIA = re.compile(r"(?<!\\)((?:\\\\)*)!\[")
_HREF = re.compile(r"""\shref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]*))""", re.IGNORECASE)
_TAG_END = frozenset(" \t\n/>")
_CONTAINER = re.compile(r"^[ \t>]*")
_ENTITIES = {"<": "&lt;", "!": "&#33;", "[": "&#91;"}
_CODE = "code"
_LINK = "link"
_LINK_OPEN = "link_open"
_BRACKET = "["
_SCHEME_END = ":"
_FENCE = "fence"
_INLINE = "inline"
_HTML_BLOCK = "html_block"


@dataclass(frozen=True, slots=True)
class _Span:
    """A construct that the inline parser found, placed in its own source."""

    kind: str
    start: int
    end: int
    href: str | None


def _allowed_link(href: str | None) -> bool:
    """Return whether *href* may stay a link: an allowed scheme, not a file."""
    return href is not None and is_safe_url(href) and not _FILE_LINK.match(href)


def _record(
    kind: str, rule: RuleFuncInlineType, state: StateInline, *, silent: bool
) -> bool:
    """Run an inline *rule* and record where the construct it found starts and ends."""
    start, count = state.pos, len(state.tokens)
    matched = rule(state, silent)
    if matched and not silent:
        opening = next((t for t in state.tokens[count:] if t.type == _LINK_OPEN), None)
        href = opening.attrGet("href") if opening is not None else None
        spans = state.env.setdefault("spans", {}).setdefault(state.src, set())
        spans.add(_Span(kind, start, state.pos, None if href is None else str(href)))
    return matched


def _recorded(kind: str, rule: RuleFuncInlineType) -> RuleFuncInlineType:
    """Return an inline *rule* that records its constructs as *kind*."""
    return lambda state, silent: _record(kind, rule, state, silent=silent)


class _LinkParser(MarkdownIt):
    """A parser that keeps a link of any scheme, so that the scheme is checked."""

    @override
    def validateLink(self, url: str) -> bool:
        """Accept every link; the neutralizer checks its scheme afterwards."""
        del url
        return True


_PARSER = markdown_parser(_LinkParser)
_PARSER.inline.ruler.at("backticks", _recorded(_CODE, backtick))
_PARSER.inline.ruler.at("link", _recorded(_LINK, link))


class _Source:
    """The answer split into lines, with the places to keep and to escape."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.lines = text.split("\n")
        self.starts = [0]
        for line in self.lines[:-1]:
            self.starts.append(self.starts[-1] + len(line) + 1)
        self.code = bytearray(len(text) + 1)
        self.escapes: set[int] = set()
        self.cursors: dict[int, int] = {}

    def _range(self, token: Token) -> tuple[int, int]:
        first, last = token.map or (0, 0)
        end = self.starts[last] if last < len(self.lines) else len(self.text)
        return self.starts[first], end

    def keep(self, token: Token) -> None:
        """Leave the lines of a code block *token* as they are."""
        start, end = self._range(token)
        self.code[start:end] = b"\1" * (end - start)

    def offsets(self, token: Token) -> list[int] | None:
        """Map every character of a *token* to its place in the text, if found."""
        first = token.map[0] if token.map else 0
        result: list[int] = []
        for number, part in enumerate(token.content.removesuffix("\n").split("\n")):
            index = first + number
            column = self._column(index, part)
            if column < 0:
                return None
            self.cursors[index] = column + len(part)
            start = self.starts[index] + column
            result.extend(range(start, start + len(part) + 1))
        return result

    def _column(self, index: int, part: str) -> int:
        line, cursor = self.lines[index], self.cursors.get(index, 0)
        candidates = line, line.rstrip()
        return next(
            (
                len(candidate) - len(part)
                for candidate in candidates
                if candidate.endswith(part) and len(candidate) - len(part) >= cursor
            ),
            line.find(part, cursor),
        )

    def escape_brackets(self, token: Token) -> None:
        """Escape every bracket of a *token* whose links cannot be placed."""
        start, end = self._range(token)
        self.escapes.update(
            position
            for position in range(start, end)
            if self.text[position] == _BRACKET and not self.code[position]
        )


def _closed(source: _Source, token: Token) -> bool:
    """Return whether a fence *token* ends with its closing fence."""
    first, last = token.map or (0, 0)
    closing = _CONTAINER.sub("", source.lines[last - 1]).rstrip()
    marker = token.markup
    return (
        last - first > 1 and len(closing) >= len(marker) and set(closing) == {marker[0]}
    )


def _place(source: _Source, token: Token, spans: set[_Span], *, code: bool) -> None:
    """Keep the code spans of a *token* and escape its links that are not allowed."""
    offsets = source.offsets(token)
    if offsets is None:
        source.escape_brackets(token)
        return
    for span in spans:
        if code and span.kind == _CODE:
            for position in offsets[span.start : span.end]:
                source.code[position] = 1
        elif span.kind == _LINK and not _allowed_link(span.href):
            source.escapes.add(offsets[span.start])


def _active_angle(text: str, match: re.Match[str]) -> bool:
    """Return whether the ``<`` of *match* starts a tag or a link to neutralize."""
    name, after = match.group(3), text[match.end() : match.end() + 1]
    close = text.find(">", match.end())
    rest = text[match.end() : close if close >= 0 else len(text)]
    if after == _SCHEME_END and not match.group(2):
        return not _allowed_link(name + rest)
    href = _HREF.search(rest)
    return (not after or after in _TAG_END) and (
        name.lower() not in _FORMATTING_TAGS
        or (href is not None and not _allowed_link(href.group(href.lastindex or 0)))
    )


def _spans(text: str) -> set[_Span]:
    """Return the constructs of *text* read as inline Markdown."""
    env: dict[str, dict[str, set[_Span]]] = {}
    _PARSER.parseInline(text, env)
    return env.get("spans", {}).get(text, set())


def _place_all(source: _Source, text: str) -> None:
    """Keep the code of *text* and escape the links that are not allowed."""
    env: dict[str, dict[str, set[_Span]]] = {}
    tokens = _PARSER.parse(text, env)
    for token in tokens:
        if token.type == _FENCE and _closed(source, token):
            source.keep(token)
    for token in tokens:
        if token.type == _INLINE:
            found = env.get("spans", {}).get(token.content, set())
            _place(source, token, found, code=True)
        elif token.type == _HTML_BLOCK:
            _place(source, token, _spans(token.content), code=False)


def _pass(text: str) -> str:
    """Escape everything outside code that may not stay active, once."""
    source = _Source(text)
    _place_all(source, text)
    source.escapes.update(
        match.end(1)
        for match in _ANGLE.finditer(text)
        if not source.code[match.end(1)] and _active_angle(text, match)
    )
    source.escapes.update(
        match.end(1) for match in _MEDIA.finditer(text) if not source.code[match.end(1)]
    )
    return "".join(
        _ENTITIES[char] if position in source.escapes else char
        for position, char in enumerate(text)
    )


def neutralize(markdown: str) -> str:
    """Return *markdown* in which only formatting and allowed links stay active."""
    text = markdown.replace("\r\n", "\n").replace("\r", "\n")
    while (result := _pass(text)) != text:
        text = result
    return text


__all__ = ["neutralize"]
