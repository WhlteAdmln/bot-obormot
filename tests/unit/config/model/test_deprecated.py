# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the deprecated setting names and their warnings."""

import pytest

from bot_obormot.config.model.deprecated import (
    deprecated_setting_warnings,
    effective_setting_name,
)


@pytest.mark.parametrize(
    ("name", "value", "expected"),
    [
        (
            "AUDIODOC_URL",
            "http://127.0.0.1:8000",
            (
                "AUDIODOC_URL is deprecated: use TRANSCRIPTION_BASE_URL and "
                "DOCUMENT_BASE_URL instead."
            ),
        ),
        (
            "AUDIODOC_AUDIO_KEY",
            "ключ-аудио-1",
            "AUDIODOC_AUDIO_KEY is deprecated: use TRANSCRIPTION_API_KEY instead.",
        ),
        (
            "AUDIODOC_DOCUMENT_KEY",
            "Doc_K3y",
            "AUDIODOC_DOCUMENT_KEY is deprecated: use DOCUMENT_API_KEY instead.",
        ),
        (
            "AUDIODOC_AUDIO_TIMEOUT",
            "240",
            "AUDIODOC_AUDIO_TIMEOUT is deprecated: use TRANSCRIPTION_TIMEOUT instead.",
        ),
        (
            "AUDIODOC_DOCUMENT_TIMEOUT",
            "17",
            "AUDIODOC_DOCUMENT_TIMEOUT is deprecated: use DOCUMENT_TIMEOUT instead.",
        ),
    ],
)
def test_warns_about_each_deprecated_setting(
    name: str, value: str, expected: str
) -> None:
    environ = {"SUPERVISOR_ID": "64", name: value}
    actual = deprecated_setting_warnings(environ)
    assert actual == [expected], f"the {name} warning is missing or wrong"


@pytest.mark.parametrize(
    "environ",
    [
        {"SUPERVISOR_ID": "29"},
        {"SUPERVISOR_ID": "31", "AUDIODOC_URL": ""},
        {"SUPERVISOR_ID": "44", "AUDIODOC_AUDIO_KEY": " \t "},
    ],
)
def test_returns_no_warnings_without_a_deprecated_value(
    environ: dict[str, str],
) -> None:
    expected_empty: list[str] = []
    actual = deprecated_setting_warnings(environ)
    assert actual == expected_empty, "a warning was returned for an unset setting"


@pytest.mark.parametrize(
    ("name", "environ", "expected"),
    [
        ("DOCUMENT_BASE_URL", {"AUDIODOC_URL": "http://a.test"}, "AUDIODOC_URL"),
        (
            "TRANSCRIPTION_TIMEOUT",
            {"AUDIODOC_AUDIO_TIMEOUT": "70"},
            "AUDIODOC_AUDIO_TIMEOUT",
        ),
        (
            "TRANSCRIPTION_BASE_URL",
            {"AUDIODOC_URL": "http://a.test", "TRANSCRIPTION_BASE_URL": ""},
            "TRANSCRIPTION_BASE_URL",
        ),
        ("DOCUMENT_API_KEY", {"SUPERVISOR_ID": "3"}, "DOCUMENT_API_KEY"),
        ("LLM_API_KEY", {"AUDIODOC_DOCUMENT_KEY": "x9"}, "LLM_API_KEY"),
    ],
    ids=["deprecated-only", "deprecated-timeout", "new-set", "none-set", "unrelated"],
)
def test_effective_setting_name_falls_back_only_while_the_new_name_is_unset(
    name: str, environ: dict[str, str], expected: str
) -> None:
    actual = effective_setting_name(name, environ)
    assert actual == expected, f"the wrong name is read for {name}"
