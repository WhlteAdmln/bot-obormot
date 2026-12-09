# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for collecting the doctor checks in display order."""

from pathlib import Path

import pytest

from bot_obormot import doctor
from bot_obormot.doctor import probes
from tests.support.settings import make_environ
from tests.support.status_probe import FakeStatusProbe


def test_collect_runs_every_check_in_order(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 200)
    monkeypatch.chdir(tmp_path)
    expected_names = [
        "Python",
        "Environment file",
        "Settings",
        "Telegram token",
        "ffmpeg",
        "Animated stickers",
        "Database",
        "Telegram Bot API server",
        "LLM server",
        "LLM context size",
        "Transcription backend",
        "Document backend",
    ]
    checks = doctor.collect_doctor_checks(make_environ(tmp_path), offline=True)
    names = [check.name for check in checks]
    assert names == expected_names, "the checks differ from the expected order"


def test_collect_reports_no_failure_for_a_valid_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 200)
    monkeypatch.chdir(tmp_path)
    failed_status = "FAIL"
    expected_empty: list[doctor.DiagnosticCheck] = []
    checks = doctor.collect_doctor_checks(make_environ(tmp_path), offline=True)
    failed = [check for check in checks if check.status == failed_status]
    assert failed == expected_empty, "a valid environment produced failures"


def test_collect_checks_the_given_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    missing = tmp_path / "ghost-prod.env"
    checks = doctor.collect_doctor_checks(
        make_environ(tmp_path), offline=True, env_file=missing
    )
    failed_status = "FAIL"
    messages = [check.message for check in checks if check.status == failed_status]
    assert any(str(missing) in message for message in messages), (
        "the given env file was not checked"
    )


def test_collect_makes_no_request_offline(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    probe = FakeStatusProbe(200)
    monkeypatch.setattr(probes, "fetch_status", probe)
    environ = make_environ(
        tmp_path,
        TRANSCRIPTION_BASE_URL="http://audio.test:8000",
        DOCUMENT_BASE_URL="http://documents.test:8001",
    )
    expected_empty: list[str] = []
    doctor.collect_doctor_checks(environ, offline=True)
    assert probe.urls == expected_empty, "the offline run made a request"


def test_collect_fails_the_settings_check_for_invalid_settings(tmp_path: Path) -> None:
    supervisor_id = "4O2-ЧЕТЫРЕ"
    environ = make_environ(tmp_path, SUPERVISOR_ID=supervisor_id)
    expected_status = "FAIL"
    checks = doctor.collect_doctor_checks(environ, offline=True)
    by_name = {check.name: check for check in checks}
    assert by_name["Settings"].status == expected_status, "bad settings passed"


@pytest.mark.parametrize(
    "name",
    [
        "Database",
        "Telegram Bot API server",
        "LLM server",
        "LLM context size",
        "Transcription backend",
        "Document backend",
    ],
)
def test_collect_warns_on_dependent_checks_for_invalid_settings(
    tmp_path: Path, name: str
) -> None:
    environ = make_environ(tmp_path, SUPERVISOR_ID="-")
    expected_status = "WARN"
    checks = doctor.collect_doctor_checks(environ, offline=True)
    by_name = {check.name: check for check in checks}
    assert by_name[name].status == expected_status, f"{name} was not skipped"


@pytest.mark.parametrize(
    "name",
    [
        "Database",
        "Telegram Bot API server",
        "LLM server",
        "LLM context size",
        "Transcription backend",
        "Document backend",
    ],
)
def test_collect_explains_skipped_checks_for_invalid_settings(
    tmp_path: Path, name: str
) -> None:
    environ = make_environ(tmp_path, SUPERVISOR_ID="12.5x")
    invalid_note = "invalid"
    checks = doctor.collect_doctor_checks(environ, offline=True)
    by_name = {check.name: check for check in checks}
    assert invalid_note in by_name[name].message, f"{name} does not explain the skip"
