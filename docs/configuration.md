# Configuration

The bot reads its settings from environment variables. `bot-obormot init` creates
a protected `.env` file in the application home directory from the packaged
template. Run `bot-obormot config check` to validate the settings and
`bot-obormot doctor` to check the whole installation.

## Where files live

The application home directory is `BOT_OBORMOT_HOME` and defaults to
`~/bot-obormot` (`/data` in the Docker image). Relative paths in the settings
are resolved against it. The file given with `--env-file` is read first, then
`.env` from the home directory, then `.env` from the current working directory;
a value from an earlier file wins. Variables that are already set in the
process environment always win over `.env` values. A missing `--env-file` and
an `.env` file that cannot be read are configuration errors.

## Settings

Required settings are `BOT_TOKEN` and `SUPERVISOR_ID`. Every other setting has a default, and an empty value takes it. A base URL needs an `http` or `https` scheme and a host.

### Telegram and access

| Setting | Default | Description |
| --- | --- | --- |
| `BOT_TOKEN` | none | Telegram bot token from @BotFather. Required. |
| `SUPERVISOR_ID` | none | Numeric Telegram ID of the owner. Required. The supervisor is always allowed and manages the administrators with `/admin_add` and `/admin_remove`; they are stored in SQLite. |
| `ALLOWED_USERS` | empty | Comma-separated positive IDs of a static allowlist. An empty value does not make the bot public. |
| `ALLOW_ALL_USERS` | `false` | Set to `true` only to allow every user who is not blocked. |
| `TELEGRAM_API_URL` | empty | Base URL of a self-hosted Telegram Bot API server, such as `http://telegram-bot-api:8081`. Empty means the cloud Bot API at `https://api.telegram.org`. `bot-obormot doctor` checks that the server answers `getMe` for the bot. |
| `TELEGRAM_API_LOCAL` | `false` | Set to `true` when the server runs with `--local`; it requires `TELEGRAM_API_URL`. The server then returns the absolute path of a file instead of sending it, so the bot must read the files directory of the server at the same path. A file the bot cannot read is logged with its path, and the user gets the Telegram download error. |
| `TELEGRAM_MAX_FILE_MB` | `20` | Largest file the bot downloads from Telegram, in MiB (1,048,576 bytes), and the limit that the size error names. The cloud Bot API serves at most 20 MiB, so a value above 20 requires `TELEGRAM_API_LOCAL=true`; the highest value is 2000, the file size of a local server. A Telegram video over the limit is analyzed through the largest of its other qualities that fits. Files are read into memory, up to 3 at once, so the bot can hold three times the limit. The transcription and document backends keep their own size limits. |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL`; any other value is a configuration error. Audit records of administrator actions are written at every level. |
| `DATABASE_PATH` | `data/bot.db` | SQLite database path, relative to the home directory. The Docker image sets it to `/data/bot.db`. With Compose, the `environment` of `compose.yaml` sets the same value and wins over `env_file`, so the value in `.env` has no effect. With `docker run --env-file .env`, the value in `.env` wins over the image, and the `data/bot.db` of the template becomes `/data/data/bot.db`. |

`ADMIN_IDS` is no longer read. When it is still set, the bot and `bot-obormot config check` warn that it is ignored; administrators that are already stored in SQLite stay.

### LLM server

See [LLM servers](llm-servers.md) for server compatibility.

| Setting | Default | Description |
| --- | --- | --- |
| `LLM_BASE_URL` | `http://127.0.0.1:8080/v1` | Base URL of the OpenAI-compatible server. |
| `LLM_API_KEY` | `not-needed` | API key sent as a bearer token. `not-needed` sends no `Authorization` header. |
| `LLM_MODEL` | `local-model` | Model name sent in each request. |
| `LLM_TEMPERATURE` | `0.7` | Sampling temperature, 0 or higher. |
| `LLM_TOP_P` | `0.9` | Nucleus sampling, from 0 to 1. |
| `LLM_MAX_TOKENS` | `2048` | Maximum number of generated tokens. Reasoning models spend part of this limit on thinking, so raise it (for example to `8192`) if answers come back empty or cut off. |
| `LLM_TIMEOUT` | `300` | Seconds to wait for the connection and then for each next part of the answer; a generation that keeps streaming is not cut off. |
| `LLM_CONTEXT_SIZE` | empty | Context size in tokens. Set it when the server does not report it. |
| `LLM_TOKEN_COUNTING` | `auto` | `auto`, `llamacpp` or `estimate`. |
| `LLM_MAX_CONCURRENT_GENERATIONS` | `1` | Number of generations that run at the same time. |
| `LLM_SHOW_REASONING` | `true` | Show the reasoning that a reasoning model streams in `reasoning_content` or `reasoning` in the answer draft until the answer starts. The reasoning is not saved in the history and is not part of the answer. Set to `false` to show only Telegram's placeholder while the model thinks. |
| `MAX_HISTORY_EXCHANGES` | `1000` | Upper bound of the history limit that administrators and the supervisor can set for themselves and for other users. A regular user can set at most the default limit of 30 exchanges, which is not configurable; when `MAX_HISTORY_EXCHANGES` is lower, it caps both the default limit and the limit of a regular user. At most 100 exchanges are sent as context, whatever the limit. |
| `MAX_STORED_EXCHANGES` | `2000` | Number of exchanges kept per user in SQLite. |

### System prompt

The default system prompt is built into the package. To replace it without
changing the installation, point `SYSTEM_PROMPT_PATH` to your own file.

| Setting | Default | Description |
| --- | --- | --- |
| `SYSTEM_PROMPT_PATH` | empty | UTF-8 text or Markdown file that replaces the built-in default system prompt. A relative path resolves against the home directory. Empty keeps the built-in prompt. |

To start from the built-in prompt, copy it into the home directory, set
`SYSTEM_PROMPT_PATH=systemPrompt.md` in `.env`, edit the file and restart the
service:

```sh
cd ~/bot-obormot
.venv/bin/python -c "from importlib.resources import files; print(files('bot_obormot').joinpath('prompts', 'systemPrompt.md').read_text(encoding='utf-8'))" > systemPrompt.md
```

- The file is read at startup. A missing, unreadable or empty file stops the
  bot with a configuration error, and `bot-obormot doctor` reports it.
- The file has no length limit. The 4000-character limit applies only to
  personal prompts that users set with `/prompt_set`.
- Personal prompts still override the default, and `/prompt_reset` returns a
  user to the prompt from this file.
- Keep the file outside the virtual environment, so reinstalling the package
  does not touch it.

### Transcription and document backends (optional)

Audio transcription and document text extraction are provided by a backend that follows the [backend API](backend-api.md), for example [audiodoc](https://github.com/WhlteAdmln/audiodoc). Each feature has its own base URL, so the two can use different backends; leave a base URL empty to disable its feature.

Voice messages, audio files and video notes are transcribed. A video note is handled as audio, so the LLM does not see its picture. A recording longer than 5 minutes is rejected.

| Setting | Default | Description |
| --- | --- | --- |
| `TRANSCRIPTION_BASE_URL` | empty | Base URL of the transcription backend, for example `http://127.0.0.1:8000`. Empty disables audio. |
| `TRANSCRIPTION_API_KEY` | empty | API key for audio requests, if the backend requires one. |
| `TRANSCRIPTION_TIMEOUT` | `180` | Audio request timeout in seconds. |
| `DOCUMENT_BASE_URL` | empty | Base URL of the document backend, for example `http://127.0.0.1:8000`. Empty disables documents. |
| `DOCUMENT_API_KEY` | empty | API key for document requests, if the backend requires one. |
| `DOCUMENT_TIMEOUT` | `300` | Document request timeout in seconds. |

The older `AUDIODOC_*` names are deprecated. Each one is read only when the new setting it maps to is not set at all; an empty new setting wins. When one of them still has a value, the bot and `bot-obormot config check` warn that it is deprecated.

| Setting | Default | Description |
| --- | --- | --- |
| `AUDIODOC_URL` | empty | Deprecated; fills both `TRANSCRIPTION_BASE_URL` and `DOCUMENT_BASE_URL`. |
| `AUDIODOC_AUDIO_KEY` | empty | Deprecated; fills `TRANSCRIPTION_API_KEY`. |
| `AUDIODOC_DOCUMENT_KEY` | empty | Deprecated; fills `DOCUMENT_API_KEY`. |
| `AUDIODOC_AUDIO_TIMEOUT` | `180` | Deprecated; fills `TRANSCRIPTION_TIMEOUT`. |
| `AUDIODOC_DOCUMENT_TIMEOUT` | `300` | Deprecated; fills `DOCUMENT_TIMEOUT`. |

## Home directory

| Setting | Default | Description |
| --- | --- | --- |
| `BOT_OBORMOT_HOME` | `~/bot-obormot` | Application home directory. It holds `.env` and `data/`; `install.sh` also puts the virtual environment there. The Docker image sets it to `/data` and installs the package into the system Python. |
