# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for formatting tg html."""

import pytest

from bot_obormot.services.chat.formatting import (
    sanitize_html,
)


def test_sanitize_html_keeps_supported_tags_and_escapes_the_rest() -> None:
    text = (
        '<b>x</b> a<br>b & <a href="javascript:x">l</a> '
        '<a href="https://e.com?a=1&b=2">ok</a> '
        '<code class="language-py">c</code> <span>n</span> 1<2'
    )

    expected_sanitize_html = (
        "<b>x</b> a\nb &amp; l "
        '<a href="https://e.com?a=1&amp;b=2">ok</a> '
        '<code class="language-py">c</code> n 1&lt;2'
    )
    result = sanitize_html(text)
    assert result == expected_sanitize_html, "the html was sanitized wrongly"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("x &lt; 7", "x &lt; 7", id="lt"),
        pytest.param("9 &gt; y", "9 &gt; y", id="gt"),
        pytest.param("Tom &amp; Jerry", "Tom &amp; Jerry", id="amp"),
        pytest.param("say &quot;hi&quot;", "say &quot;hi&quot;", id="quot"),
    ],
)
def test_sanitize_html_keeps_entities_that_telegram_supports(
    text: str, expected: str
) -> None:
    result = sanitize_html(text)
    assert result == expected, "a Telegram entity was not kept as written"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("year &#1987; end", "year &#1987; end", id="decimal"),
        pytest.param("letter &#x4a;", "letter &#x4a;", id="hex-lower"),
        pytest.param("&#X1F642; smile", "&#X1F642; smile", id="hex-upper"),
    ],
)
def test_sanitize_html_keeps_numeric_entities(text: str, expected: str) -> None:
    result = sanitize_html(text)
    assert result == expected, "a numeric entity was not kept as written"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("&copy; 2031", "© 2031", id="copy"),
        pytest.param("a&nbsp;b", "a\xa0b", id="nbsp"),
        pytest.param("it&apos;s", "it's", id="apos"),
        pytest.param("&LT;div&GT;", "&lt;div&gt;", id="upper-case-lt-gt"),
    ],
)
def test_sanitize_html_decodes_other_named_entities(text: str, expected: str) -> None:
    result = sanitize_html(text)
    assert result == expected, "a named entity was not decoded and escaped"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("&zork; gone", "&amp;zork; gone", id="unknown-name"),
        pytest.param("Q&A;x", "Q&amp;A;x", id="unknown-short-name"),
    ],
)
def test_sanitize_html_escapes_unknown_entities(text: str, expected: str) -> None:
    result = sanitize_html(text)
    assert result == expected, "an unknown entity was not escaped"


def test_sanitize_html_keeps_custom_emoji_with_numeric_id() -> None:
    text = '<tg-emoji emoji-id="5368324170671202286">👍</tg-emoji>'
    result = sanitize_html(text)
    assert result == text, "a valid custom emoji tag was changed"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param('<tg-emoji emoji-id="81x9">🔥</tg-emoji>', "🔥", id="letters"),
        pytest.param('<tg-emoji emoji-id="">ok</tg-emoji>', "ok", id="empty"),
        pytest.param("<tg-emoji>✨ star</tg-emoji>", "✨ star", id="missing"),
    ],
)
def test_sanitize_html_drops_custom_emoji_without_numeric_id(
    text: str, expected: str
) -> None:
    result = sanitize_html(text)
    assert result == expected, "a custom emoji tag without a numeric id was kept"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "<blockquote expandable>long tale</blockquote>",
            "<blockquote expandable>long tale</blockquote>",
            id="bare-attribute",
        ),
        pytest.param(
            '<BLOCKQUOTE Expandable="yes" title="t">verse</BLOCKQUOTE>',
            "<blockquote expandable>verse</blockquote>",
            id="valued-attribute",
        ),
    ],
)
def test_sanitize_html_keeps_expandable_blockquote(text: str, expected: str) -> None:
    result = sanitize_html(text)
    assert result == expected, "the expandable flag of a blockquote was lost"


def test_sanitize_html_drops_other_blockquote_attributes() -> None:
    text = '<blockquote class="wide" cite="x">quote 42</blockquote>'
    expected = "<blockquote>quote 42</blockquote>"
    result = sanitize_html(text)
    assert result == expected, "a blockquote kept an attribute that is not allowed"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "<code><b>x</b></code> <i>tail</i>",
            "<code>&lt;b&gt;x&lt;/b&gt;</code> <i>tail</i>",
            id="bold-in-code",
        ),
        pytest.param(
            '<pre>def f(): <a href="https://q.org">7</a></pre><u>end</u>',
            '<pre>def f(): &lt;a href="https://q.org"&gt;7&lt;/a&gt;</pre><u>end</u>',
            id="link-in-pre",
        ),
        pytest.param(
            "<code>a <pre>nested</pre> z</code>",
            "<code>a &lt;pre&gt;nested&lt;/pre&gt; z</code>",
            id="pre-in-code",
        ),
        pytest.param(
            "<pre><code><i>row</i></code></pre>",
            "<pre><code>&lt;i&gt;row&lt;/i&gt;</code></pre>",
            id="italic-in-pre-code",
        ),
    ],
)
def test_sanitize_html_shows_tags_inside_code_as_text(text: str, expected: str) -> None:
    result = sanitize_html(text)
    assert result == expected, "a tag inside code was kept as an entity"


def test_sanitize_html_keeps_language_code_inside_pre() -> None:
    text = '<pre><code class="language-rust">let n = 3;</code></pre>'
    result = sanitize_html(text)
    assert result == text, "the language code block inside pre was changed"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "<a href='https://e.org/q'>s</a>",
            '<a href="https://e.org/q">s</a>',
            id="single-quoted",
        ),
        pytest.param(
            "<a href=https://e.org/u>u</a>",
            '<a href="https://e.org/u">u</a>',
            id="unquoted",
        ),
        pytest.param(
            '<a HREF = "https://e.org/x">x</a>',
            '<a href="https://e.org/x">x</a>',
            id="spaced-upper",
        ),
        pytest.param(
            "<code class=language-go>c</code>",
            '<code class="language-go">c</code>',
            id="unquoted-class",
        ),
        pytest.param(
            "<blockquote expandable>q</blockquote>",
            "<blockquote expandable>q</blockquote>",
            id="flag",
        ),
    ],
)
def test_sanitize_html_reads_every_attribute_syntax(text: str, expected: str) -> None:
    result = sanitize_html(text)
    assert result == expected, "an attribute was read wrongly"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param('<tg-emoji emoji-id="١٢٣">e</tg-emoji>', "e", id="emoji-id"),
        pytest.param("n &#١٢; m", "n &amp;#١٢; m", id="entity"),
    ],
)
def test_sanitize_html_accepts_only_ascii_digits(text: str, expected: str) -> None:
    result = sanitize_html(text)
    assert result == expected, "non-ASCII digits were accepted as a number"
