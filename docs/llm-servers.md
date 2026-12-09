# LLM servers

The bot talks to any server that implements the OpenAI chat completions API.
Set `LLM_BASE_URL` to the base URL that ends with `/v1`.

## Required

| Endpoint | Purpose |
| --- | --- |
| `POST /v1/chat/completions` | Chat generation with streaming (`stream: true`). |

Images are sent as `image_url` content parts, so image questions need a model
that supports vision.

## Optional

| Endpoint | Purpose |
| --- | --- |
| `GET /v1/models` | Reports the context size on many servers. The `/health` command uses it when `GET /health` does not report `ok`. |
| `GET /health` | The `/health` command tries it first; HTTP 200 with `{"status": "ok"}` means the server is available. |
| `GET /props` | llama.cpp extension that reports the context size. |
| `POST /apply-template` | llama.cpp extension that renders the chat template; the `llamacpp` counting mode tokenizes its result. |
| `POST /tokenize` | llama.cpp extension for exact token counting. |

## Context size

The bot needs the context size to decide how much history fits in a request.
It reads the value before every answer, so a server restarted with another `-c` or a model that llama.cpp router mode loads again with another context is followed from the next answer on.
It looks for the value in this order:

1. `LLM_CONTEXT_SIZE`, when set.
2. `/props` of llama.cpp. The request waits up to `LLM_TIMEOUT`, since in router mode it loads an unloaded model first.
3. The metadata of `/v1/models`, with a limit of 5 seconds. The bot understands the fields `max_model_len`, `context_length`, `max_context_length`, `model_max_length`, `max_position_embeddings` and `n_ctx`.

If none of them reports a value, the bot sends the system prompt and the current message without the history, saves the exchange as usual, logs a warning and follows the answer with a notice that the next message of the user deletes. Set `LLM_CONTEXT_SIZE` if the server never reports the size.

## Token counting

`LLM_TOKEN_COUNTING` selects how tokens are counted.

| Value | Behavior |
| --- | --- |
| `auto` | Probe `/tokenize` and `/apply-template` before every answer, with a limit of 5 seconds each. If both succeed, count like `llamacpp`; otherwise estimate for this answer. |
| `llamacpp` | Render the messages with `/apply-template` and count the tokens of the result with `/tokenize`. Plain text is counted with `/tokenize` alone. |
| `estimate` | Estimate from the text length. Works with every server. |

After the probe of `auto` chose exact counting, a failed `/apply-template` or `/tokenize` call fails the request; the bot does not fall back to an estimate.

## Tested servers

| Server | Notes |
| --- | --- |
| llama.cpp (`llama-server`) | Full support: `/props`, `/apply-template` and `/tokenize` are used. |
| vLLM | Use `estimate` or `auto`. The context size comes from `max_model_len`. |
| Other OpenAI-compatible servers | Set `LLM_CONTEXT_SIZE` and use `estimate`. |

Run `bot-obormot doctor` to check that the server answers on `/models`; a server without `/models` gets a warning, since the endpoint is optional.
The `LLM context size` line of `doctor` shows `LLM_CONTEXT_SIZE` when it is set, and otherwise the size that `/props` or `/models` reports, waiting up to 3 seconds for each. It asks `/props` with `autoload=false`, so llama.cpp router mode does not load a model for the check; a model that is not loaded yet reports no size. When neither endpoint reports a size, the line is a warning, since the bot then answers without history.
