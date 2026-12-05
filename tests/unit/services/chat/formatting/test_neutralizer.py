# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the neutralizing of untrusted Markdown."""

import pytest

from bot_obormot.services.chat.formatting.neutralizer import neutralize


@pytest.mark.parametrize(
    "text",
    [
        "**Жирный**, *курсив*, ~~зачёркнутый~~ и `код`.",
        "# Заголовок\n\n| a | b |\n|---|---|\n| 1 | 2 |",
        "- [ ] задача\n- [x] готово\n\n1. первый\n2. второй",
        "Формула $E = mc^2$, ||спойлер|| и ==метка==.",
        "<u>под</u>, <sub>2</sub>, <tg-spoiler>тайна</tg-spoiler> и <b>жир</b>",
        "<details><summary>Ещё</summary>скрытое</details>",
        "> цитата\n>\n> ещё строка",
        "Сайт [пример](https://example.org/путь?q=1) и [почта](mailto:a@b.org).",
        "[Пользователь](tg://user?id=4815162342) и <https://ex.net/a>",
        '<a href="https://wiki.example.org/x">вики</a> и <a name="ch-2"></a>',
        "Сравнение: 2 < 3, a<b и <3",
        "Письмо <ops@example.net> и \\![не картинка]",
    ],
)
def test_keeps_formatting_and_allowed_links(text: str) -> None:
    assert neutralize(text) == text, "the formatting was changed"


@pytest.mark.parametrize(
    "text",
    [
        "```npm install``` installs the deps.\n\n**Next** step",
        "1. шаг\n\n    ```bash\n    echo <img src=x> ![a](b)\n    ```\n2. дальше",
        "*a*_b_",
    ],
)
def test_sends_the_inputs_the_old_converter_broke_unchanged(text: str) -> None:
    assert neutralize(text) == text, "the answer was changed"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "![кот](https://cdn.example.com/c.png)",
            "&#33;[кот](https://cdn.example.com/c.png)",
        ),
        (
            "![ ](tg://emoji?id=5368324170671202286)",
            "&#33;[ ](tg://emoji?id=5368324170671202286)",
        ),
        (
            "![ф][p]\n\n[p]: https://e.org/p.jpg",
            "&#33;[ф][p]\n\n[p]: https://e.org/p.jpg",
        ),
        ('<img src="https://e.org/i.png"/>', '&lt;img src="https://e.org/i.png"/>'),
        (
            "<video src=https://e.org/v.mp4></video>",
            "&lt;video src=https://e.org/v.mp4>&lt;/video>",
        ),
        ('<tg-map lat="41.9" long="12.5"/>', '&lt;tg-map lat="41.9" long="12.5"/>'),
        ("<tg-collage>x</tg-collage>", "&lt;tg-collage>x&lt;/tg-collage>"),
        ("<TG-Document src=x>", "&lt;TG-Document src=x>"),
    ],
)
def test_shows_media_as_text(text: str, expected: str) -> None:
    assert neutralize(text) == expected, "a media block stayed active"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            '<tg-button type="callback_data" data="ban">Жми</tg-button>',
            '&lt;tg-button type="callback_data" data="ban">Жми&lt;/tg-button>',
        ),
        (
            (
                '<tg-button-row><tg-button type="url" url="https://t.me">'
                "t</tg-button></tg-button-row>"
            ),
            (
                '&lt;tg-button-row>&lt;tg-button type="url" url="https://t.me">'
                "t&lt;/tg-button>&lt;/tg-button-row>"
            ),
        ),
        (
            "<p>кнопка <tg-button>x</tg-button></p>",
            "<p>кнопка &lt;tg-button>x&lt;/tg-button></p>",
        ),
    ],
)
def test_shows_buttons_as_text(text: str, expected: str) -> None:
    assert neutralize(text) == expected, "a button stayed active"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[звонок](tel:+79001234567)", "&#91;звонок](tel:+79001234567)"),
        ("[x](javascript:alert(1))", "&#91;x](javascript:alert(1))"),
        ("[файл](tg://photo?id=a1)", "&#91;файл](tg://photo?id=a1)"),
        ("[отчёт](report.pdf)", "&#91;отчёт](report.pdf)"),
        ("[и][r]\n\n[r]: tel:12", "&#91;и]&#91;r]\n\n[r]: tel:12"),
        ("<tel:+12> и <ftp://f.org/a>", "&lt;tel:+12> и &lt;ftp://f.org/a>"),
        ('<a href="tel:1">t</a>', '&lt;a href="tel:1">t</a>'),
        ("<a href='tg://document?id=q'>d</a>", "&lt;a href='tg://document?id=q'>d</a>"),
        ("| a |\n|---|\n| [b](sms:1) |", "| a |\n|---|\n| &#91;b](sms:1) |"),
    ],
)
def test_shows_links_with_other_schemes_as_text(text: str, expected: str) -> None:
    assert neutralize(text) == expected, "a forbidden link stayed active"


def test_shows_a_link_inside_an_image_description_as_text() -> None:
    text = "![a [y](tel:1) b](https://u.org)"
    expected = "&#33;&#91;a &#91;y](tel:1) b](https://u.org)"
    assert neutralize(text) == expected, "the inner link stayed active"


@pytest.mark.parametrize(
    "text",
    [
        "Пример `<img src=x>` и ``<tg-button>``",
        "```html\n<img src=x>\n![a](b)\n<tg-button>x</tg-button>\n```",
        "> ```\n> <video src=y>\n> ```",
        "~~~\n[з](tel:1)\n~~~~",
        "# Заголовок `<audio>` #",
        "| a | `<img>` |\n|---|---|\n| `![x](y)` | 2 |",
        "строка `a\n<img> b` конец",
    ],
)
def test_leaves_code_as_it_is(text: str) -> None:
    assert neutralize(text) == text, "the code was changed"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("```html\n<img src=x>\nбез конца", "```html\n&lt;img src=x>\nбез конца"),
        ("    <img src=x> отступ", "    &lt;img src=x> отступ"),
    ],
)
def test_neutralizes_code_with_uncertain_borders(text: str, expected: str) -> None:
    assert neutralize(text) == expected, "code with uncertain borders was trusted"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "<details>\n![a](https://e.org/p.png)\n</details>",
            "<details>\n&#33;[a](https://e.org/p.png)\n</details>",
        ),
        ("<details>\n[c](tel:1)\n</details>", "<details>\n&#91;c](tel:1)\n</details>"),
        ("<pre><img src=x></pre>", "<pre>&lt;img src=x></pre>"),
        ("x\n<div>\n<audio src=y>\n</div>", "x\n&lt;div>\n&lt;audio src=y>\n&lt;/div>"),
    ],
)
def test_neutralizes_html_blocks(text: str, expected: str) -> None:
    assert neutralize(text) == expected, "an HTML block stayed active"


def test_neutralizes_a_tag_after_a_backtick_inside_an_attribute() -> None:
    text = '<u title="`"><tg-button>x</tg-button>`'
    expected = '<u title="`">&lt;tg-button>x&lt;/tg-button>`'
    assert neutralize(text) == expected, "the backtick hid the button"


def test_neutralizes_after_an_escaped_backslash() -> None:
    text = "\\\\<img src=x> и \\\\![a](https://e.org/b.png)"
    expected = "\\\\&lt;img src=x> и \\\\&#33;[a](https://e.org/b.png)"
    assert neutralize(text) == expected, "an escaped backslash hid the media"


def test_normalizes_carriage_returns() -> None:
    text = "строка\r\n![a](https://e.org/b.png)\rконец"
    expected = "строка\n&#33;[a](https://e.org/b.png)\nконец"
    assert neutralize(text) == expected, "the line breaks were not normalized"


def test_escapes_every_bracket_of_a_paragraph_it_cannot_place() -> None:
    text = "- a\n\t[b](tel:1) [c](https://ok.org)"
    expected = "- a\n\t&#91;b](tel:1) &#91;c](https://ok.org)"
    assert neutralize(text) == expected, "a link of an unplaced paragraph stayed active"
