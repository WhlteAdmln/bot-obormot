# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for llm tokenizer."""

import json
import logging
from dataclasses import replace
from http import HTTPStatus

import pytest

from bot_obormot.errors import LLMAPIError
from bot_obormot.settings import Settings
from tests.support.fake_llm import (
    FakeLLM,
    FakeLLMOptions,
    FakeTokenizerOptions,
    open_llm_client,
)
from tests.support.llm_context_tokenizer import (
    FakeResponse,
    FakeSession,
    make_client,
    with_token_counting,
)


def _image_message(image_data: str, caption: str) -> list[dict[str, object]]:
    return [
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{image_data}"},
                },
                {"type": "text", "text": caption},
            ],
        }
    ]


def _template_session(prompt: str, tokens: list[int]) -> FakeSession:
    return FakeSession(
        [
            FakeResponse({"prompt": prompt}),
            FakeResponse({"tokens": tokens}),
        ]
    )


def _fake_server_settings(server: FakeLLM) -> Settings:
    return with_token_counting(
        replace(
            Settings(),
            LLM_BASE_URL=f"{server.base_url}v1",
            LLM_API_KEY=server.api_key or "",
            LLM_MODEL=server.model,
        ),
        "auto",
    )


@pytest.mark.asyncio
async def test_auto_mode_estimates_on_a_server_without_apply_template() -> None:
    options = FakeLLMOptions(
        tokenizer=FakeTokenizerOptions(apply_template_status=HTTPStatus.NOT_FOUND)
    )
    expected_mode = "estimate"
    async with (
        FakeLLM(options=options) as server,
        open_llm_client(_fake_server_settings(server)) as client,
    ):
        mode = await client.get_token_counting_mode()
    assert mode == expected_mode, "a missing chat template still chose exact counting"


@pytest.mark.asyncio
async def test_auto_mode_counts_messages_on_a_server_without_apply_template() -> None:
    options = FakeLLMOptions(
        tokenizer=FakeTokenizerOptions(apply_template_status=HTTPStatus.NOT_FOUND)
    )
    messages = [{"role": "user", "content": "сколько стоит билет до Казани"}]
    expected_count = 18
    async with (
        FakeLLM(options=options) as server,
        open_llm_client(_fake_server_settings(server)) as client,
    ):
        mode = await client.get_token_counting_mode()
        count = await client.count_tokens(messages, mode)
    assert count == expected_count, "the message tokens were not estimated"


@pytest.mark.asyncio
async def test_auto_mode_counts_exactly_on_a_server_with_both_endpoints() -> None:
    expected_mode = "llamacpp"
    async with (
        FakeLLM() as server,
        open_llm_client(_fake_server_settings(server)) as client,
    ):
        mode = await client.get_token_counting_mode()
    assert mode == expected_mode, "a full llama.cpp server did not count exactly"


@pytest.mark.asyncio
async def test_count_tokens_returns_the_token_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tokens = [17, 4, 950, 3]
    fake_session = _template_session("rendered prompt", tokens)
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("PRIVATE", "Описание")

    result = await client.count_tokens(messages, "llamacpp")

    expected_result = 4
    assert result == expected_result, "the token count differs from the token list"


@pytest.mark.asyncio
async def test_count_tokens_applies_template_then_tokenizes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = _template_session("<s>user: снимок</s>", [8, 1])
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("c2VjcmV0", "снимок")

    await client.count_tokens(messages, "llamacpp")

    expected_urls = [
        "http://llm.test/apply-template",
        "http://llm.test/tokenize",
    ]
    urls = [call[0] for call in fake_session.post_calls]
    assert urls == expected_urls, "the template and tokenize calls are out of order"


@pytest.mark.asyncio
async def test_count_tokens_sends_the_model_to_apply_template(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = _template_session("rendered: фото", [2, 71, 6])
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("QUJD", "фото кота")

    await client.count_tokens(messages, "llamacpp")

    apply_payload = fake_session.post_calls[0][1]["json"]
    expected_model = client.settings.LLM_MODEL
    assert apply_payload["model"] == expected_model, "apply-template got another model"


@pytest.mark.asyncio
async def test_count_tokens_requests_the_generation_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = _template_session("prompt with tail", [5])
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("WFla", "Что здесь?")

    await client.count_tokens(messages, "llamacpp")

    apply_payload = fake_session.post_calls[0][1]["json"]
    generation_prompt = apply_payload["add_generation_prompt"]
    assert generation_prompt is True, "the generation prompt was not requested"


@pytest.mark.asyncio
async def test_count_tokens_strips_image_data_from_the_template_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = _template_session("stripped prompt", [9, 9, 9])
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("PRIVATE", "Описание")

    await client.count_tokens(messages, "llamacpp")

    apply_payload = fake_session.post_calls[0][1]["json"]
    image_part = apply_payload["messages"][0]["content"][0]
    expected_url = "data:image/jpeg;base64,"
    sent_url = image_part["image_url"]["url"]
    assert sent_url == expected_url, "the image data was sent to apply-template"


@pytest.mark.asyncio
async def test_count_tokens_keeps_the_caller_messages_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = _template_session("unchanged prompt", [12, 40])
    client = make_client(monkeypatch, fake_session)
    image_data = "UFJJVkFURTI="
    image_url = {"url": f"data:image/png;base64,{image_data}"}
    messages: list[dict[str, object]] = [
        {
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": image_url},
                {"type": "text", "text": "Подпись"},
            ],
        }
    ]

    await client.count_tokens(messages, "llamacpp")

    original_url = image_url["url"]
    assert original_url.endswith(image_data), "the caller messages were modified"


@pytest.mark.asyncio
async def test_count_tokens_tokenizes_the_rendered_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rendered_prompt = "rendered prompt №2"
    fake_session = _template_session(rendered_prompt, [1, 2])
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("Zm9v", "Описание снимка")

    await client.count_tokens(messages, "llamacpp")

    expected_payload = {
        "model": client.settings.LLM_MODEL,
        "content": rendered_prompt,
        "add_special": True,
        "parse_special": True,
    }
    tokenize_payload = fake_session.post_calls[1][1]["json"]
    assert tokenize_payload == expected_payload, "the tokenize payload differs"


@pytest.mark.asyncio
async def test_count_tokens_raises_api_error_for_a_non_object_template_reply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = FakeSession([FakeResponse(["<s>prompt"])])
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("Wk9P", "шаблон списком")

    with pytest.raises(LLMAPIError) as error:
        await client.count_tokens(messages, "llamacpp")

    expected_detail = "Malformed apply-template response"
    assert error.value.detail == expected_detail, "the template reply is not reported"


@pytest.mark.asyncio
async def test_count_tokens_raises_api_error_for_a_non_object_tokenize_reply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = FakeSession(
        [FakeResponse({"prompt": "готовый промпт"}), FakeResponse("1 2 3")]
    )
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("TU5P", "токены строкой")

    with pytest.raises(LLMAPIError) as error:
        await client.count_tokens(messages, "llamacpp")

    expected_detail = "Malformed tokenize response"
    assert error.value.detail == expected_detail, "the tokenize reply is not reported"


@pytest.mark.asyncio
async def test_count_tokens_raises_api_error_for_a_non_json_template_reply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    decode_error = json.JSONDecodeError("Expecting value", "<html>", 0)
    fake_session = FakeSession([FakeResponse(None, json_error=decode_error)])
    client = make_client(monkeypatch, fake_session)
    with pytest.raises(LLMAPIError) as error:
        await client.count_tokens(
            [{"role": "user", "content": "шаблон без JSON"}], "llamacpp"
        )
    expected_detail = "Malformed apply-template response"
    assert error.value.detail == expected_detail, "the non-JSON reply is not reported"


@pytest.mark.asyncio
async def test_count_tokens_logs_a_non_json_template_reply(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    decode_error = json.JSONDecodeError("Unterminated string", '{"pro', 1)
    fake_session = FakeSession([FakeResponse(None, json_error=decode_error)])
    client = make_client(monkeypatch, fake_session)
    with (
        caplog.at_level(logging.ERROR, logger="bot_obormot.services.llm.tokenizer"),
        pytest.raises(LLMAPIError),
    ):
        await client.count_tokens(
            [{"role": "user", "content": "лог шаблона"}], "llamacpp"
        )
    expected_log = (
        "apply-template returned a malformed response: not JSON: Unterminated string"
    )
    assert expected_log in caplog.text, "the log does not name the non-JSON reply"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [{}, {"prompt": 404}, {"template": "<s>готово"}],
)
async def test_count_tokens_raises_api_error_for_an_invalid_template_prompt(
    monkeypatch: pytest.MonkeyPatch, payload: dict[str, object]
) -> None:
    fake_session = FakeSession([FakeResponse(payload)])
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("UFJN", "шаблон без промпта")

    with pytest.raises(LLMAPIError) as error:
        await client.count_tokens(messages, "llamacpp")

    expected_detail = "Malformed apply-template response"
    assert error.value.detail == expected_detail, "the template prompt is not reported"


@pytest.mark.asyncio
async def test_count_tokens_logs_the_missing_template_prompt(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    fake_session = FakeSession([FakeResponse({"prompt": ["<|im_start|>"]})])
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("TE9H", "лог шаблона")

    with (
        caplog.at_level(logging.ERROR, logger="bot_obormot.services.llm.tokenizer"),
        pytest.raises(LLMAPIError),
    ):
        await client.count_tokens(messages, "llamacpp")

    expected_log = "apply-template returned a malformed response: no str 'prompt'"
    assert expected_log in caplog.text, "the log does not name the missing field"


@pytest.mark.asyncio
async def test_count_tokens_raises_api_error_for_an_invalid_token_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = FakeSession(
        [FakeResponse({"prompt": "промпт"}), FakeResponse({"tokens": 31})]
    )
    client = make_client(monkeypatch, fake_session)
    messages = _image_message("U0VW", "токены числом")

    with pytest.raises(LLMAPIError) as error:
        await client.count_tokens(messages, "llamacpp")

    expected_detail = "Malformed tokenize response"
    assert error.value.detail == expected_detail, "the token list is not reported"


def _probe_responses(*, tokenizes: bool) -> list[FakeResponse]:
    if not tokenizes:
        return [FakeResponse({}, status=404, body="Not Found")]
    return [FakeResponse({"tokens": [5, 9]}), FakeResponse({"prompt": "probe"})]


async def _detect_twice(
    monkeypatch: pytest.MonkeyPatch, *, first: bool, second: bool
) -> list[str]:
    fake_session = FakeSession(
        [*_probe_responses(tokenizes=first), *_probe_responses(tokenizes=second)]
    )
    settings = with_token_counting(Settings(), "auto")
    client = make_client(monkeypatch, fake_session, settings=settings)
    return [
        await client.get_token_counting_mode(),
        await client.get_token_counting_mode(),
    ]


@pytest.mark.asyncio
async def test_auto_mode_estimates_after_the_server_loses_the_tokenizer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_modes = ["llamacpp", "estimate"]
    modes = await _detect_twice(monkeypatch, first=True, second=False)
    assert modes == expected_modes, "a lost tokenizer kept the exact counting"


@pytest.mark.asyncio
async def test_auto_mode_counts_exactly_after_the_server_gains_the_tokenizer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_modes = ["estimate", "llamacpp"]
    modes = await _detect_twice(monkeypatch, first=False, second=True)
    assert modes == expected_modes, "a new tokenizer stayed on the estimate"


@pytest.mark.asyncio
@pytest.mark.parametrize("tokenizes", [True, False], ids=["llama.cpp", "vLLM"])
async def test_auto_mode_logs_the_detected_mode_below_info_level(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    *,
    tokenizes: bool,
) -> None:
    fake_session = FakeSession(_probe_responses(tokenizes=tokenizes))
    settings = with_token_counting(Settings(), "auto")
    client = make_client(monkeypatch, fake_session, settings=settings)
    with caplog.at_level(logging.INFO, logger="bot_obormot.services.llm.tokenizer"):
        await client.get_token_counting_mode()
    expected_empty: list[str] = []
    assert caplog.messages == expected_empty, "the mode is logged on every answer"


@pytest.mark.asyncio
async def test_configured_mode_skips_the_probe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = FakeSession([])
    client = make_client(monkeypatch, fake_session)
    await client.get_token_counting_mode()
    expected_empty: list[tuple[str, dict[str, object]]] = []
    assert fake_session.post_calls == expected_empty, "a configured mode was probed"
