# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the Telegram file limit."""

from bot_obormot.services.telegram.limit import FileLimit


def test_fits_a_file_of_exactly_its_size() -> None:
    size = 37 * 1024 * 1024
    assert FileLimit(37).fits(size), "a file of exactly the limit does not fit"


def test_does_not_fit_a_file_one_byte_over_its_size() -> None:
    size = 5 * 1024 * 1024 + 1
    assert not FileLimit(5).fits(size), "a file one byte over the limit fits"
