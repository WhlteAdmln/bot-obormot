# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the environment reader."""

import pytest

from bot_obormot.config.model.readers import EnvironmentReader


def test_reads_a_stripped_lowercase_string() -> None:
    environ = {"LLM_TOKEN_COUNTING": "  LlamaCpp \t"}
    reader = EnvironmentReader(environ)

    value = reader.read_str("LLM_TOKEN_COUNTING", "auto", strip=True, lower=True)

    expected = "llamacpp"
    assert value == expected, "the string is not stripped and lowercased"


@pytest.mark.parametrize("value", ["", "   ", "\t\n"])
def test_returns_the_default_for_a_blank_string(value: str) -> None:
    environ = {"LLM_MODEL": value}
    reader = EnvironmentReader(environ)

    actual = reader.read_str("LLM_MODEL", "qwen3-локальная")

    expected = "qwen3-локальная"
    assert actual == expected, "a blank string does not take the default"


def test_returns_the_default_for_a_missing_url() -> None:
    environ = {"LLM_API_KEY": "sk-unrelated"}
    reader = EnvironmentReader(environ)

    actual = reader.read_url("LLM_BASE_URL", "http://10.0.3.7:8081/v1")

    expected = "http://10.0.3.7:8081/v1"
    assert actual == expected, "a missing URL does not take the default"


def test_returns_a_url_without_trailing_slashes() -> None:
    environ = {"DOCUMENT_BASE_URL": " HTTPS://docs.lan:8443/api// "}
    reader = EnvironmentReader(environ)

    actual = reader.read_url("DOCUMENT_BASE_URL", "", strip=True)

    expected = "HTTPS://docs.lan:8443/api"
    assert actual == expected, "the URL is not stripped of its trailing slashes"


def test_keeps_an_empty_default_url() -> None:
    environ = {"TRANSCRIPTION_BASE_URL": " "}
    reader = EnvironmentReader(environ)

    reader.read_url("TRANSCRIPTION_BASE_URL", "", strip=True)

    expected_empty: list[str] = []
    assert reader.errors == expected_empty, "an empty default URL is reported"


@pytest.mark.parametrize(
    "value",
    ["127.0.0.1:8000", "ftp://files.lan/asr", "http://", "https:///v1", "http://[::1"],
    ids=["no-scheme", "ftp", "no-host", "empty-host", "broken-ipv6"],
)
def test_records_an_error_for_an_invalid_url(value: str) -> None:
    environ = {"TRANSCRIPTION_BASE_URL": value}
    reader = EnvironmentReader(environ)

    reader.read_url("TRANSCRIPTION_BASE_URL", "", strip=True)

    expected_count = 1
    assert len(reader.errors) == expected_count, f"the URL {value!r} is accepted"


@pytest.mark.parametrize(
    "value",
    ["http://127.0.0.1:9/v 1", "http://127.0.0.1:9/v\x01", "http://ho st/"],
    ids=["space-in-path", "control-in-path", "space-in-host"],
)
def test_records_an_error_for_a_url_with_disallowed_characters(value: str) -> None:
    environ = {"TRANSCRIPTION_BASE_URL": value}
    reader = EnvironmentReader(environ)

    reader.read_url("TRANSCRIPTION_BASE_URL", "", strip=True)

    expected_count = 1
    assert len(reader.errors) == expected_count, f"the URL {value!r} is accepted"


def test_returns_the_default_for_an_invalid_url() -> None:
    environ = {"LLM_BASE_URL": "llm-server:8080/v1"}
    reader = EnvironmentReader(environ)

    actual = reader.read_url("LLM_BASE_URL", "http://127.0.0.2:9090/v1")

    expected = "http://127.0.0.2:9090/v1"
    assert actual == expected, "an invalid URL does not fall back to the default"


def test_returns_the_default_for_an_invalid_log_level() -> None:
    environ = {"LOG_LEVEL": "подробно"}
    reader = EnvironmentReader(environ)

    actual = reader.read_log_level("ERROR")

    expected = "ERROR"
    assert actual == expected, "an invalid level does not fall back to the default"


def test_records_an_error_for_an_invalid_log_level() -> None:
    environ = {"LOG_LEVEL": "trace"}
    reader = EnvironmentReader(environ)

    reader.read_log_level("INFO")

    expected_count = 1
    assert len(reader.errors) == expected_count, "the invalid level is not recorded"


def test_returns_the_default_for_an_invalid_integer() -> None:
    environ = {"LLM_MAX_TOKENS": "много"}
    reader = EnvironmentReader(environ)
    default = 517

    value = reader.read_int("LLM_MAX_TOKENS", default)

    assert value == default, "an invalid integer does not fall back to the default"


def test_records_an_error_for_an_invalid_integer() -> None:
    environ = {"LLM_TIMEOUT": "-3"}
    reader = EnvironmentReader(environ)

    reader.read_int("LLM_TIMEOUT", 300)

    expected_count = 1
    assert len(reader.errors) == expected_count, "the invalid integer is not recorded"


def test_records_an_error_for_an_integer_above_the_maximum() -> None:
    environ = {"TELEGRAM_MAX_FILE_MB": "4096"}
    reader = EnvironmentReader(environ)

    reader.read_int("TELEGRAM_MAX_FILE_MB", 20, maximum=2000)

    expected_count = 1
    assert len(reader.errors) == expected_count, "the large integer is not recorded"


def test_returns_the_default_for_an_integer_above_the_maximum() -> None:
    environ = {"LLM_MAX_TOKENS": "90001"}
    reader = EnvironmentReader(environ)
    default = 2048

    value = reader.read_int("LLM_MAX_TOKENS", default, maximum=8192)

    assert value == default, "a large integer does not fall back to the default"


def test_returns_none_for_an_invalid_optional_integer() -> None:
    environ = {"LLM_CONTEXT_SIZE": "4k"}
    reader = EnvironmentReader(environ)

    value = reader.read_optional_int("LLM_CONTEXT_SIZE")

    assert value is None, "an invalid optional integer is not replaced by None"


def test_returns_the_default_for_an_out_of_range_float() -> None:
    environ = {"LLM_TOP_P": "1.25"}
    reader = EnvironmentReader(environ)
    default = 0.85

    value = reader.read_float("LLM_TOP_P", default, minimum=0.0, maximum=1.0)

    assert value == default, "an out-of-range float does not fall back to the default"


def test_returns_the_default_for_an_invalid_boolean() -> None:
    environ = {"ALLOW_ALL_USERS": "наверное"}
    reader = EnvironmentReader(environ)

    value = reader.read_bool("ALLOW_ALL_USERS", default=True)

    assert value is True, "an invalid boolean does not fall back to the default"


def test_returns_no_ids_for_an_invalid_list() -> None:
    environ = {"ADMIN_IDS": "41, сорок два"}
    reader = EnvironmentReader(environ)

    value = reader.read_ids("ADMIN_IDS")

    expected_empty: set[int] = set()
    assert value == expected_empty, "an invalid ID list is not replaced by an empty set"
