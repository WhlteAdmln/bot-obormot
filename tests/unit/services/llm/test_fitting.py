# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for llm fitting."""

import logging
import math
from collections import deque
from copy import deepcopy
from dataclasses import dataclass, replace

import pytest
from hypothesis import given, reject
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from bot_obormot.errors import LLMContextTooSmallError, LLMInvalidHistoryError
from bot_obormot.services.llm import LLMClient
from bot_obormot.services.llm import client as client_module
from bot_obormot.services.llm.constants import (
    CONTEXT_SAFETY_MARGIN,
    COUNTING_MODE_ESTIMATE,
    ESTIMATE_CONTEXT_SAFETY_FACTOR,
    IMAGE_TOKEN_RESERVE,
)
from bot_obormot.services.llm.fitting import ContextFit, fit_messages_to_context
from bot_obormot.settings import Settings
from tests.support.fitting_client import MeasuringFittingClient


class FakeFittingClient:
    """Fake fitting client."""

    def __init__(
        self,
        context_size: int | None,
        token_counts: list[int],
        *,
        settings: Settings | None = None,
        counting_mode: str = "llamacpp",
    ) -> None:
        """Initializes the test double."""
        self.settings = settings if settings is not None else Settings()
        self.context_size = context_size
        self.token_counts = deque(token_counts)
        self.counting_mode = counting_mode
        self.count_calls: list[list[dict[str, object]]] = []
        self.counted_modes: list[str] = []
        self.mode_calls = 0

    async def get_context_size(self) -> int | None:
        """Get context size."""
        return self.context_size

    async def get_token_counting_mode(self) -> str:
        """Get token counting mode."""
        self.mode_calls += 1
        return self.counting_mode

    @staticmethod
    def normalize_messages(
        messages: list[dict[str, object]],
    ) -> list[dict[str, object]]:
        """Normalize messages."""
        return messages

    @staticmethod
    def count_images(messages: list[dict[str, object]]) -> int:
        """Count images."""
        count = 0
        for message in messages:
            content = message.get("content")
            if isinstance(content, list):
                expected_get = "image_url"
                count += sum(
                    1
                    for part in content
                    if isinstance(part, dict) and part.get("type") == expected_get
                )
        return count

    async def count_tokens(self, messages: list[dict[str, object]], mode: str) -> int:
        """Count tokens."""
        self.count_calls.append(deepcopy(messages))
        self.counted_modes.append(mode)
        return self.token_counts.popleft()


def text(role: str, content: object) -> dict[str, object]:
    """Text."""
    return {"role": role, "content": content}


@pytest.mark.asyncio
async def test_fitting_removes_oldest_complete_exchange_and_keeps_recent_history() -> (
    None
):
    client = FakeFittingClient(
        context_size=10_000,
        token_counts=[9_000, 6_000],
    )
    history = [
        text("user", "old question"),
        text("assistant", "old answer"),
        text("user", "recent question"),
        text("assistant", "recent answer"),
    ]

    result = await fit_messages_to_context(
        client,
        "system prompt",
        history,
        "current question",
    )

    expected_contents = [
        "system prompt",
        "recent question",
        "recent answer",
        "current question",
    ]
    contents = [message["content"] for message in result.messages]
    assert contents == expected_contents, "the oldest exchange was not removed"


@pytest.mark.asyncio
async def test_fitting_counts_tokens_once_per_pruning_step() -> None:
    client = FakeFittingClient(
        context_size=12_000,
        token_counts=[11_000, 7_500],
    )
    history = [
        text("user", "first topic"),
        text("assistant", "first reply"),
        text("user", "second topic"),
        text("assistant", "second reply"),
    ]

    await fit_messages_to_context(client, "rules", history, "third topic")

    expected_count = 2
    count_calls = len(client.count_calls)
    assert count_calls == expected_count, "tokens were counted a wrong number of times"


@pytest.mark.asyncio
async def test_fitting_discards_leading_assistant_message() -> None:
    client = FakeFittingClient(context_size=10_000, token_counts=[100])
    history = [
        text("assistant", "orphan answer"),
        text("user", "previous question"),
        text("assistant", "previous answer"),
    ]

    result = await fit_messages_to_context(
        client,
        "system prompt",
        history,
        "current question",
    )

    expected_roles = ["system", "user", "assistant", "user"]
    roles = [message["role"] for message in result.messages]
    assert roles == expected_roles, "the leading assistant message was kept"


@pytest.mark.asyncio
async def test_fitting_keeps_the_history_length() -> None:
    client = FakeFittingClient(context_size=9_000, token_counts=[250])
    history = [
        text("assistant", "stray reply"),
        text("user", "earlier ask"),
        text("assistant", "earlier reply"),
    ]

    await fit_messages_to_context(client, "persona", history, "new ask")

    expected_count = 3
    assert len(history) == expected_count, "fitting removed messages from the history"


@pytest.mark.asyncio
async def test_fitting_keeps_the_leading_message_in_the_history() -> None:
    client = FakeFittingClient(context_size=11_000, token_counts=[340])
    orphan_content = "dangling assistant text"
    history = [
        text("assistant", orphan_content),
        text("user", "a question before"),
        text("assistant", "an answer before"),
    ]

    await fit_messages_to_context(client, "guide", history, "a question now")

    first_content = history[0]["content"]
    assert first_content == orphan_content, "fitting changed the caller history"


@pytest.mark.asyncio
async def test_fitting_reports_the_prompt_tokens_of_the_fitted_messages() -> None:
    client = FakeFittingClient(context_size=10_000, token_counts=[8_700, 5_430])
    history = [
        text("user", "long gone question"),
        text("assistant", "long gone answer"),
        text("user", "fresh question"),
        text("assistant", "fresh answer"),
    ]

    result = await fit_messages_to_context(client, "tone", history, "what next")

    expected_tokens = 5_430
    assert result.prompt_tokens == expected_tokens, "the prompt tokens are wrong"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("token_counts", "history_roles", "expected_dropped"),
    [
        ([310], ["user", "assistant"], 0),
        ([9_100, 4_200], ["user", "assistant", "user", "assistant"], 2),
        ([9_300, 8_800, 2_600], ["user", "assistant", "user", "assistant"], 4),
        ([270], ["assistant", "user", "assistant"], 1),
        ([9_050, 3_900], ["user", "assistant", "user"], 2),
    ],
)
async def test_fitting_reports_the_dropped_history_messages(
    token_counts: list[int], history_roles: list[str], expected_dropped: int
) -> None:
    client = FakeFittingClient(context_size=10_000, token_counts=token_counts)
    history = [
        text(role, f"{role} line {index}") for index, role in enumerate(history_roles)
    ]

    result = await fit_messages_to_context(client, "manners", history, "latest")

    dropped = result.dropped_history_messages
    assert dropped == expected_dropped, "the dropped history count is wrong"


def _image_history(question: str) -> list[dict[str, object]]:
    return [
        text(
            "user",
            [
                {"type": "text", "text": question},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,"}},
            ],
        ),
        text("assistant", "old answer"),
        text("user", "recent question"),
        text("assistant", "recent answer"),
    ]


@pytest.mark.asyncio
async def test_fitting_removes_old_exchange_with_an_image() -> None:
    client = FakeFittingClient(
        context_size=10_000,
        token_counts=[6_000, 6_000],
    )
    history = _image_history("old question")

    result = await fit_messages_to_context(
        client,
        "system prompt",
        history,
        "current question",
    )

    expected_contents = [
        "system prompt",
        "recent question",
        "recent answer",
        "current question",
    ]
    contents = [message["content"] for message in result.messages]
    assert contents == expected_contents, "the old image exchange was not removed"


@pytest.mark.parametrize(
    ("call_index", "expected_images"),
    [(0, 1), (1, 0)],
)
@pytest.mark.asyncio
async def test_fitting_recalculates_image_reserve_after_removing_old_exchange(
    call_index: int, expected_images: int
) -> None:
    client = FakeFittingClient(
        context_size=10_500,
        token_counts=[6_200, 6_100],
    )
    history = _image_history("what is on this photo")

    await fit_messages_to_context(client, "assistant rules", history, "and now?")

    images = client.count_images(client.count_calls[call_index])
    assert images == expected_images, "the counted messages have a wrong image count"


@pytest.mark.asyncio
async def test_fitting_rejects_context_smaller_than_reserved_tokens() -> None:
    client = FakeFittingClient(context_size=2_000, token_counts=[])

    with pytest.raises(LLMContextTooSmallError, match="Not enough context space"):
        await fit_messages_to_context(client, "system", [], "question")

    expected_empty: list[object] = []
    assert client.count_calls == expected_empty, "tokens were counted without space"


@pytest.mark.asyncio
async def test_fitting_rejects_current_message_that_does_not_fit() -> None:
    client = FakeFittingClient(context_size=10_000, token_counts=[8_000])

    with pytest.raises(LLMContextTooSmallError, match="Message is too large"):
        await fit_messages_to_context(client, "system", [], "question")

    expected_count = 1
    count_calls = len(client.count_calls)
    assert count_calls == expected_count, "tokens were counted more than once"


@pytest.mark.asyncio
async def test_fitting_drops_old_image_exchanges_when_full_history_has_no_budget() -> (
    None
):
    settings = replace(Settings(), LLM_MAX_TOKENS=2_048)
    client = FakeFittingClient(
        context_size=8_192, token_counts=[730, 610], settings=settings
    )
    history = [
        text("user", _media_content(1)),
        text("assistant", "a lighthouse at dusk"),
        text("user", _media_content(1)),
        text("assistant", "two cats on a sofa"),
        text("user", _media_content(1)),
        text("assistant", "a bowl of ramen"),
    ]
    result = await fit_messages_to_context(client, "brief", history, "which is best?")
    expected_dropped = 2
    assert result.dropped_history_messages == expected_dropped, (
        "the oldest image exchange was not dropped"
    )


@pytest.mark.asyncio
async def test_fitting_rejects_current_message_whose_images_exceed_context() -> None:
    settings = replace(Settings(), LLM_MAX_TOKENS=2_048)
    client = FakeFittingClient(context_size=8_192, token_counts=[], settings=settings)
    history = [text("user", "a plain greeting"), text("assistant", "hello back")]
    content = _media_content(3)
    with pytest.raises(LLMContextTooSmallError) as error:
        await fit_messages_to_context(client, "terse", history, content)
    expected_detail = "Not enough context space"
    assert expected_detail in str(error.value), "the image reserve was not rejected"


@pytest.mark.asyncio
async def test_fitting_rejects_history_with_unexpected_role_after_pruning() -> None:
    client = FakeFittingClient(context_size=10_000, token_counts=[9_000, 9_000])
    history = [
        text("user", "question"),
        text("system", "unexpected role"),
    ]

    with pytest.raises(LLMInvalidHistoryError) as error:
        await fit_messages_to_context(client, "system", history, "current")

    expected_detail = "expected a user message"
    assert expected_detail in str(error.value), "the error does not name the role"


@pytest.mark.asyncio
async def test_llm_client_method_returns_the_fitted_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = LLMClient()
    expected = ContextFit(
        messages=[{"role": "system", "content": "be brief"}],
        prompt_tokens=37,
        dropped_history_messages=0,
        context_size=8192,
    )

    async def fake_fit(
        _client: object, _system_prompt: object, _history: object, _message: object
    ) -> ContextFit:
        return expected

    monkeypatch.setattr(client_module, "fit_messages_to_context", fake_fit)

    result = await client.fit_messages_to_context("be brief", [], "hi there")

    assert result is expected, "the method did not return the fitted messages"


@pytest.mark.asyncio
async def test_llm_client_method_delegates_without_changing_public_signature(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = LLMClient()
    received: dict[str, object] = {}

    async def fake_fit(
        client_arg: object, system_prompt: object, history: object, user_message: object
    ) -> ContextFit:
        received.update(
            client=client_arg,
            system_prompt=system_prompt,
            history=history,
            user_message=user_message,
        )
        return ContextFit(
            messages=[], prompt_tokens=12, dropped_history_messages=0, context_size=4096
        )

    monkeypatch.setattr(client_module, "fit_messages_to_context", fake_fit)

    history = [text("user", "old")]
    await client.fit_messages_to_context("system", history, "new")

    expected_arguments = {
        "client": client,
        "system_prompt": "system",
        "history": history,
        "user_message": "new",
    }
    assert received == expected_arguments, "the arguments were not passed through"


def _media_content(image_count: int) -> list[dict[str, object]]:
    image: dict[str, object] = {
        "type": "image_url",
        "image_url": {"url": "data:image/jpeg;base64,"},
    }
    parts: list[dict[str, object]] = [{"type": "text", "text": "Incoming media"}]
    parts.extend(dict(image) for _ in range(image_count))
    return parts


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("image_count", "expected_budget"),
    [(1, 27_392), (7, 15_104), (3, 23_296)],
)
async def test_context_fit_log_shows_available_budget(
    image_count: int, expected_budget: int, caplog: pytest.LogCaptureFixture
) -> None:
    client = FakeFittingClient(context_size=32_000, token_counts=[100])

    caplog.set_level(logging.INFO, logger="bot_obormot.services.llm.fitting")
    await fit_messages_to_context(client, "system", [], _media_content(image_count))

    budget_detail = f"input_budget={expected_budget}"
    assert budget_detail in caplog.text, "the log lacks the available budget"


@pytest.mark.asyncio
@pytest.mark.parametrize("image_count", [2, 5])
async def test_context_fit_log_shows_context_window(
    image_count: int, caplog: pytest.LogCaptureFixture
) -> None:
    client = FakeFittingClient(context_size=32_000, token_counts=[140])

    caplog.set_level(logging.INFO, logger="bot_obormot.services.llm.fitting")
    await fit_messages_to_context(client, "rules", [], _media_content(image_count))

    context_window_detail = "context_window=32000"
    assert context_window_detail in caplog.text, "the log lacks the context window"


@pytest.mark.asyncio
@pytest.mark.parametrize("image_count", [1, 7, 4])
async def test_context_fit_log_shows_image_count(
    image_count: int, caplog: pytest.LogCaptureFixture
) -> None:
    client = FakeFittingClient(context_size=32_000, token_counts=[90])

    caplog.set_level(logging.INFO, logger="bot_obormot.services.llm.fitting")
    await fit_messages_to_context(client, "persona", [], _media_content(image_count))

    images_detail = f"images={image_count}"
    assert images_detail in caplog.text, "the log lacks the image count"


@pytest.mark.asyncio
async def test_estimate_mode_uses_larger_safety_margin() -> None:
    settings = replace(Settings(), LLM_MAX_TOKENS=2_048)
    client = FakeFittingClient(
        context_size=10_000,
        token_counts=[6_500],
        settings=settings,
        counting_mode="estimate",
    )

    with pytest.raises(LLMContextTooSmallError) as error:
        await fit_messages_to_context(client, "system", [], "question")

    assert error.type is LLMContextTooSmallError, "estimate mode accepted the message"


_ROLE_USER = "user"
_ROLE_ASSISTANT = "assistant"
_IMAGE_PART = {"type": "image_url", "image_url": {"url": "data:image/png;base64,"}}
_MAX_OUTPUT_TOKENS = 64
_CONTEXT_SIZES = st.integers(min_value=600, max_value=12_000)
_COUNTING_MODES = st.sampled_from(["llamacpp", "estimate"])
_WORDS = st.text(alphabet="abcdefghij ", max_size=400)


@st.composite
def _contents(draw: st.DrawFn) -> object:
    words = draw(_WORDS)
    if draw(st.integers(min_value=0, max_value=9)):
        return words
    return [{"type": "text", "text": words}, _IMAGE_PART]


@st.composite
def _histories(draw: st.DrawFn) -> list[dict[str, object]]:
    history: list[dict[str, object]] = []
    if draw(st.booleans()):
        history.append(text(_ROLE_ASSISTANT, draw(_WORDS)))
    for _ in range(draw(st.integers(min_value=0, max_value=8))):
        history.append(text(_ROLE_USER, draw(_contents())))
        if draw(st.booleans()):
            history.append(text(_ROLE_ASSISTANT, draw(_WORDS)))
    return history


@dataclass(frozen=True, slots=True)
class _FitCase:
    client: MeasuringFittingClient
    system_prompt: str
    history: list[dict[str, object]]
    user_message: object
    fit: ContextFit


@st.composite
def _fit_cases(draw: st.DrawFn) -> tuple[MeasuringFittingClient, dict[str, object]]:
    client = MeasuringFittingClient(
        draw(_CONTEXT_SIZES),
        max_tokens=_MAX_OUTPUT_TOKENS,
        counting_mode=draw(_COUNTING_MODES),
    )
    request = {
        "system_prompt": draw(_WORDS),
        "history": draw(_histories()),
        "user_message": draw(_contents()),
    }
    return client, request


async def _fit(case: tuple[MeasuringFittingClient, dict[str, object]]) -> _FitCase:
    client, request = case
    history = list(request["history"])
    try:
        fit = await fit_messages_to_context(
            client, str(request["system_prompt"]), history, request["user_message"]
        )
    except LLMContextTooSmallError:
        reject()
    return _FitCase(
        client, str(request["system_prompt"]), history, request["user_message"], fit
    )


def _input_budget(
    client: MeasuringFittingClient, messages: list[dict[str, object]]
) -> int:
    margin = CONTEXT_SAFETY_MARGIN
    if client.counting_mode == COUNTING_MODE_ESTIMATE:
        margin += math.ceil(client.context_size * ESTIMATE_CONTEXT_SAFETY_FACTOR)
    images = client.count_images(messages)
    return (
        client.context_size - _MAX_OUTPUT_TOKENS - margin - IMAGE_TOKEN_RESERVE * images
    )


@pytest.mark.asyncio
@hypothesis_settings(max_examples=200, deadline=None)
@given(case=_fit_cases())
async def test_fitting_property_keeps_the_prompt_within_the_input_budget(
    case: tuple[MeasuringFittingClient, dict[str, object]],
) -> None:
    fitted = await _fit(case)

    tokens = await fitted.client.count_tokens(
        fitted.fit.messages, fitted.client.counting_mode
    )
    budget = _input_budget(fitted.client, fitted.fit.messages)
    assert tokens <= budget, "the prompt exceeds the input budget"


@pytest.mark.asyncio
@hypothesis_settings(max_examples=200, deadline=None)
@given(case=_fit_cases())
async def test_fitting_property_keeps_the_system_message(
    case: tuple[MeasuringFittingClient, dict[str, object]],
) -> None:
    fitted = await _fit(case)

    expected = text("system", fitted.system_prompt)
    assert fitted.fit.messages[0] == expected, "the system message was not kept"


@pytest.mark.asyncio
@hypothesis_settings(max_examples=200, deadline=None)
@given(case=_fit_cases())
async def test_fitting_property_keeps_the_current_user_message(
    case: tuple[MeasuringFittingClient, dict[str, object]],
) -> None:
    fitted = await _fit(case)

    expected = text(_ROLE_USER, fitted.user_message)
    assert fitted.fit.messages[-1] == expected, "the current message was not kept"


@pytest.mark.asyncio
@hypothesis_settings(max_examples=200, deadline=None)
@given(case=_fit_cases())
async def test_fitting_property_starts_the_history_with_a_user_message(
    case: tuple[MeasuringFittingClient, dict[str, object]],
) -> None:
    fitted = await _fit(case)

    first_roles = [message["role"] for message in fitted.fit.messages[1:-1][:1]]
    assert first_roles in ([], [_ROLE_USER]), "the history starts with a non-user"


@pytest.mark.asyncio
@hypothesis_settings(max_examples=200, deadline=None)
@given(case=_fit_cases())
async def test_fitting_property_drops_exactly_the_removed_history_messages(
    case: tuple[MeasuringFittingClient, dict[str, object]],
) -> None:
    fitted = await _fit(case)

    kept_history = fitted.history[fitted.fit.dropped_history_messages :]
    assert fitted.fit.messages[1:-1] == kept_history, "the dropped count is wrong"


def _with_one_more_exchange(case: _FitCase) -> list[dict[str, object]]:
    dropped = case.history[: case.fit.dropped_history_messages]
    user_indexes = [
        index for index, message in enumerate(dropped) if message["role"] == _ROLE_USER
    ]
    if not user_indexes:
        reject()
    return [
        text("system", case.system_prompt),
        *case.history[user_indexes[-1] :],
        text(_ROLE_USER, case.user_message),
    ]


_LONG_WORDS = st.text(alphabet="klmnopqrst ", min_size=80, max_size=400)


@st.composite
def _overflow_cases(
    draw: st.DrawFn,
) -> tuple[MeasuringFittingClient, dict[str, object]]:
    client = MeasuringFittingClient(
        draw(st.integers(min_value=1_000, max_value=4_000)),
        max_tokens=_MAX_OUTPUT_TOKENS,
        counting_mode=draw(_COUNTING_MODES),
    )
    history: list[dict[str, object]] = []
    for _ in range(draw(st.integers(min_value=4, max_value=12))):
        history.append(text(_ROLE_USER, draw(_LONG_WORDS)))
        if draw(st.booleans()):
            history.append(text(_ROLE_ASSISTANT, draw(_LONG_WORDS)))
    request = {
        "system_prompt": draw(st.text(alphabet="uvwxyz ", max_size=40)),
        "history": history,
        "user_message": draw(st.text(alphabet="uvwxyz ", max_size=40)),
    }
    return client, request


@pytest.mark.asyncio
@hypothesis_settings(max_examples=200, deadline=None)
@given(case=_overflow_cases())
async def test_fitting_property_keeps_the_longest_history_that_fits(
    case: tuple[MeasuringFittingClient, dict[str, object]],
) -> None:
    fitted = await _fit(case)
    longer = _with_one_more_exchange(fitted)

    tokens = await fitted.client.count_tokens(longer, fitted.client.counting_mode)
    budget = _input_budget(fitted.client, longer)
    assert tokens > budget, "a longer history would also fit"


@pytest.mark.asyncio
async def test_fitting_counts_the_prompt_a_logarithmic_number_of_times() -> None:
    client = MeasuringFittingClient(
        6_000, max_tokens=_MAX_OUTPUT_TOKENS, counting_mode="llamacpp"
    )
    history: list[dict[str, object]] = []
    for day in range(100):
        history.append(text(_ROLE_USER, f"what was the weather like on day {day}?"))
        history.append(text(_ROLE_ASSISTANT, f"day {day} was windy with light rain"))

    await fit_messages_to_context(client, "be brief", history, "and tomorrow?")

    expected_max_calls = 8
    calls = client.counted_prompts
    assert calls <= expected_max_calls, "the prompt was counted once per exchange"


def _unknown_size_history() -> list[dict[str, object]]:
    return [
        text("user", "what is a quokka?"),
        text("assistant", "a small wallaby from Rottnest Island"),
    ]


async def _fit_without_size(client: FakeFittingClient) -> ContextFit:
    return await fit_messages_to_context(
        client, "speak like a pirate", _unknown_size_history(), "and its diet?"
    )


@pytest.mark.asyncio
async def test_unknown_context_size_keeps_only_the_system_and_current_messages() -> (
    None
):
    fit = await _fit_without_size(FakeFittingClient(None, []))
    expected_contents = ["speak like a pirate", "and its diet?"]
    contents = [message["content"] for message in fit.messages]
    assert contents == expected_contents, "the history was sent without a known size"


@pytest.mark.asyncio
async def test_unknown_context_size_is_reported_by_the_fit() -> None:
    fit = await _fit_without_size(FakeFittingClient(None, []))
    assert fit.context_size is None, "the fit invented a context size"


@pytest.mark.asyncio
async def test_unknown_context_size_drops_every_history_message() -> None:
    fit = await _fit_without_size(FakeFittingClient(None, []))
    expected_dropped = 2
    dropped = fit.dropped_history_messages
    assert dropped == expected_dropped, "the dropped history count is wrong"


@pytest.mark.asyncio
async def test_unknown_context_size_counts_no_tokens() -> None:
    client = FakeFittingClient(None, [])
    await _fit_without_size(client)
    expected_empty: list[list[dict[str, object]]] = []
    assert client.count_calls == expected_empty, "tokens were counted without a size"


@pytest.mark.asyncio
async def test_unknown_context_size_skips_the_counting_mode() -> None:
    client = FakeFittingClient(None, [])
    await _fit_without_size(client)
    expected_calls = 0
    assert client.mode_calls == expected_calls, "the counting mode was probed"


@pytest.mark.asyncio
async def test_fitting_reports_the_context_size_it_used() -> None:
    expected_size = 20_480
    client = FakeFittingClient(expected_size, [310])
    fit = await fit_messages_to_context(client, "be terse", [], "list three rivers")
    assert fit.context_size == expected_size, "the fit lost the context size"


def _overflowing_history() -> list[dict[str, object]]:
    return [
        text("user", "first question about otters"),
        text("assistant", "first answer about otters"),
        text("user", "second question about beavers"),
        text("assistant", "second answer about beavers"),
        text("user", "third question about minks"),
        text("assistant", "third answer about minks"),
    ]


@pytest.mark.asyncio
async def test_fitting_reads_the_counting_mode_once_per_fit() -> None:
    client = FakeFittingClient(8_000, [9_000, 9_000, 1_200, 900])
    await fit_messages_to_context(
        client, "rules", _overflowing_history(), "and stoats?"
    )
    expected_calls = 1
    assert client.mode_calls == expected_calls, "the mode was read once per count"


@pytest.mark.asyncio
async def test_fitting_counts_every_candidate_in_the_mode_it_read() -> None:
    client = FakeFittingClient(
        8_000, [9_000, 9_000, 1_200, 900], counting_mode="estimate"
    )
    await fit_messages_to_context(
        client, "rules", _overflowing_history(), "and stoats?"
    )
    modes = set(client.counted_modes)
    expected_modes = {"estimate"}
    assert modes == expected_modes, "a candidate was counted in another mode"


@pytest.mark.asyncio
async def test_context_fit_log_shows_counting_mode(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = FakeFittingClient(context_size=16_000, token_counts=[75])
    caplog.set_level(logging.INFO, logger="bot_obormot.services.llm.fitting")
    await fit_messages_to_context(client, "persona", [], "what time is it in Lima?")
    mode_detail = "counting_mode=llamacpp"
    assert mode_detail in caplog.text, "the log lacks the counting mode"
