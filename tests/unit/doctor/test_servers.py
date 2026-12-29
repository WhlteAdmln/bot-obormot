# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the server checks of doctor."""

from collections.abc import Mapping
from http import HTTPStatus

import pytest

from bot_obormot.doctor import probes, servers
from bot_obormot.settings import Settings
from tests.support.json_probe import FakeJsonProbe
from tests.support.status_server import StatusServer


def test_check_llm_server_passes_when_the_server_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 200)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1", LLM_API_KEY="k")
    expected_status = "OK"
    result = servers.check_llm_server(settings, offline=False)
    assert result.status == expected_status, "an answering server was rejected"


def test_check_llm_server_requests_the_models_with_the_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Mapping[str, str]]] = []

    def fake_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
        _ = timeout
        calls.append((url, headers))
        return 200

    monkeypatch.setattr(probes, "fetch_status", fake_status)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1", LLM_API_KEY="kЁy-7")
    expected_calls = [
        ("http://llm.test:8080/v1/models", {"Authorization": "Bearer kЁy-7"})
    ]
    servers.check_llm_server(settings, offline=False)
    assert calls == expected_calls, "the models endpoint was not requested correctly"


def test_check_llm_server_sends_no_authorization_for_the_placeholder_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[Mapping[str, str]] = []

    def fake_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
        _ = (url, timeout)
        calls.append(headers)
        return 200

    monkeypatch.setattr(probes, "fetch_status", fake_status)
    settings = Settings(
        LLM_BASE_URL="http://192.168.4.21:8000/v1", LLM_API_KEY="not-needed"
    )
    expected_calls: list[Mapping[str, str]] = [{}]
    servers.check_llm_server(settings, offline=False)
    assert calls == expected_calls, "the placeholder key was sent as a bearer token"


def test_check_llm_server_fails_for_an_error_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 503)
    settings = Settings(LLM_BASE_URL="https://llm.example:9443/v1")
    expected_status = "FAIL"
    result = servers.check_llm_server(settings, offline=False)
    assert result.status == expected_status, "an error status was accepted"


def test_check_llm_server_fails_when_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unreachable(*_args: object) -> int:
        message = "connection refused"
        raise OSError(message)

    monkeypatch.setattr(probes, "fetch_status", unreachable)
    settings = Settings(LLM_BASE_URL="http://10.0.0.7:11434/v1")
    expected_status = "FAIL"
    result = servers.check_llm_server(settings, offline=False)
    assert result.status == expected_status, "an unreachable server was accepted"


def test_check_llm_server_hides_the_api_key_when_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unreachable(*_args: object) -> int:
        message = "no route to host"
        raise OSError(message)

    monkeypatch.setattr(probes, "fetch_status", unreachable)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1", LLM_API_KEY="q-Ω")
    auth_scheme = "Bearer"
    result = servers.check_llm_server(settings, offline=False)
    assert auth_scheme not in result.message, "the auth header leaked into the report"


def test_check_llm_server_passes_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 500)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1")
    expected_status = "OK"
    result = servers.check_llm_server(settings, offline=True)
    assert result.status == expected_status, "the offline check did not pass"


def test_check_llm_server_reports_the_offline_skip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 500)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1")
    offline_note = "offline"
    result = servers.check_llm_server(settings, offline=True)
    assert offline_note in result.message, "the offline skip is not reported"


def test_check_llm_server_makes_no_request_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
        _ = headers, timeout
        calls.append(url)
        return 200

    monkeypatch.setattr(probes, "fetch_status", fake_status)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1")
    expected_empty: list[str] = []
    servers.check_llm_server(settings, offline=True)
    assert calls == expected_empty, "the offline check made a request"


def test_check_transcription_backend_passes_when_the_service_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 200)
    settings = Settings(TRANSCRIPTION_BASE_URL="http://audio.test:8000")
    expected_status = "OK"
    result = servers.check_transcription_backend(settings, offline=False)
    assert result.status == expected_status, "an answering service was rejected"


def test_check_transcription_backend_requests_the_health_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []

    def fake_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
        _ = headers, timeout
        seen.append(url)
        return 200

    monkeypatch.setattr(probes, "fetch_status", fake_status)
    settings = Settings(TRANSCRIPTION_BASE_URL="http://user:pw@audio.test:8000")
    expected_urls = ["http://user:pw@audio.test:8000/health"]
    servers.check_transcription_backend(settings, offline=False)
    assert seen == expected_urls, "the health endpoint was not requested"


def test_check_transcription_backend_hides_url_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 200)
    url_credential = "pässwort-31"
    settings = Settings(
        TRANSCRIPTION_BASE_URL=f"http://ivan:{url_credential}@audio.test:8000"
    )
    result = servers.check_transcription_backend(settings, offline=False)
    assert url_credential not in result.message, "a URL credential leaked"


def test_check_transcription_backend_warns_for_an_error_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 500)
    settings = Settings(TRANSCRIPTION_BASE_URL="https://audio.example:8443")
    expected_status = "WARN"
    result = servers.check_transcription_backend(settings, offline=False)
    assert result.status == expected_status, "an error status gave no warning"


def test_check_transcription_backend_passes_when_not_configured() -> None:
    expected_status = "OK"
    result = servers.check_transcription_backend(Settings(), offline=False)
    assert result.status == expected_status, "an unconfigured service was rejected"


def test_check_transcription_backend_passes_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 500)
    settings = Settings(TRANSCRIPTION_BASE_URL="http://192.168.1.50:8000")
    expected_status = "OK"
    result = servers.check_transcription_backend(settings, offline=True)
    assert result.status == expected_status, "the offline check did not pass"


def test_check_document_backend_requests_its_own_health_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []

    def fake_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
        _ = headers, timeout
        seen.append(url)
        return 204

    monkeypatch.setattr(probes, "fetch_status", fake_status)
    settings = Settings(
        TRANSCRIPTION_BASE_URL="http://asr.lan:9000",
        DOCUMENT_BASE_URL="https://docs.lan/engine",
    )
    expected_urls = ["https://docs.lan/engine/health"]
    servers.check_document_backend(settings, offline=False)
    assert seen == expected_urls, "the document backend URL was not checked"


def test_check_document_backend_warns_for_an_error_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 503)
    settings = Settings(DOCUMENT_BASE_URL="http://10.8.0.4:8100")
    expected_status = "WARN"
    result = servers.check_document_backend(settings, offline=False)
    assert result.status == expected_status, "an error status gave no warning"


def test_check_document_backend_reports_that_documents_are_disabled() -> None:
    settings = Settings(TRANSCRIPTION_BASE_URL="http://asr.lan:9000")
    expected = "Not configured; document processing is disabled."
    result = servers.check_document_backend(settings, offline=False)
    assert result.message == expected, "an empty document URL was not explained"


def test_check_document_backend_passes_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 500)
    settings = Settings(DOCUMENT_BASE_URL="http://172.16.0.9:8000")
    expected_status = "OK"
    result = servers.check_document_backend(settings, offline=True)
    assert result.status == expected_status, "the offline check did not pass"


def test_check_telegram_server_explains_the_cloud_bot_api() -> None:
    settings = Settings(BOT_TOKEN="314159265:" + "Pi-q" * 9)
    expected = "Not configured; the bot uses the cloud Bot API."
    result = servers.check_telegram_server(settings, offline=False)
    assert result.message == expected, "an empty server URL was not explained"


def test_check_telegram_server_requests_get_me_with_the_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
        _ = headers, timeout
        calls.append(url)
        return 200

    monkeypatch.setattr(probes, "fetch_status", fake_status)
    token = "271828182:" + "eUler_7" * 5
    settings = Settings(BOT_TOKEN=token, TELEGRAM_API_URL="http://bot-api.lan:8081")
    expected_calls = [f"http://bot-api.lan:8081/bot{token}/getMe"]
    servers.check_telegram_server(settings, offline=False)
    assert calls == expected_calls, "getMe was not requested through the server"


@pytest.mark.parametrize(
    ("status", "expected"), [(200, "OK"), (401, "FAIL"), (404, "FAIL"), (502, "FAIL")]
)
def test_check_telegram_server_judges_the_server_by_its_get_me_status(
    monkeypatch: pytest.MonkeyPatch, status: int, expected: str
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: status)
    settings = Settings(
        BOT_TOKEN="141421356:" + "Sqrt2-" * 6,
        TELEGRAM_API_URL="https://tg.example:8443",
    )
    result = servers.check_telegram_server(settings, offline=False)
    assert result.status == expected, f"HTTP {status} from getMe was misjudged"


def test_check_telegram_server_names_the_rejected_method(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 401)
    settings = Settings(
        BOT_TOKEN="173205080:" + "Sqrt3_" * 6, TELEGRAM_API_URL="http://bot-api:8081"
    )
    expected = "http://bot-api:8081 rejected getMe with HTTP 401."
    result = servers.check_telegram_server(settings, offline=False)
    assert result.message == expected, "the rejected getMe is not reported"


def test_check_telegram_server_fails_when_unreachable() -> None:
    with StatusServer(HTTPStatus.OK) as server:
        url = server.url
    settings = Settings(BOT_TOKEN="223606797:" + "Sqrt5-" * 6, TELEGRAM_API_URL=url)
    expected_status = "FAIL"
    result = servers.check_telegram_server(settings, offline=False)
    assert result.status == expected_status, "an unreachable server was accepted"


@pytest.mark.parametrize("status", [200, 401])
def test_check_telegram_server_hides_the_token(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: status)
    token = "264575131:" + "Sqrt7_" * 6
    settings = Settings(BOT_TOKEN=token, TELEGRAM_API_URL="http://bot-api.lan:8081")
    result = servers.check_telegram_server(settings, offline=False)
    assert token not in result.message, "the token leaked into the report"


def test_check_telegram_server_hides_the_token_when_unreachable() -> None:
    with StatusServer(HTTPStatus.OK) as server:
        url = server.url
    token = "282842712:" + "Sqrt8-" * 6
    settings = Settings(BOT_TOKEN=token, TELEGRAM_API_URL=url)
    result = servers.check_telegram_server(settings, offline=False)
    assert token not in result.message, "the token leaked into the report"


def test_check_telegram_server_fails_for_an_invalid_port() -> None:
    settings = Settings(
        BOT_TOKEN="300000000:" + "Port-z" * 6, TELEGRAM_API_URL="http://bot-api:99999"
    )
    expected_status = "FAIL"
    result = servers.check_telegram_server(settings, offline=False)
    assert result.status == expected_status, "an invalid port was accepted"


def test_check_telegram_server_fails_for_an_invalid_token() -> None:
    settings = Settings(
        BOT_TOKEN="123456:AAH-secret" + " token", TELEGRAM_API_URL="http://127.0.0.1:9"
    )
    expected_status = "FAIL"
    result = servers.check_telegram_server(settings, offline=False)
    assert result.status == expected_status, "an invalid token was not a failure"


def test_check_telegram_server_makes_no_request_for_an_invalid_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
        _ = headers, timeout
        calls.append(url)
        return 200

    monkeypatch.setattr(probes, "fetch_status", fake_status)
    settings = Settings(
        BOT_TOKEN="123456:AAH-secret" + " token", TELEGRAM_API_URL="http://127.0.0.1:9"
    )
    expected_empty: list[str] = []
    servers.check_telegram_server(settings, offline=False)
    assert calls == expected_empty, "an invalid token was placed in a request"


def test_check_telegram_server_hides_the_token_for_an_invalid_token() -> None:
    token = "123456:AAH-secret" + " token"
    settings = Settings(BOT_TOKEN=token, TELEGRAM_API_URL="http://127.0.0.1:9")
    result = servers.check_telegram_server(settings, offline=False)
    assert token not in result.message, "the token leaked into the report"


def test_check_telegram_server_passes_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 500)
    settings = Settings(
        BOT_TOKEN="111111111:" + "Off-ln" * 6, TELEGRAM_API_URL="http://bot-api:8081"
    )
    expected_status = "OK"
    result = servers.check_telegram_server(settings, offline=True)
    assert result.status == expected_status, "the offline check did not pass"


def test_check_telegram_server_makes_no_request_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_status(url: str, headers: Mapping[str, str], timeout: float) -> int:
        _ = headers, timeout
        calls.append(url)
        return 200

    monkeypatch.setattr(probes, "fetch_status", fake_status)
    settings = Settings(
        BOT_TOKEN="222222222:" + "No-net" * 6, TELEGRAM_API_URL="http://bot-api:8081"
    )
    expected_empty: list[str] = []
    servers.check_telegram_server(settings, offline=True)
    assert calls == expected_empty, "the offline check made a request"


@pytest.mark.parametrize(
    "url", ["http://llm.test:80800/v1", "http://llm.test:abc/v1", "localhost/v1"]
)
def test_check_llm_server_fails_for_an_invalid_url(url: str) -> None:
    settings = Settings(LLM_BASE_URL=url)
    expected_status = "FAIL"
    result = servers.check_llm_server(settings, offline=False)
    assert result.status == expected_status, "an invalid URL was not a failure"


def test_check_llm_server_explains_a_url_without_a_scheme() -> None:
    settings = Settings(LLM_BASE_URL="192.168.3.14:8000/v1")
    expected = "The URL is invalid: Only http and https URLs are supported."
    result = servers.check_llm_server(settings, offline=False)
    assert result.message == expected, "a URL without a scheme was not explained"


def test_check_llm_server_hides_the_invalid_port_url() -> None:
    settings = Settings(LLM_BASE_URL="http://user:s3cr%C3%A9t@llm.test:99999/v1")
    userinfo = "s3cr"
    result = servers.check_llm_server(settings, offline=False)
    assert userinfo not in result.message, "the invalid URL leaked its credentials"


def test_check_transcription_backend_fails_for_an_invalid_port() -> None:
    settings = Settings(TRANSCRIPTION_BASE_URL="http://asr.test:7O00")
    expected_status = "FAIL"
    result = servers.check_transcription_backend(settings, offline=False)
    assert result.status == expected_status, "an invalid backend URL was not a failure"


@pytest.mark.parametrize("code", [404, 405])
def test_check_llm_server_warns_when_the_models_endpoint_is_missing(
    monkeypatch: pytest.MonkeyPatch, code: int
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: code)
    settings = Settings(LLM_BASE_URL="http://llm.test:8081/v1")
    expected_status = "WARN"
    result = servers.check_llm_server(settings, offline=False)
    assert result.status == expected_status, "a missing optional /models failed"


def test_check_llm_server_explains_the_missing_models_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_status", lambda *_args: 404)
    settings = Settings(LLM_BASE_URL="https://llm.example:9443/v1")
    expected = (
        "https://llm.example:9443 returned HTTP 404; the optional endpoint is missing."
    )
    result = servers.check_llm_server(settings, offline=False)
    assert result.message == expected, "the missing endpoint was not explained"


def test_check_context_size_passes_with_the_configured_size() -> None:
    settings = Settings(LLM_CONTEXT_SIZE=12_288)
    expected_status = "OK"
    result = servers.check_context_size(settings, offline=False)
    assert result.status == expected_status, "a configured size was not accepted"


def test_check_context_size_reports_the_configured_size() -> None:
    settings = Settings(LLM_CONTEXT_SIZE=24_576)
    expected = "LLM_CONTEXT_SIZE sets 24576 tokens."
    result = servers.check_context_size(settings, offline=True)
    assert result.message == expected, "the configured size is not reported"


def test_check_context_size_makes_no_request_with_the_configured_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = FakeJsonProbe({"n_ctx": 1_024})
    monkeypatch.setattr(probes, "fetch_json", probe)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1", LLM_CONTEXT_SIZE=4_000)
    expected_empty: list[str] = []
    servers.check_context_size(settings, offline=False)
    assert probe.urls == expected_empty, "a configured size was requested"


def test_check_context_size_reports_the_offline_skip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_json", FakeJsonProbe({"n_ctx": 2_048}))
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1")
    expected = "Skipped (--offline)."
    result = servers.check_context_size(settings, offline=True)
    assert result.message == expected, "the offline skip is not reported"


def test_check_context_size_makes_no_request_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = FakeJsonProbe({"n_ctx": 3_072})
    monkeypatch.setattr(probes, "fetch_json", probe)
    settings = Settings(LLM_BASE_URL="http://10.1.2.3:8000/v1")
    expected_empty: list[str] = []
    servers.check_context_size(settings, offline=True)
    assert probe.urls == expected_empty, "the offline check made a request"


def test_check_context_size_reports_the_size_of_props(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    props_url = "http://llm.test:8080/props?model=local-model&autoload=false"
    probe = FakeJsonProbe(
        {"default_generation_settings": {"n_ctx": 16_384}}, only=props_url
    )
    monkeypatch.setattr(probes, "fetch_json", probe)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1")
    expected = "/props reports 16384 tokens."
    result = servers.check_context_size(settings, offline=False)
    assert result.message == expected, "the size of /props is not reported"


def test_check_context_size_asks_props_without_loading_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = FakeJsonProbe({"n_ctx": 8_192})
    monkeypatch.setattr(probes, "fetch_json", probe)
    settings = Settings(
        LLM_BASE_URL="http://llm.test:8080/v1", LLM_MODEL="qwen/Qwen3 8B:Q4"
    )
    expected_urls = [
        "http://llm.test:8080/props?model=qwen%2FQwen3%208B%3AQ4&autoload=false"
    ]
    servers.check_context_size(settings, offline=False)
    assert probe.urls == expected_urls, "/props was not asked without loading"


def test_check_context_size_sends_the_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = FakeJsonProbe({"n_ctx": 6_144})
    monkeypatch.setattr(probes, "fetch_json", probe)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1", LLM_API_KEY="sk-ctx-Ж9")
    expected_headers = [{"Authorization": "Bearer sk-ctx-Ж9"}]
    servers.check_context_size(settings, offline=False)
    assert probe.headers == expected_headers, "the API key was not sent"


def test_check_context_size_asks_models_after_props(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = FakeJsonProbe({})
    monkeypatch.setattr(probes, "fetch_json", probe)
    settings = Settings(LLM_BASE_URL="https://llm.example:9443/v1", LLM_MODEL="m-7")
    expected_urls = [
        "https://llm.example:9443/props?model=m-7&autoload=false",
        "https://llm.example:9443/v1/models",
    ]
    servers.check_context_size(settings, offline=False)
    assert probe.urls == expected_urls, "/models was not asked after /props"


def test_check_context_size_reports_the_size_of_models(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = FakeJsonProbe(
        {"data": [{"id": "vllm-model", "max_model_len": 32_768}]},
        only="http://vllm.test:8000/v1/models",
    )
    monkeypatch.setattr(probes, "fetch_json", probe)
    settings = Settings(LLM_BASE_URL="http://vllm.test:8000/v1", LLM_MODEL="vllm-model")
    expected = "/models reports 32768 tokens."
    result = servers.check_context_size(settings, offline=False)
    assert result.message == expected, "the size of /models is not reported"


def test_check_context_size_warns_when_no_endpoint_reports_a_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = FakeJsonProbe({"object": "list", "data": []})
    monkeypatch.setattr(probes, "fetch_json", probe)
    settings = Settings(LLM_BASE_URL="http://ollama.test:11434/v1")
    expected_status = "WARN"
    result = servers.check_context_size(settings, offline=False)
    assert result.status == expected_status, "an unknown size was not a warning"


def test_check_context_size_advises_to_set_the_context_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_json", FakeJsonProbe(None))
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1")
    setting_name = "LLM_CONTEXT_SIZE"
    result = servers.check_context_size(settings, offline=False)
    assert setting_name in result.message, "the setting to fix is not named"


def test_check_context_size_warns_when_the_server_is_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unreachable(*_args: object) -> object:
        message = "connection reset"
        raise OSError(message)

    monkeypatch.setattr(probes, "fetch_json", unreachable)
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1")
    expected_status = "WARN"
    result = servers.check_context_size(settings, offline=False)
    assert result.status == expected_status, "an unreachable server was not a warning"


def test_check_context_size_ignores_a_body_that_is_not_an_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(probes, "fetch_json", FakeJsonProbe([8_192]))
    settings = Settings(LLM_BASE_URL="http://llm.test:8080/v1")
    expected_status = "WARN"
    result = servers.check_context_size(settings, offline=False)
    assert result.status == expected_status, "a list body was read as a size"
