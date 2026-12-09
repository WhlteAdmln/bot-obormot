# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the HTTP probe of doctor."""

from http import HTTPStatus

import pytest

from bot_obormot.doctor import probes
from tests.support.status_server import StatusServer


def test_fetch_status_rejects_other_schemes() -> None:
    expected = "Only http and https URLs are supported."
    with pytest.raises(ValueError, match="https") as caught:
        probes.fetch_status("file:///etc/passwd", {}, 1.0)
    assert str(caught.value) == expected, "a file URL was not rejected"


def test_fetch_status_returns_the_code_of_a_success() -> None:
    expected_code = HTTPStatus.NO_CONTENT
    with StatusServer(HTTPStatus.NO_CONTENT) as server:
        code = probes.fetch_status(f"{server.url}/health", {}, 2.5)
    assert code == expected_code, "the success code was not returned"


def test_fetch_status_returns_the_code_of_an_http_error() -> None:
    expected_code = HTTPStatus.UNAUTHORIZED
    with StatusServer(HTTPStatus.UNAUTHORIZED) as server:
        code = probes.fetch_status(f"{server.url}/models", {}, 2.5)
    assert code == expected_code, "the HTTP error code was not returned"


def test_fetch_status_returns_the_code_of_a_redirect() -> None:
    expected_code = HTTPStatus.FOUND
    with (
        StatusServer(HTTPStatus.OK) as target,
        StatusServer(HTTPStatus.FOUND, f"{target.url}/v2/models") as server,
    ):
        code = probes.fetch_status(f"{server.url}/v1/models", {}, 1.5)
    assert code == expected_code, "the redirect status was not reported"


def test_fetch_status_does_not_follow_a_redirect() -> None:
    headers = {"Authorization": "Bearer sk-73-redirect-probe"}
    expected_empty: list[str] = []
    with (
        StatusServer(HTTPStatus.OK) as target,
        StatusServer(HTTPStatus.TEMPORARY_REDIRECT, f"{target.url}/x") as server,
    ):
        probes.fetch_status(f"{server.url}/api/models", headers, 1.5)
    assert target.paths == expected_empty, "the API key reached the redirect host"


def test_fetch_status_raises_os_error_when_unreachable() -> None:
    with StatusServer(HTTPStatus.OK) as server:
        url = f"{server.url}/health"
    expected = "refused"
    with pytest.raises(OSError, match=expected) as caught:
        probes.fetch_status(url, {}, 0.75)
    assert expected in str(caught.value), "the unreachable reason was not kept"


def test_fetch_json_returns_the_decoded_body() -> None:
    body = b'{"n_ctx": 40960, "name": "llama"}'
    expected = {"n_ctx": 40960, "name": "llama"}
    with StatusServer(HTTPStatus.OK, body=body) as server:
        data = probes.fetch_json(f"{server.url}/props", {}, 2.5)
    assert data == expected, "the JSON body was not decoded"


def test_fetch_json_returns_none_for_an_http_error() -> None:
    body = b'{"error": {"message": "model is not loaded"}}'
    with StatusServer(HTTPStatus.BAD_REQUEST, body=body) as server:
        data = probes.fetch_json(f"{server.url}/props?model=x", {}, 2.5)
    assert data is None, "the body of an HTTP error was used"


def test_fetch_json_returns_none_for_a_body_that_is_not_json() -> None:
    body = b"<html>llm proxy</html>"
    with StatusServer(HTTPStatus.OK, body=body) as server:
        data = probes.fetch_json(f"{server.url}/v1/models", {}, 2.5)
    assert data is None, "a body that is not JSON was returned"


def test_fetch_json_does_not_follow_a_redirect() -> None:
    headers = {"Authorization": "Bearer sk-91-json-probe"}
    expected_empty: list[str] = []
    with (
        StatusServer(HTTPStatus.OK, body=b"{}") as target,
        StatusServer(HTTPStatus.FOUND, f"{target.url}/props") as server,
    ):
        probes.fetch_json(f"{server.url}/props", headers, 1.5)
    assert target.paths == expected_empty, "the API key reached the redirect host"


def test_fetch_json_raises_os_error_when_unreachable() -> None:
    with StatusServer(HTTPStatus.OK) as server:
        url = f"{server.url}/props"
    expected = "refused"
    with pytest.raises(OSError, match=expected) as caught:
        probes.fetch_json(url, {}, 0.75)
    assert expected in str(caught.value), "the unreachable reason was not kept"


def test_fetch_json_rejects_other_schemes() -> None:
    expected = "Only http and https URLs are supported."
    with pytest.raises(ValueError, match="https") as caught:
        probes.fetch_json("ftp://llm.test/props", {}, 1.0)
    assert str(caught.value) == expected, "an ftp URL was not rejected"
