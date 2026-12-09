# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the local installation checks of doctor."""

import sys
from pathlib import Path

import pytest

from bot_obormot.doctor import installation
from bot_obormot.settings import Settings
from tests.support.settings import make_environ


def test_check_python_version_passes_on_the_running_interpreter() -> None:
    expected_status = "OK"
    result = installation.check_python_version()
    assert result.status == expected_status, "the running interpreter was rejected"


def test_check_python_version_fails_below_3_11(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "version_info", (3, 10, 14, "final", 0))
    expected_status = "FAIL"
    result = installation.check_python_version()
    assert result.status == expected_status, "Python 3.10 was accepted"


def test_check_python_version_names_the_minimum_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "version_info", (3, 9, 7, "candidate", 2))
    minimum_version = "3.11"
    result = installation.check_python_version()
    assert minimum_version in result.message, "the minimum version is not named"


def _statuses(environ: dict[str, str], env_file: Path | None = None) -> list[str]:
    """Return the statuses of the environment file checks."""
    return [check.status for check in installation.check_env_files(environ, env_file)]


def test_check_env_files_accepts_private_permissions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    env_path = tmp_path / ".env"
    env_path.write_text("LOG_ÉTAPE=debug\n", encoding="utf-8")
    env_path.chmod(0o600)
    expected = ["OK"]
    actual = _statuses(make_environ(tmp_path))
    assert actual == expected, "a private .env file was not accepted"


def test_check_env_files_warns_when_the_file_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    expected = ["WARN"]
    actual = _statuses(make_environ(tmp_path))
    assert actual == expected, "a missing .env file gave no warning"


def test_check_env_files_mentions_the_process_environment_when_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    environment_source = "process environment"
    result = installation.check_env_files(make_environ(tmp_path))
    assert environment_source in result[0].message, "the fallback source is not named"


def test_check_env_files_warns_when_others_can_read_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    env_path = tmp_path / ".env"
    env_path.write_text("Z_9=\t~\n", encoding="utf-8")
    env_path.chmod(0o644)
    expected = ["WARN"]
    actual = _statuses(make_environ(tmp_path))
    assert actual == expected, "an open .env file gave no warning"


def test_check_env_files_suggests_chmod_for_open_permissions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    env_path = tmp_path / ".env"
    env_path.write_text("ÆØÅ=1\n", encoding="utf-8")
    env_path.chmod(0o604)
    permission_hint = "chmod 600"
    result = installation.check_env_files(make_environ(tmp_path))
    assert permission_hint in result[0].message, "the permission fix is not suggested"


def test_check_env_files_fails_for_a_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").mkdir()
    expected = ["FAIL"]
    actual = _statuses(make_environ(tmp_path))
    assert actual == expected, "a .env directory was not rejected"


def test_check_env_files_fails_for_an_unreadable_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    env_path = tmp_path / ".env"
    env_path.write_text("SECRET_ZÜ=x\n", encoding="utf-8")
    env_path.chmod(0o000)
    expected = ["FAIL"]
    actual = _statuses(make_environ(tmp_path))
    assert actual == expected, "an unreadable .env file was not rejected"


def test_check_env_files_shows_the_real_private_mode(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    env_path = tmp_path / ".env"
    env_path.write_text("READ_ONLY_Ж=1\n", encoding="utf-8")
    env_path.chmod(0o400)
    shown_mode = "(mode 400)"
    result = installation.check_env_files(make_environ(tmp_path))
    assert shown_mode in result[0].message, "the private mode is shown wrongly"


def test_check_env_files_accepts_a_symlink_to_a_private_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    target = tmp_path / "secrets" / "bot.env"
    target.parent.mkdir()
    target.write_text("LINKED_ß=3\n", encoding="utf-8")
    target.chmod(0o600)
    (tmp_path / ".env").symlink_to(target)
    expected = ["OK"]
    actual = _statuses(make_environ(tmp_path))
    assert actual == expected, "a symlinked private .env file was not accepted"


def test_check_env_files_checks_the_working_directory_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    (home / ".env").write_text("A_1=1\n", encoding="utf-8")
    (home / ".env").chmod(0o600)
    cwd = tmp_path / "work"
    cwd.mkdir()
    (cwd / ".env").write_text("B_2=2\n", encoding="utf-8")
    (cwd / ".env").chmod(0o640)
    monkeypatch.chdir(cwd)
    expected = ["OK", "WARN"]
    actual = _statuses(make_environ(home))
    assert actual == expected, "the working directory .env file was not checked"


def test_check_env_files_fails_for_a_missing_explicit_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    missing = tmp_path / "prdo.env"
    expected = ["FAIL"]
    actual = _statuses(make_environ(tmp_path), missing)
    assert actual == expected, "a missing --env-file was not rejected"


def test_check_env_files_checks_the_explicit_file_first(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    explicit = tmp_path / "stage.env"
    explicit.write_text("C_3=3\n", encoding="utf-8")
    explicit.chmod(0o600)
    result = installation.check_env_files(make_environ(tmp_path), explicit)
    assert str(explicit) in result[0].message, "the explicit file was not checked"


def test_check_settings_accepts_a_valid_environment(tmp_path: Path) -> None:
    expected_status = "OK"
    result, _settings = installation.check_settings(make_environ(tmp_path))
    assert result.status == expected_status, "a valid environment was rejected"


def test_check_settings_returns_settings_for_a_valid_environment(
    tmp_path: Path,
) -> None:
    _result, settings = installation.check_settings(make_environ(tmp_path))
    assert settings is not None, "no settings were returned for a valid environment"


def test_check_settings_fails_for_invalid_fields(tmp_path: Path) -> None:
    environ = make_environ(tmp_path, SUPERVISOR_ID="сорок два", LLM_TIMEOUT="-0.5")
    expected_status = "FAIL"
    result, _settings = installation.check_settings(environ)
    assert result.status == expected_status, "invalid settings were accepted"


def test_check_settings_returns_no_settings_for_invalid_fields(tmp_path: Path) -> None:
    environ = make_environ(tmp_path, SUPERVISOR_ID="0x2A", LLM_TIMEOUT="0")
    _result, settings = installation.check_settings(environ)
    assert settings is None, "settings were returned for an invalid environment"


@pytest.mark.parametrize("field", ["SUPERVISOR_ID", "LLM_TIMEOUT"])
def test_check_settings_names_every_invalid_field(tmp_path: Path, field: str) -> None:
    environ = make_environ(tmp_path, SUPERVISOR_ID="4 2", LLM_TIMEOUT="0")
    result, _settings = installation.check_settings(environ)
    assert field in result.message, f"the invalid field {field} is not named"


def test_check_settings_hides_invalid_values(tmp_path: Path) -> None:
    leaked_value = "s3cr3t-Wert-ß"
    environ = make_environ(tmp_path, SUPERVISOR_ID=leaked_value, LLM_TIMEOUT="0")
    result, _settings = installation.check_settings(environ)
    assert leaked_value not in result.message, "an invalid value leaked into the report"


@pytest.mark.parametrize(
    ("token", "status"),
    [
        ("123456789:" + "A" * 35, "OK"),
        ("", "FAIL"),
        ("YOUR_TELEGRAM_BOT_TOKEN", "FAIL"),
        ("not-a-token", "FAIL"),
    ],
)
def test_check_bot_token_validates_the_format(token: str, status: str) -> None:
    result = installation.check_bot_token({"BOT_TOKEN": token})
    assert result.status == status, "the token format was judged wrongly"


@pytest.mark.parametrize(
    "token",
    ["123456789:" + "A" * 35, "YOUR_TELEGRAM_BOT_TOKEN", "not-a-token"],
)
def test_check_bot_token_does_not_echo_the_token(token: str) -> None:
    result = installation.check_bot_token({"BOT_TOKEN": token})
    assert token not in result.message, "the token was echoed in the report"


def test_check_ffmpeg_passes_when_both_programs_exist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(installation.shutil, "which", lambda name: f"/opt/ff/{name}")
    expected_status = "OK"
    result = installation.check_ffmpeg()
    assert result.status == expected_status, "present programs were not accepted"


def test_check_ffmpeg_warns_about_a_missing_program(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(installation.shutil, "which", lambda _name: None)
    expected_status = "WARN"
    result = installation.check_ffmpeg()
    assert result.status == expected_status, "missing programs gave no warning"


def test_check_ffmpeg_names_the_missing_program(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing_program = "ffprobe"

    def which(name: str) -> str | None:
        return None if name == missing_program else "/usr/local/bin/ffmpeg"

    monkeypatch.setattr(installation.shutil, "which", which)
    result = installation.check_ffmpeg()
    assert missing_program in result.message, "the missing program is not named"


def test_check_ffmpeg_does_not_list_a_present_program(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing_program = "ffprobe"

    def which(name: str) -> str | None:
        return None if name == missing_program else "/snap/bin/ffmpeg"

    monkeypatch.setattr(installation.shutil, "which", which)
    present_program = "ffmpeg,"
    result = installation.check_ffmpeg()
    assert present_program not in result.message, "a present program is listed"


def test_check_ffmpeg_says_that_video_stickers_use_only_their_thumbnail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(installation.shutil, "which", lambda _name: None)
    fallback = "video stickers use only their thumbnail"
    result = installation.check_ffmpeg()
    assert fallback in result.message, "the thumbnail fallback is not mentioned"


def test_check_tgs_support_passes_with_the_extra(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(installation, "tgs_support_available", lambda: True)
    expected_status = "OK"
    result = installation.check_tgs_support()
    assert result.status == expected_status, "the installed extra was not accepted"


def test_check_tgs_support_warns_without_the_extra(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(installation, "tgs_support_available", lambda: False)
    expected_status = "WARN"
    result = installation.check_tgs_support()
    assert result.status == expected_status, "the missing extra gave no warning"


def test_check_tgs_support_names_the_extra_to_install(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(installation, "tgs_support_available", lambda: False)
    install_extra = "bot-obormot[tgs]"
    result = installation.check_tgs_support()
    assert install_extra in result.message, "the extra to install is not named"


def test_check_tgs_support_says_that_only_the_thumbnail_is_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(installation, "tgs_support_available", lambda: False)
    fallback = "only their thumbnail"
    result = installation.check_tgs_support()
    assert fallback in result.message, "the thumbnail fallback is not mentioned"


def test_check_database_path_accepts_a_new_nested_path(tmp_path: Path) -> None:
    settings = Settings(DATABASE_PATH=str(tmp_path / "новая" / "data" / "bot.db"))
    expected_status = "OK"
    result = installation.check_database_path(settings)
    assert result.status == expected_status, "a creatable path was rejected"


def test_check_database_path_accepts_an_existing_file(tmp_path: Path) -> None:
    existing = tmp_path / "obormot 2.sqlite3"
    existing.write_text("", encoding="utf-8")
    settings = Settings(DATABASE_PATH=str(existing))
    expected_status = "OK"
    result = installation.check_database_path(settings)
    assert result.status == expected_status, "an existing database file was rejected"


def test_check_database_path_fails_without_write_access(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = Settings(DATABASE_PATH=str(tmp_path / "ro" / "x.db"))
    monkeypatch.setattr(installation.os, "access", lambda _path, _mode: False)
    expected_status = "FAIL"
    result = installation.check_database_path(settings)
    assert result.status == expected_status, "a read-only location was accepted"


def test_check_database_path_names_the_setting_without_write_access(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = Settings(DATABASE_PATH=str(tmp_path / "Ünïcode" / "bot.db"))
    monkeypatch.setattr(installation.os, "access", lambda _path, _mode: False)
    setting_name = "DATABASE_PATH"
    result = installation.check_database_path(settings)
    assert setting_name in result.message, "the setting to fix is not named"


def test_check_database_path_fails_for_a_read_only_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    directory = tmp_path / "данные-7"
    directory.mkdir()
    existing = directory / "bot.sqlite3"
    existing.write_text("", encoding="utf-8")
    settings = Settings(DATABASE_PATH=str(existing))
    monkeypatch.setattr(
        installation.os, "access", lambda path, _mode: path != directory
    )
    expected_status = "FAIL"
    result = installation.check_database_path(settings)
    assert result.status == expected_status, "a read-only database directory passed"


def test_check_database_path_names_the_read_only_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    directory = tmp_path / "wal dir"
    directory.mkdir()
    existing = directory / "obormot.db"
    existing.write_text("", encoding="utf-8")
    settings = Settings(DATABASE_PATH=str(existing))
    monkeypatch.setattr(
        installation.os, "access", lambda path, _mode: path != directory
    )
    expected = f"{directory} is not writable (DATABASE_PATH)."
    result = installation.check_database_path(settings)
    assert result.message == expected, "the read-only directory is not named"
