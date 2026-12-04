# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the coverage report exclusions of the project."""

from pathlib import Path

from coverage import Coverage
from coverage.python import PythonParser


def _excluded(source: str) -> set[int]:
    config = Path(__file__).resolve().parents[3] / "pyproject.toml"
    lines = Coverage(config_file=str(config)).get_option("report:exclude_lines")
    parser = PythonParser(
        text=source,
        exclude="|".join(f"(?:{line})" for line in lines),
    )
    parser.parse_source()
    return parser.excluded


def test_keeps_function_with_ellipsis_in_signature_measured() -> None:
    source = (
        "def relay(fetch: Callable[..., Awaitable[bytes]]) -> int:\n    return 17\n"
    )
    expected_empty: set[int] = set()
    assert _excluded(source) == expected_empty, "function with ellipsis is excluded"


def test_excludes_stub_body() -> None:
    source = (
        "class Courier(Protocol):\n"
        "    def deliver(self, parcel: str) -> None:\n"
        "        ...\n"
    )
    stub_line = 3
    assert stub_line in _excluded(source), "stub body is not excluded"
