# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the bot descriptions built from the capabilities."""

from bot_obormot.services.capabilities import Capabilities
from bot_obormot.services.telegram import description


def test_text_fits_the_telegram_limit_with_every_capability() -> None:
    capabilities = Capabilities(audio=True, documents=True, video=True)
    limit = 512
    size = len(description.text(capabilities).encode("utf-16-le")) // 2
    assert size <= limit, "the description is longer than Telegram allows"


def test_summary_fits_the_telegram_limit_with_every_capability() -> None:
    capabilities = Capabilities(audio=True, documents=True, video=True)
    limit = 120
    size = len(description.summary(capabilities).encode("utf-16-le")) // 2
    assert size <= limit, "the short description is longer than Telegram allows"


def test_text_lists_an_enabled_capability() -> None:
    capabilities = Capabilities(audio=False, documents=True, video=False)
    line = "📄 Читать документы PDF, DOCX, XLSX, PPTX и другие форматы."
    text = description.text(capabilities)
    assert line in text, "the description hides an enabled capability"


def test_text_omits_a_disabled_capability() -> None:
    capabilities = Capabilities(audio=False, documents=True, video=True)
    line = "голосовые сообщения"
    text = description.text(capabilities)
    assert line not in text, "the description lists a disabled capability"


def test_text_ends_without_whitespace() -> None:
    capabilities = Capabilities(audio=True, documents=False, video=False)
    text = description.text(capabilities)
    assert text == text.rstrip(), "the description ends with whitespace"


def test_summary_names_an_enabled_input_kind() -> None:
    capabilities = Capabilities(audio=False, documents=False, video=True)
    kind = "видео"
    summary = description.summary(capabilities)
    assert kind in summary, "the short description hides an enabled input kind"


def test_summary_omits_a_disabled_input_kind() -> None:
    capabilities = Capabilities(audio=True, documents=False, video=True)
    kind = "документы"
    summary = description.summary(capabilities)
    assert kind not in summary, "the short description names a disabled input kind"


def test_listing_starts_with_the_title() -> None:
    capabilities = Capabilities(audio=True, documents=True, video=False)
    title = "✨ Что я умею:\n"
    listing = description.listing(capabilities)
    assert listing.startswith(title), "the capability list lost its title"
