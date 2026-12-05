# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Client for the document backend API."""

import logging
from http import HTTPStatus
from pathlib import Path

import aiohttp

from bot_obormot.common.text import log_safe
from bot_obormot.common.validation import MAX_INPUT_TEXT_LENGTH
from bot_obormot.errors import (
    DocumentAPIError,
    DocumentResponseError,
    DocumentTimeoutError,
    DocumentUnavailableError,
)
from bot_obormot.services.backend_http import (
    bearer_headers,
    endpoint_url,
    file_form,
    post_form,
    require_base_url,
)
from bot_obormot.services.documents.response import (
    DocumentResponse,
    validate_document_response,
)
from bot_obormot.settings import Settings, get_settings

logger = logging.getLogger(__name__)


# Reserve room for the longest Telegram Premium caption, the file name and the label.
MAX_CAPTION_LENGTH = 4096
MAX_DOCUMENT_NAME_LENGTH = 100
DOCUMENT_LABEL_RESERVE = 64
MAX_DOCUMENT_TEXT_LENGTH = (
    MAX_INPUT_TEXT_LENGTH
    - MAX_CAPTION_LENGTH
    - MAX_DOCUMENT_NAME_LENGTH
    - DOCUMENT_LABEL_RESERVE
)


async def _post_document(
    url: str,
    form: aiohttp.FormData,
    client_timeout: aiohttp.ClientTimeout,
    headers: dict[str, str],
) -> object:
    """Post the document form and return the decoded JSON response."""
    response = await post_form(url, form, client_timeout, headers)
    if response.status != HTTPStatus.OK:
        raise DocumentAPIError(response.status, response.detail)

    if response.body is None:
        msg = "Document backend response is too large"
        raise DocumentResponseError(msg)

    try:
        return response.json()
    except ValueError as error:
        msg = "Document backend returned invalid JSON"
        raise DocumentResponseError(msg) from error


async def process_document(
    document_data: bytes,
    filename: str,
    *,
    settings: Settings | None = None,
) -> DocumentResponse:
    """Send a document to the document backend and return the result."""
    settings = get_settings() if settings is None else settings
    base_url = require_base_url(
        settings.DOCUMENT_BASE_URL,
        "DOCUMENT_BASE_URL",
        DocumentUnavailableError,
    )

    filename = Path(filename or "document").name
    # The name is copied into a multipart header as well as the log.
    # Escape control characters before aiohttp constructs Content-Disposition.
    safe_filename = log_safe(filename, limit=255)

    form = file_form(document_data, safe_filename)
    form.add_field("max_characters", str(MAX_DOCUMENT_TEXT_LENGTH))

    timeout = aiohttp.ClientTimeout(total=settings.DOCUMENT_TIMEOUT)
    headers = bearer_headers(settings.DOCUMENT_API_KEY)

    logger.info(
        "Sending document: filename=%s, size=%s",
        safe_filename,
        len(document_data),
    )

    try:
        raw_result = await _post_document(
            endpoint_url(base_url, "process-document"),
            form,
            timeout,
            headers,
        )

    except TimeoutError as error:
        msg = "Document processing timed out"
        raise DocumentTimeoutError(msg) from error

    except aiohttp.ClientError as error:
        msg = f"Document backend connection error: {error}"
        raise DocumentUnavailableError(msg) from error

    result = validate_document_response(raw_result)

    logger.info(
        "Document processed: filename=%s, format=%s, characters=%s",
        safe_filename,
        result["format"],
        result["characters"],
    )
    return result
