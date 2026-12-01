# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for documents response."""

import pytest

from bot_obormot.errors import DocumentAPIError
from bot_obormot.services.documents.response import validate_document_response


def _failure(payload: object) -> tuple[int, str]:
    try:
        validate_document_response(payload)
    except DocumentAPIError as error:
        return error.status, error.detail
    return 0, ""


@pytest.mark.parametrize(
    "payload",
    [
        {"text": "Текст", "format": "pdf", "characters": 5, "truncated": False},
        {"text": "", "format": "docx", "characters": 0},
        {"text": "Ш", "format": "txt", "characters": 1, "truncated": True, "pages": 3},
    ],
    ids=["full", "without-truncated-flag", "extra-field"],
)
def test_returns_a_valid_payload_without_copying(payload: dict[str, object]) -> None:
    assert validate_document_response(payload) is payload, "the payload was copied"


@pytest.mark.parametrize(
    ("payload", "detail"),
    [
        ([], "Invalid response from document backend"),
        ("<html>502 Bad Gateway</html>", "Invalid response from document backend"),
        (None, "Invalid response from document backend"),
        ({"format": "pdf", "characters": 1}, "Document backend returned invalid text"),
        (
            {"text": ["Список"], "format": "pdf", "characters": 1},
            "Document backend returned invalid text",
        ),
        ({"text": "Ü", "characters": 1}, "Document backend returned invalid format"),
        (
            {"text": "数", "format": 7, "characters": 1},
            "Document backend returned invalid format",
        ),
        (
            {"text": "Ёж", "format": "pdf"},
            "Document backend returned invalid character count",
        ),
        (
            {"text": " ☂ ", "format": "pdf", "characters": "1"},
            "Document backend returned invalid character count",
        ),
        (
            {"text": "ʃ", "format": "pdf", "characters": True},
            "Document backend returned invalid character count",
        ),
        (
            {"text": "Ǆ", "format": "pdf", "characters": -7},
            "Document backend returned invalid character count",
        ),
        (
            {"text": "ꙮ", "format": "pdf", "characters": 1, "truncated": "false"},
            "Document backend returned invalid truncated flag",
        ),
        (
            {"text": "	☃", "format": "pdf", "characters": 1, "truncated": None},
            "Document backend returned invalid truncated flag",
        ),
        (
            {"text": "ﬀ", "format": "pdf", "characters": 1, "truncated": 0},
            "Document backend returned invalid truncated flag",
        ),
    ],
    ids=[
        "list",
        "html",
        "null",
        "missing-text",
        "list-text",
        "missing-format",
        "numeric-format",
        "missing-count",
        "string-count",
        "boolean-count",
        "negative-count",
        "string-flag",
        "null-flag",
        "integer-flag",
    ],
)
def test_rejects_a_malformed_payload_as_bad_gateway(
    payload: object, detail: str
) -> None:
    expected = (502, detail)
    assert _failure(payload) == expected, "a malformed payload must be rejected"
