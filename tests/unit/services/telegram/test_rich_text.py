# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the plain text of rich messages."""

from aiogram.types import (
    PhotoSize,
    RichBlockBlockQuotation,
    RichBlockCaption,
    RichBlockDetails,
    RichBlockDivider,
    RichBlockList,
    RichBlockListItem,
    RichBlockMathematicalExpression,
    RichBlockParagraph,
    RichBlockPhoto,
    RichBlockPreformatted,
    RichBlockPullQuotation,
    RichBlockSectionHeading,
    RichBlockSlideshow,
    RichBlockTable,
    RichBlockTableCell,
    RichBlockThinking,
    RichMessage,
    RichMessageButton,
    RichTextAnchor,
    RichTextBold,
    RichTextButton,
    RichTextCustomEmoji,
    RichTextItalic,
    RichTextMathematicalExpression,
    RichTextUrl,
)

from bot_obormot.services.telegram.rich_text import hyperlink, rich_message_text


def test_writes_address_after_link_text() -> None:
    text = "свежий отчёт"
    url = "https://example.org/report-17"
    expected = "свежий отчёт (https://example.org/report-17)"
    assert hyperlink(text, url) == expected, "the address does not follow the text"


def test_writes_address_once_when_text_is_address() -> None:
    url = "https://example.net/a?b=4"
    assert hyperlink(url, url) == url, "the address was repeated"


def test_returns_text_of_paragraph() -> None:
    text = "Погода в Тромсё меняется быстро."
    message = RichMessage(blocks=[RichBlockParagraph(text=text)])
    assert rich_message_text(message) == text, "the paragraph text was changed"


def test_separates_blocks_with_blank_line() -> None:
    message = RichMessage(
        blocks=[
            RichBlockSectionHeading(text="Итоги квартала", size=2),
            RichBlockParagraph(text="Выручка выросла на 12%."),
        ]
    )
    expected = "Итоги квартала\n\nВыручка выросла на 12%."
    assert rich_message_text(message) == expected, "blocks are not apart"


def test_joins_nested_formatted_spans() -> None:
    bold = RichTextBold(text=["хлеб и ", RichTextItalic(text="кефир")])
    message = RichMessage(blocks=[RichBlockParagraph(text=["Купи ", bold])])
    expected = "Купи хлеб и кефир"
    assert rich_message_text(message) == expected, "the formatted spans lost text"


def test_writes_address_of_url_span() -> None:
    span = RichTextUrl(text="документация", url="https://docs.example.com/v3")
    message = RichMessage(blocks=[RichBlockParagraph(text=["См. ", span])])
    expected = "См. документация (https://docs.example.com/v3)"
    assert rich_message_text(message) == expected, "the link address was lost"


def test_writes_custom_emoji_as_its_alternative() -> None:
    emoji = RichTextCustomEmoji(
        custom_emoji_id="5368324170671202286", alternative_text="🦉"
    )
    message = RichMessage(blocks=[RichBlockParagraph(text=["Сова ", emoji])])
    expected = "Сова 🦉"
    assert rich_message_text(message) == expected, "the emoji alternative was lost"


def test_writes_inline_formula_as_its_expression() -> None:
    formula = RichTextMathematicalExpression(expression="E = mc^2")
    message = RichMessage(blocks=[RichBlockParagraph(text=["Итак, ", formula])])
    expected = "Итак, E = mc^2"
    assert rich_message_text(message) == expected, "the formula was lost"


def test_drops_anchor_from_text() -> None:
    anchor = RichTextAnchor(name="glava-3")
    message = RichMessage(blocks=[RichBlockParagraph(text=[anchor, "Глава третья"])])
    expected = "Глава третья"
    assert rich_message_text(message) == expected, "the anchor left text behind"


def test_fences_code_with_its_language() -> None:
    block = RichBlockPreformatted(text="print(sum([3, 4]))", language="python")
    message = RichMessage(blocks=[block])
    expected = "```python\nprint(sum([3, 4]))\n```"
    assert rich_message_text(message) == expected, "the code is not fenced"


def test_puts_labels_before_list_items() -> None:
    items = [
        RichBlockListItem(label="1.", blocks=[RichBlockParagraph(text="Мука")]),
        RichBlockListItem(label="2.", blocks=[RichBlockParagraph(text="Яйца")]),
    ]
    message = RichMessage(blocks=[RichBlockList(items=items)])
    expected = "1. Мука\n2. Яйца"
    assert rich_message_text(message) == expected, "the list labels are missing"


def test_indents_nested_list_under_its_item() -> None:
    inner = RichBlockList(
        items=[RichBlockListItem(label="•", blocks=[RichBlockParagraph(text="Ось")])]
    )
    item = RichBlockListItem(
        label="10.", blocks=[RichBlockParagraph(text="Ремонт"), inner]
    )
    message = RichMessage(blocks=[RichBlockList(items=[item])])
    expected = "10. Ремонт\n    • Ось"
    assert rich_message_text(message) == expected, "the nested list is not indented"


def test_marks_checked_task() -> None:
    item = RichBlockListItem(
        label="-",
        blocks=[RichBlockParagraph(text="Позвонить в банк")],
        has_checkbox=True,
        is_checked=True,
    )
    message = RichMessage(blocks=[RichBlockList(items=[item])])
    expected = "- [x] Позвонить в банк"
    assert rich_message_text(message) == expected, "the checked task is not marked"


def test_marks_open_task() -> None:
    item = RichBlockListItem(
        label="*", blocks=[RichBlockParagraph(text="Сдать отчёт")], has_checkbox=True
    )
    message = RichMessage(blocks=[RichBlockList(items=[item])])
    expected = "* [ ] Сдать отчёт"
    assert rich_message_text(message) == expected, "the open task is not marked"


def test_separates_table_cells_by_bars() -> None:
    cells = [
        [
            RichBlockTableCell(align="left", valign="top", text="Город"),
            RichBlockTableCell(align="left", valign="top", text="Жители"),
        ],
        [
            RichBlockTableCell(align="left", valign="top", text="Казань"),
            RichBlockTableCell(align="right", valign="top", text="1 318 604"),
        ],
    ]
    message = RichMessage(blocks=[RichBlockTable(cells=cells, caption="Перепись")])
    expected = "Перепись\n\nГород | Жители\nКазань | 1 318 604"
    assert rich_message_text(message) == expected, "the table rows are wrong"


def test_leaves_empty_table_cell_blank() -> None:
    cells = [
        [
            RichBlockTableCell(align="left", valign="top"),
            RichBlockTableCell(align="left", valign="top", text="Q2"),
        ]
    ]
    message = RichMessage(blocks=[RichBlockTable(cells=cells)])
    expected = " | Q2"
    assert rich_message_text(message) == expected, "the empty cell is not blank"


def test_marks_quotation_lines_and_credit() -> None:
    block = RichBlockBlockQuotation(
        blocks=[RichBlockParagraph(text="Тише едешь —\nдальше будешь.")],
        credit="пословица",
    )
    message = RichMessage(blocks=[block])
    expected = "> Тише едешь —\n> дальше будешь.\n> — пословица"
    assert rich_message_text(message) == expected, "the quotation is not marked"


def test_writes_caption_of_photo() -> None:
    photo = PhotoSize(file_id="AgAD-71", file_unique_id="u-71", width=640, height=480)
    caption = RichBlockCaption(text="Закат над Ладогой", credit="Ирина")
    message = RichMessage(blocks=[RichBlockPhoto(photo=[photo], caption=caption)])
    expected = "Закат над Ладогой — Ирина"
    assert rich_message_text(message) == expected, "the photo caption was lost"


def test_skips_photo_without_caption() -> None:
    photo = PhotoSize(file_id="AgAD-93", file_unique_id="u-93", width=90, height=90)
    message = RichMessage(
        blocks=[RichBlockPhoto(photo=[photo]), RichBlockParagraph(text="Вот так.")]
    )
    expected = "Вот так."
    assert rich_message_text(message) == expected, "a photo without caption left text"


def test_writes_summary_before_details() -> None:
    block = RichBlockDetails(
        summary="Подробности", blocks=[RichBlockParagraph(text="Срок — пятница.")]
    )
    message = RichMessage(blocks=[block])
    expected = "Подробности\n\nСрок — пятница."
    assert rich_message_text(message) == expected, "the details lost their summary"


def test_skips_thinking_of_another_model() -> None:
    message = RichMessage(
        blocks=[
            RichBlockThinking(text="Пользователь спрашивает про налоги..."),
            RichBlockParagraph(text="Ставка — 13%."),
        ]
    )
    expected = "Ставка — 13%."
    assert rich_message_text(message) == expected, "the thinking reached the text"


def test_skips_divider() -> None:
    message = RichMessage(
        blocks=[
            RichBlockParagraph(text="До"),
            RichBlockDivider(),
            RichBlockParagraph(text="После"),
        ]
    )
    expected = "До\n\nПосле"
    assert rich_message_text(message) == expected, "the divider left text"


def test_writes_inline_button_as_its_label() -> None:
    button = RichMessageButton(text="Открыть карту", url="https://maps.example/p/5")
    message = RichMessage(
        blocks=[RichBlockParagraph(text=["Жми: ", RichTextButton(button=button)])]
    )
    expected = "Жми: Открыть карту"
    assert rich_message_text(message) == expected, "the button label was lost"


def test_writes_formula_block_as_its_expression() -> None:
    block = RichBlockMathematicalExpression(expression="\\int_0^1 x\\,dx = 1/2")
    message = RichMessage(blocks=[block])
    expected = "\\int_0^1 x\\,dx = 1/2"
    assert rich_message_text(message) == expected, "the formula block was lost"


def test_marks_pull_quotation_and_its_credit() -> None:
    block = RichBlockPullQuotation(text="Краткость — сестра таланта.", credit="Чехов")
    message = RichMessage(blocks=[block])
    expected = "> Краткость — сестра таланта.\n> — Чехов"
    assert rich_message_text(message) == expected, "the pull quotation is not marked"


def test_writes_slideshow_captions_then_its_own() -> None:
    photo = PhotoSize(file_id="AgAD-55", file_unique_id="u-55", width=800, height=600)
    slide = RichBlockPhoto(photo=[photo], caption=RichBlockCaption(text="Слайд 2"))
    block = RichBlockSlideshow(
        blocks=[slide], caption=RichBlockCaption(text="Поездка в Выборг")
    )
    message = RichMessage(blocks=[block])
    expected = "Слайд 2\n\nПоездка в Выборг"
    assert rich_message_text(message) == expected, "the slideshow lost a caption"
