# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""HTTP probes of the diagnostics that never follow redirects or show credentials."""

import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from urllib.parse import urlsplit

from bot_obormot.doctor.result import CheckStatus, DiagnosticCheck

HTTP_TIMEOUT_SECONDS = 3.0
HTTP_OK_LIMIT = 400
MISSING_ENDPOINT_CODES = frozenset({404, 405})


def _require_http(scheme: str) -> None:
    """Raise ValueError unless the URL scheme is http or https."""
    if scheme not in {"http", "https"}:
        message = "Only http and https URLs are supported."
        raise ValueError(message)


def display_url(url: str) -> str:
    """Return scheme, host and port only, so credentials never reach the output.

    Raise ValueError for a URL that is not http or https or has an invalid port.
    """
    parts = urlsplit(url)
    _require_http(parts.scheme)
    port = f":{parts.port}" if parts.port else ""
    return f"{parts.scheme}://{parts.hostname}{port}"


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, so the request headers never reach another URL."""

    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        """Return no new request; urllib then raises the redirect as HTTPError."""


def _open_status(request: urllib.request.Request, timeout: float) -> int:
    """Open the request without following redirects and return its HTTP status."""
    opener = urllib.request.build_opener(_NoRedirectHandler)
    with opener.open(request, timeout=timeout) as response:
        return int(response.status)


def _open_json(request: urllib.request.Request, timeout: float) -> object:
    """Open the request without following redirects and decode its JSON body."""
    opener = urllib.request.build_opener(_NoRedirectHandler)
    with opener.open(request, timeout=timeout) as response:
        return json.loads(response.read())


def _get_request(url: str, headers: Mapping[str, str]) -> urllib.request.Request:
    """Build a GET request; raise ValueError unless the URL is http or https."""
    _require_http(urlsplit(url).scheme)
    return urllib.request.Request(  # noqa: S310 - scheme checked above.
        url, headers=dict(headers), method="GET"
    )


def fetch_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
    """Return the HTTP status of a GET request; raise OSError when unreachable."""
    request = _get_request(url, headers)
    try:
        return _open_status(request, timeout)
    except urllib.error.HTTPError as error:
        error.close()
        return int(error.code)
    except urllib.error.URLError as error:
        message = str(error.reason)
        raise OSError(message) from error


def fetch_json(url: str, headers: Mapping[str, str], timeout: float) -> object:
    """Return the JSON body of a successful GET request; raise OSError when unreachable.

    An HTTP error or a body that is not JSON gives None.
    """
    request = _get_request(url, headers)
    try:
        return _open_json(request, timeout)
    except urllib.error.HTTPError as error:
        error.close()
        return None
    except urllib.error.URLError as error:
        message = str(error.reason)
        raise OSError(message) from error
    except ValueError:
        return None


def status_check(
    name: str,
    shown: str,
    status: int,
    *,
    failure: CheckStatus,
    missing: CheckStatus,
) -> DiagnosticCheck:
    """Map the HTTP status of one probe to the result of its check."""
    if status in MISSING_ENDPOINT_CODES:
        return DiagnosticCheck(
            name,
            missing,
            f"{shown} returned HTTP {status}; the optional endpoint is missing.",
        )
    if status >= HTTP_OK_LIMIT:
        return DiagnosticCheck(name, failure, f"{shown} returned HTTP {status}.")
    return DiagnosticCheck(name, "OK", f"{shown} is reachable (HTTP {status}).")
