# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the settings loader."""

from pathlib import Path

import pytest

from bot_obormot.config import load_default_system_prompt
from bot_obormot.config.model.loader import ConfigError, load_settings


def _full_environ() -> dict[str, str]:
    return {
        "BOT_TOKEN": " test-token ",
        "SUPERVISOR_ID": "42",
        "ALLOWED_USERS": "30",
        "ALLOW_ALL_USERS": "yes",
        "TELEGRAM_API_URL": " http://bot-api.lan:8081/ ",
        "TELEGRAM_API_LOCAL": "on",
        "TELEGRAM_MAX_FILE_MB": "1536",
        "LLM_BASE_URL": "http://llm.test/v1///",
        "LLM_TEMPERATURE": "0.2",
        "LLM_TOP_P": "1",
        "LLM_CONTEXT_SIZE": "8192",
        "LLM_TOKEN_COUNTING": "ESTIMATE",
        "LLM_SHOW_REASONING": "off",
        "BOT_OBORMOT_HOME": "/srv/bot-obormot",
        "DATABASE_PATH": " data/custom.db ",
        "TRANSCRIPTION_BASE_URL": " https://audio.test/// ",
        "TRANSCRIPTION_API_KEY": " transcription-key ",
        "TRANSCRIPTION_TIMEOUT": "37",
        "DOCUMENT_BASE_URL": " https://documents.test/v2/ ",
        "DOCUMENT_API_KEY": " document-key ",
        "DOCUMENT_TIMEOUT": "61",
    }


def _invalid_environ() -> dict[str, str]:
    return {
        "SUPERVISOR_ID": "invalid",
        "ALLOWED_USERS": "-1",
        "ALLOW_ALL_USERS": "maybe",
        "LLM_TEMPERATURE": "nan",
        "LLM_TOP_P": "2",
        "LLM_TOKEN_COUNTING": "unknown",
        "LOG_LEVEL": "verbose",
        "TRANSCRIPTION_BASE_URL": "127.0.0.1:8000",
    }


def _write_prompt(prompt_file: Path, content: bytes | None) -> None:
    if content is not None:
        prompt_file.write_bytes(content)


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        ("BOT_TOKEN", "test-token"),
        ("SUPERVISOR_ID", 42),
        ("ALLOWED_USERS", {30}),
        ("ALLOW_ALL_USERS", True),
        ("TELEGRAM_API_URL", "http://bot-api.lan:8081"),
        ("TELEGRAM_API_LOCAL", True),
        ("TELEGRAM_MAX_FILE_MB", 1536),
        ("LLM_BASE_URL", "http://llm.test/v1"),
        ("LLM_TEMPERATURE", 0.2),
        ("LLM_TOP_P", 1.0),
        ("LLM_CONTEXT_SIZE", 8192),
        ("LLM_TOKEN_COUNTING", "estimate"),
        ("LLM_SHOW_REASONING", False),
        ("DATABASE_PATH", "/srv/bot-obormot/data/custom.db"),
        ("TRANSCRIPTION_BASE_URL", "https://audio.test"),
        ("TRANSCRIPTION_API_KEY", "transcription-key"),
        ("TRANSCRIPTION_TIMEOUT", 37),
        ("DOCUMENT_BASE_URL", "https://documents.test/v2"),
        ("DOCUMENT_API_KEY", "document-key"),
        ("DOCUMENT_TIMEOUT", 61),
    ],
)
def test_load_settings_uses_the_supplied_environment(
    attribute: str, expected: object
) -> None:
    settings = load_settings(_full_environ())
    actual = getattr(settings, attribute)
    assert actual == expected, f"{attribute} does not match the environment"


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        ("TRANSCRIPTION_BASE_URL", ""),
        ("TRANSCRIPTION_API_KEY", ""),
        ("TRANSCRIPTION_TIMEOUT", 180),
        ("DOCUMENT_BASE_URL", ""),
        ("DOCUMENT_API_KEY", ""),
        ("DOCUMENT_TIMEOUT", 300),
    ],
)
def test_load_settings_disables_the_backends_when_no_url_is_configured(
    attribute: str, expected: object
) -> None:
    environ = {"SUPERVISOR_ID": "1"}
    settings = load_settings(environ)
    actual = getattr(settings, attribute)
    assert actual == expected, f"{attribute} is not the disabled default"


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        ("TELEGRAM_API_URL", ""),
        ("TELEGRAM_API_LOCAL", False),
        ("TELEGRAM_MAX_FILE_MB", 20),
    ],
)
def test_load_settings_uses_the_cloud_bot_api_when_no_server_is_configured(
    attribute: str, expected: object
) -> None:
    environ = {"SUPERVISOR_ID": "3"}
    settings = load_settings(environ)
    actual = getattr(settings, attribute)
    assert actual == expected, f"{attribute} is not the cloud Bot API default"


def test_load_settings_rejects_a_local_server_without_its_url() -> None:
    environ = {"SUPERVISOR_ID": "4", "TELEGRAM_API_LOCAL": "true"}
    setting_name = "TELEGRAM_API_URL"

    with pytest.raises(ConfigError) as error:
        load_settings(environ)

    named = any(setting_name in message for message in error.value.errors)
    assert named, "no error names the missing server URL"


def test_load_settings_rejects_a_file_limit_over_20_mb_from_the_cloud_api() -> None:
    environ = {"SUPERVISOR_ID": "9", "TELEGRAM_MAX_FILE_MB": "21"}
    setting_name = "TELEGRAM_API_LOCAL"

    with pytest.raises(ConfigError) as error:
        load_settings(environ)

    named = any(setting_name in message for message in error.value.errors)
    assert named, "no error asks for a local server to raise the file limit"


def test_load_settings_rejects_a_file_limit_over_2000_mb_from_a_local_server() -> None:
    environ = {
        "SUPERVISOR_ID": "12",
        "TELEGRAM_API_URL": "http://10.0.4.7:8081",
        "TELEGRAM_API_LOCAL": "true",
        "TELEGRAM_MAX_FILE_MB": "2001",
    }
    expected_text = "at most 2000"

    with pytest.raises(ConfigError) as error:
        load_settings(environ)

    named = any(expected_text in message for message in error.value.errors)
    assert named, "no error names the highest file limit"


def test_load_settings_accepts_a_file_limit_of_2000_mb_from_a_local_server() -> None:
    environ = {
        "SUPERVISOR_ID": "14",
        "TELEGRAM_API_URL": "https://bot-api.home.arpa",
        "TELEGRAM_API_LOCAL": "1",
        "TELEGRAM_MAX_FILE_MB": "2000",
    }
    expected = 2000
    actual = load_settings(environ).TELEGRAM_MAX_FILE_MB
    assert expected == actual, "the highest file limit is lost"


def test_load_settings_accepts_a_file_limit_under_20_mb_from_the_cloud_api() -> None:
    environ = {"SUPERVISOR_ID": "17", "TELEGRAM_MAX_FILE_MB": "7"}
    expected = 7
    actual = load_settings(environ).TELEGRAM_MAX_FILE_MB
    assert expected == actual, "a small file limit is lost"


def test_load_settings_reports_one_error_for_an_invalid_url_of_a_local_server() -> None:
    environ = {
        "SUPERVISOR_ID": "6",
        "TELEGRAM_API_URL": "tg-api.internal:8081",
        "TELEGRAM_API_LOCAL": "yes",
    }
    expected_count = 1

    with pytest.raises(ConfigError) as error:
        load_settings(environ)

    assert expected_count == len(error.value.errors), (
        "the invalid URL was reported twice"
    )


@pytest.mark.parametrize(
    ("name", "value", "expected"),
    [
        ("LOG_LEVEL", "", "INFO"),
        ("LLM_BASE_URL", "", "http://127.0.0.1:8080/v1"),
        ("LLM_API_KEY", " ", "not-needed"),
        ("LLM_MODEL", "", "local-model"),
        ("LLM_TEMPERATURE", "", 0.7),
        ("LLM_TOP_P", "\t", 0.9),
        ("LLM_MAX_TOKENS", "", 2048),
        ("LLM_TIMEOUT", "", 300),
        ("LLM_TOKEN_COUNTING", " ", "auto"),
        ("LLM_MAX_CONCURRENT_GENERATIONS", "", 1),
        ("MAX_STORED_EXCHANGES", "", 2000),
        ("DATABASE_PATH", "  ", "/srv/obormot-test/data/bot.db"),
        ("TRANSCRIPTION_TIMEOUT", "", 180),
        ("DOCUMENT_TIMEOUT", " ", 300),
    ],
)
def test_load_settings_uses_the_default_for_an_empty_setting(
    name: str, value: str, expected: object
) -> None:
    environ = {
        "SUPERVISOR_ID": "9",
        "BOT_OBORMOT_HOME": "/srv/obormot-test",
        name: value,
    }
    settings = load_settings(environ)
    actual = getattr(settings, name)
    assert actual == expected, f"an empty {name} does not take the default"


@pytest.mark.parametrize(("maximum", "expected"), [("11", 11), ("47", 30)])
def test_load_settings_keeps_the_default_history_limit_within_the_maximum(
    maximum: str, expected: int
) -> None:
    environ = {"SUPERVISOR_ID": "7", "MAX_HISTORY_EXCHANGES": maximum}
    settings = load_settings(environ)
    actual = settings.DEFAULT_HISTORY_EXCHANGES
    assert actual == expected, "the default history limit exceeds the maximum"


@pytest.mark.parametrize(
    ("name", "value", "attribute", "expected"),
    [
        (
            "AUDIODOC_URL",
            " http://10.8.0.1:8000/ ",
            "TRANSCRIPTION_BASE_URL",
            "http://10.8.0.1:8000",
        ),
        (
            "AUDIODOC_URL",
            "https://backend.example.internal",
            "DOCUMENT_BASE_URL",
            "https://backend.example.internal",
        ),
        (
            "AUDIODOC_AUDIO_KEY",
            " старый-ключ-аудио ",
            "TRANSCRIPTION_API_KEY",
            "старый-ключ-аудио",
        ),
        ("AUDIODOC_DOCUMENT_KEY", "doc-Ключ-7", "DOCUMENT_API_KEY", "doc-Ключ-7"),
        ("AUDIODOC_AUDIO_TIMEOUT", "93", "TRANSCRIPTION_TIMEOUT", 93),
        ("AUDIODOC_DOCUMENT_TIMEOUT", "411", "DOCUMENT_TIMEOUT", 411),
    ],
)
def test_load_settings_reads_a_deprecated_name_when_the_new_name_is_unset(
    name: str, value: str, attribute: str, expected: object
) -> None:
    environ = {"SUPERVISOR_ID": "5", name: value}
    settings = load_settings(environ)
    actual = getattr(settings, attribute)
    assert actual == expected, f"{name} did not fill {attribute}"


@pytest.mark.parametrize(
    ("environ", "attribute", "expected"),
    [
        (
            {
                "AUDIODOC_URL": "http://old.test",
                "TRANSCRIPTION_BASE_URL": "http://asr.test",
            },
            "TRANSCRIPTION_BASE_URL",
            "http://asr.test",
        ),
        (
            {"AUDIODOC_URL": "http://legacy.test:81", "DOCUMENT_BASE_URL": ""},
            "DOCUMENT_BASE_URL",
            "",
        ),
        (
            {"AUDIODOC_DOCUMENT_TIMEOUT": "12", "DOCUMENT_TIMEOUT": "48"},
            "DOCUMENT_TIMEOUT",
            48,
        ),
    ],
    ids=["new-url", "empty-new-url", "new-timeout"],
)
def test_load_settings_prefers_a_set_new_name_over_the_deprecated_one(
    environ: dict[str, str], attribute: str, expected: object
) -> None:
    settings = load_settings({"SUPERVISOR_ID": "8", **environ})
    actual = getattr(settings, attribute)
    assert actual == expected, f"the deprecated name overrode {attribute}"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SUPERVISOR_ID", "invalid"),
        ("ALLOWED_USERS", "0"),
        ("ALLOW_ALL_USERS", "maybe"),
        ("TELEGRAM_API_URL", "bot-api.lan:8081"),
        ("TELEGRAM_API_LOCAL", "пожалуй"),
        ("TELEGRAM_MAX_FILE_MB", "0"),
        ("LLM_TEMPERATURE", "-0.1"),
        ("LLM_TOP_P", "1.1"),
        ("LLM_MAX_TOKENS", "invalid"),
        ("LLM_TIMEOUT", "0"),
        ("LLM_CONTEXT_SIZE", "invalid"),
        ("LLM_TOKEN_COUNTING", "invalid"),
        ("LLM_SHOW_REASONING", "наверное"),
        ("LLM_MAX_CONCURRENT_GENERATIONS", "0"),
        ("MAX_HISTORY_EXCHANGES", "invalid"),
        ("MAX_STORED_EXCHANGES", "0"),
        ("LOG_LEVEL", "verbose"),
        ("LLM_BASE_URL", "127.0.0.1:8080/v1"),
        ("LLM_BASE_URL", "http://127.0.0.1:9/v 1"),
        ("TRANSCRIPTION_BASE_URL", "127.0.0.1:8000"),
        ("DOCUMENT_BASE_URL", "ftp://docs.lan"),
        ("AUDIODOC_URL", "audiodoc.lan:8000"),
        ("TRANSCRIPTION_TIMEOUT", "invalid"),
        ("DOCUMENT_TIMEOUT", "invalid"),
        ("AUDIODOC_AUDIO_TIMEOUT", "invalid"),
        ("AUDIODOC_DOCUMENT_TIMEOUT", "invalid"),
    ],
)
def test_load_settings_rejects_each_invalid_setting(name: str, value: str) -> None:
    with pytest.raises(ConfigError) as error:
        load_settings({"SUPERVISOR_ID": "1", name: value})

    named = any(name in message for message in error.value.errors)
    assert named, f"no error names {name}"


def test_load_settings_reports_one_error_per_invalid_setting() -> None:
    environ = _invalid_environ()

    with pytest.raises(ConfigError) as error:
        load_settings(environ)

    assert len(error.value.errors) == len(environ), "the error count is wrong"


@pytest.mark.parametrize("name", list(_invalid_environ()))
def test_load_settings_names_each_invalid_setting(name: str) -> None:
    environ = _invalid_environ()

    with pytest.raises(ConfigError) as error:
        load_settings(environ)

    assert name in str(error.value), f"the combined error does not name {name}"


def test_blank_system_prompt_path_keeps_the_built_in_prompt() -> None:
    environ = {"SUPERVISOR_ID": "5", "SYSTEM_PROMPT_PATH": " \t "}
    settings = load_settings(environ)
    expected_prompt = load_default_system_prompt()
    assert expected_prompt == settings.DEFAULT_SYSTEM_PROMPT, "the prompt changed"


def test_missing_system_prompt_path_keeps_the_built_in_prompt() -> None:
    environ = {"SUPERVISOR_ID": "7"}
    settings = load_settings(environ)
    expected_prompt = load_default_system_prompt()
    assert expected_prompt == settings.DEFAULT_SYSTEM_PROMPT, "the prompt changed"


def test_system_prompt_path_resolves_against_the_home(tmp_path: Path) -> None:
    prompt_file = tmp_path / "prompts" / "systemPrompt.md"
    prompt_file.parent.mkdir()
    prompt_file.write_text("\n  Свой системный промпт  \n", encoding="utf-8")

    settings = load_settings(
        {
            "SUPERVISOR_ID": "1",
            "BOT_OBORMOT_HOME": str(tmp_path),
            "SYSTEM_PROMPT_PATH": " prompts/systemPrompt.md ",
        }
    )

    expected_prompt = "Свой системный промпт"
    assert expected_prompt == settings.DEFAULT_SYSTEM_PROMPT, (
        "the path was not resolved"
    )


def test_system_prompt_path_replaces_the_default_prompt(tmp_path: Path) -> None:
    prompt_file = tmp_path / "custom-prompt.md"
    prompt_file.write_text("\n\t Другой промпт для бота \n", encoding="utf-8")

    settings = load_settings(
        {
            "SUPERVISOR_ID": "3",
            "BOT_OBORMOT_HOME": str(tmp_path),
            "SYSTEM_PROMPT_PATH": "custom-prompt.md",
        }
    )

    expected_prompt = "Другой промпт для бота"
    assert expected_prompt == settings.DEFAULT_SYSTEM_PROMPT, "the prompt was not read"


def test_system_prompt_file_is_not_limited_like_personal_prompts(
    tmp_path: Path,
) -> None:
    prompt_file = tmp_path / "long.md"
    prompt_file.write_text("а" * 10000, encoding="utf-8")

    settings = load_settings(
        {"SUPERVISOR_ID": "1", "SYSTEM_PROMPT_PATH": str(prompt_file)}
    )

    expected_count = 10000
    actual_count = len(settings.DEFAULT_SYSTEM_PROMPT)
    assert expected_count == actual_count, "the system prompt was truncated"


@pytest.mark.parametrize(
    "content",
    [None, b"", b"  \n\t", b"\xff\xfe\x00"],
    ids=["missing", "empty", "blank", "not-utf8"],
)
def test_system_prompt_path_rejects_unusable_files(
    tmp_path: Path, content: bytes | None
) -> None:
    prompt_file = tmp_path / "systemPrompt.md"
    _write_prompt(prompt_file, content)

    with pytest.raises(ConfigError) as error:
        load_settings({"SUPERVISOR_ID": "1", "SYSTEM_PROMPT_PATH": str(prompt_file)})

    setting_name = "SYSTEM_PROMPT_PATH"
    mentions = [m for m in error.value.errors if setting_name in m]
    expected_empty: list[str] = []
    assert mentions != expected_empty, "no error names the setting"


@pytest.mark.parametrize(
    "content",
    [None, b"", b" \r\n ", b"\xc3\x28\xa0"],
    ids=["missing", "empty", "blank", "not-utf8"],
)
def test_system_prompt_error_names_the_unusable_file(
    tmp_path: Path, content: bytes | None
) -> None:
    prompt_file = tmp_path / "broken-prompt.md"
    _write_prompt(prompt_file, content)

    with pytest.raises(ConfigError) as error:
        load_settings({"SUPERVISOR_ID": "2", "SYSTEM_PROMPT_PATH": str(prompt_file)})

    assert str(prompt_file) in error.value.errors[0], "the error does not name the file"
