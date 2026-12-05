# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Validation of the document backend response structure."""

from typing import NotRequired, TypedDict, cast

from bot_obormot.errors import DocumentResponseError

_TRUNCATED_FIELD = "truncated"


class DocumentResponse(TypedDict):
    """Text extracted by the document backend and its metadata."""

    text: str
    format: str
    characters: int
    truncated: NotRequired[bool]


def validate_document_response(result: object) -> DocumentResponse:
    """Validate the document backend response structure without transforming data."""
    if not isinstance(result, dict):
        msg = "Invalid response from document backend"
        raise DocumentResponseError(msg)

    if not isinstance(result.get("text"), str):
        msg = "Document backend returned invalid text"
        raise DocumentResponseError(msg)

    if not isinstance(result.get("format"), str):
        msg = "Document backend returned invalid format"
        raise DocumentResponseError(msg)

    characters = result.get("characters")
    # bool is a subclass of int, so a JSON true would pass a bare int check.
    if (
        not isinstance(characters, int)
        or isinstance(characters, bool)
        or characters < 0
    ):
        msg = "Document backend returned invalid character count"
        raise DocumentResponseError(msg)

    # Older backends may omit this field; when present, it must be boolean.
    if _TRUNCATED_FIELD in result and not isinstance(result[_TRUNCATED_FIELD], bool):
        msg = "Document backend returned invalid truncated flag"
        raise DocumentResponseError(msg)

    return cast("DocumentResponse", result)
