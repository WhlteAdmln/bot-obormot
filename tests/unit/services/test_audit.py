# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the audit log of administrative actions."""

import logging
from io import StringIO

import pytest

from bot_obormot.services.audit import audit


@pytest.mark.parametrize("level", [logging.WARNING, logging.ERROR, logging.CRITICAL])
def test_writes_the_record_when_the_root_level_is_above_info(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, level: int
) -> None:
    stream = StringIO()
    monkeypatch.setattr(
        logging.getLogger(), "handlers", [logging.StreamHandler(stream)]
    )
    caplog.set_level(level)
    audit("unban", 4829173, 7150236, "unblocked")
    expected = "AUDIT action=unban actor=4829173 target=7150236 result=unblocked"
    assert expected in stream.getvalue(), "the audit record is lost above INFO"
