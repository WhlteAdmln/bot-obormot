# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the warnings about ignored settings."""

import pytest

from bot_obormot.config.model.ignored import ignored_setting_warnings


def test_warns_that_admin_ids_is_ignored() -> None:
    environ = {"SUPERVISOR_ID": "17", "ADMIN_IDS": "305, 4096"}
    expected = [
        (
            "ADMIN_IDS is ignored: administrators are managed with /admin_add and "
            "/admin_remove."
        )
    ]
    actual = ignored_setting_warnings(environ)
    assert actual == expected, "the ADMIN_IDS warning is missing or wrong"


@pytest.mark.parametrize(
    "environ",
    [
        {"SUPERVISOR_ID": "23"},
        {"SUPERVISOR_ID": "58", "ADMIN_IDS": ""},
        {"SUPERVISOR_ID": "91", "ADMIN_IDS": " \t "},
    ],
)
def test_returns_no_warnings_without_an_ignored_value(environ: dict[str, str]) -> None:
    expected_empty: list[str] = []
    actual = ignored_setting_warnings(environ)
    assert actual == expected_empty, "a warning was returned for an unset setting"
