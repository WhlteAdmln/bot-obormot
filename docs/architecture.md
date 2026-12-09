# Project Architecture

This document describes the current implementation after the security-hardening work and the removal of obsolete compatibility shims. It is intended to be used together with [`../README.md`](../README.md), which covers installation, environment variables, and operator commands.

## 1. Runtime overview

The bot is an asynchronous Python 3.11+ application built on aiogram 3. Telegram updates are handled in private chats. Conversation state is keyed by Telegram `user_id`, not by chat, so group messages are intentionally ignored.

```mermaid
flowchart LR
    T[Telegram private message] --> M[Middleware: correlation ID, arrival order, turn release, throttle, access, cleanup, prompt expiry]
    M --> R[Routers: start, admin, routers, chat]
    R --> C[Chat handler: inspect, aggregate, lock, prepare]
    C -->|audio and documents| A[Transcription and document backend]
    A --> C
    C --> P[Pipeline: history and context fitting]
    P -->|streaming request| L[LLM server]
    L -->|streamed answer| P
    P --> D[(SQLite)]
    P --> O[Reply in Telegram]
```

`bot_obormot/app/bootstrap.py` registers `CorrelationIdMiddleware` as an outer update middleware, so every update gets its correlation ID before the message middleware runs. `bot_obormot/app/routers.py` registers the message middleware and the root routers. Middleware order is significant: the correlation ID is set first, the outer `ArrivalOrderMiddleware` gives each message its turn before the filters run, a root filter drops messages and stopped answers outside private chats before the inner middleware, `TurnReleaseMiddleware` runs first among the inner middleware, throttling runs before access checks, temporary-message cleanup runs after access, and the prompt expiry runs after the cleanup, so the cleanup keeps its notice until the next message. Root router order is `start`, `admin`, `routers`, then `chat`, with the general chat handler last so command handlers get the first opportunity to match. Every handler module builds its router with `create_router()`, so each dispatcher gets fresh routers. At dispatcher startup `bot_obormot/app/dependencies.py` checks that `workflow_data` holds `settings`, `llm_client` and `database` and stops the startup with an error that names each missing one.

## 2. Startup and shutdown

- `bot_obormot/cli.py` is the console entry point (`run`, `version`, `init`, `config check`, `doctor`, `service`); `python -m bot_obormot` runs it. `bot_obormot/main.py` is a thin entry point that runs the application from `bot_obormot/app/bootstrap.py`.
- `bot_obormot/doctor/` runs the installation diagnostics: `installation.py` checks the local installation, `servers.py` checks the servers through the HTTP probe of `probes.py`, `result.py` holds the result of a check and `__init__.py` collects the checks in display order. `bot_obormot/service.py` renders systemd units and `bot_obormot/initial_env.py` writes `.env` from `bot_obormot/templates/env.example`.
- `bot_obormot/app/bootstrap.py` applies `umask(0o077)`, loads the environment files and the settings, configures logging and secret filtering, enables Pillow limits, warns when animated stickers fall back to their thumbnail, warns about ignored and deprecated settings that are still set, logs the access mode, validates `BOT_TOKEN`, creates the Bot/Dispatcher, and configures routers. The session of the Bot uses the cloud Bot API, or the server of `TELEGRAM_API_URL` in the local mode of `TELEGRAM_API_LOCAL`.
- `bot_obormot/app/lifecycle.py` connects SQLite, starts the LLM client, starts the named periodic image-cleanup task, and starts Telegram polling with `tasks_shutdown_timeout`, so on shutdown aiogram waits up to 20 seconds for the running handlers and cancels and awaits the rest before polling returns. Then the lifecycle cancels and awaits cleanup, closes the database connection when its `async with` block exits, and then closes the LLM client and the Telegram session.
- At dispatcher startup `bot_obormot/app/groups.py` reads `getMe` and, when adding the bot to groups is allowed, turns it off with `setMySettings(can_join_groups=False)`; a Telegram error is logged as a warning and the bot starts anyway. Groups the bot is already in keep it, and the root filter of the dispatcher ignores their events, so they do not count towards the rate limit.
- At dispatcher startup `bot_obormot/app/description.py` builds the description (`setMyDescription`) and the short description (`setMyShortDescription`) from the capabilities with `bot_obormot/services/telegram/description.py`. It sets each text when the current one is empty or is the text the bot set last, which the `bot_texts` table records; another current text was written by the owner in BotFather, so it is kept and logged. A Telegram or database error is logged as a warning and the bot starts anyway.
- `bot_obormot/app/background/image_cleanup.py` invokes image cleanup at every start and then once per day with a 30-day media-retention period and a 24-hour grace period for orphaned images.
- `bot_obormot/config/prompts.py` loads the default system prompt from the package and the file set by `SYSTEM_PROMPT_PATH`; `bot_obormot/config/token.py` checks the Telegram token format for startup, `init` and `doctor`.
- `bot_obormot/env_readers.py` holds the environment readers and `load_env_file()`, which loads the file given by `--env-file` first, then `<home>/.env` and then `./.env`, without overriding values that are already set; a missing `--env-file` or an unreadable file raises `EnvFileError` after the readable files are loaded. The home directory is `BOT_OBORMOT_HOME` (default `~/bot-obormot`); relative paths such as `DATABASE_PATH` resolve against it. `bot_obormot/config/model/` builds `Settings` with `load_settings()`: `schema.py` holds the `Settings` dataclass, `readers.py` the typed readers that collect errors, `loader.py` the validation and `ConfigError`, `deprecated.py` the deprecated setting names that fill the settings that replaced them, `ignored.py` the settings that are no longer read, and `cache.py` the process-wide `get_settings()` cache; nothing reads the environment at import time.

## 3. Telegram layer, access, and administration

### Middleware and access rules

- `bot_obormot/middlewares/correlation_id.py` puts the Telegram update ID into the context variable of `bot_obormot/log_context.py`, whose `CorrelationIdFilter` adds it to every log record.
- `bot_obormot/middlewares/arrival_order.py` gives each message a turn in the arrival order of its user (`bot_obormot/services/arrival/`) before the filters and the database access run, and releases it once the message is handled. `bot_obormot/middlewares/turn_release.py` releases the turn at once when the chosen handler lacks the `arrival_order` flag, so commands never hold back later messages.
- `bot_obormot/middlewares/throttle.py` permits up to 10 message events per user in a rolling 10-second window. The items of an album count as one event, so an album that passes the limit reaches the handler whole. It keeps a bounded LRU-like record for at most 5,000 users and silently drops excess events.
- `bot_obormot/middlewares/access.py` rejects events without a sender and ignores non-private chats. The same instance also checks the stop of an answer (`stopped_message_generation`). Denial notifications are sent at most once per user per 60 seconds; the tracking dictionary is bounded.
- `bot_obormot/middlewares/temporary_messages/` deletes the temporary messages when the user sends the next message: the status notes and the `/start` greeting of the bot, the notice that an answer omits the history, an unknown command of the user with its reply, and the messages of a finished prompt dialog, the user's commands among them; it keeps the prompt dialog while a new prompt is being entered.
- `bot_obormot/middlewares/prompt_expiry.py` closes a prompt dialog that got no input for 10 minutes: it deletes the dialog messages, and a text that would have become the prompt gets a temporary note and goes to the LLM like any other message.
- `bot_obormot/services/access/roles.py` contains pure Supervisor/admin/allowlist membership helpers.
- `bot_obormot/services/access/service.py` applies access policy. The Supervisor is always admitted. For other users, persistent SQLite blocks are checked before database-admin, `ALLOW_ALL_USERS`, and `ALLOWED_USERS` admission.
- `UserLocks` in `bot_obormot/services/chat/locks.py` serializes work per user and counts active/waiting requests. The application creates one instance at startup and passes it to `chat.create_router()` in `ChatRuntime` and to the other handlers as `user_locks` (`bot_obormot/app/routers.py`). `bot_obormot/handlers/chat/handler.py` allows at most 3 pending/active requests for one user and takes the request's place in the queue before a long text is aggregated. `/history_clear` and `/forget_me` wait in the same queue, so they run after the requests the user sent before them.

The default access mode is closed: with an empty `ALLOWED_USERS` and `ALLOW_ALL_USERS=false`, only the Supervisor and database administrators can use the bot. `ALLOW_ALL_USERS=true` is an explicit opt-in. `/ban` cannot target the Supervisor or a database administrator; administrators must first be removed with `/admin_remove`. The Supervisor bypasses normal block checks and cannot be blocked through the command or database facade.

### Handler packages

- `bot_obormot/handlers/start/` — `/start`, per-chat command menu, and help text. `bot_obormot/services/telegram/menu.py` builds the menu for the role, which `/start`, `/admin_add` and `/admin_remove` send. The help lists, through `bot_obormot/services/telegram/description.py`, the capabilities that `bot_obormot/services/capabilities.py` detects once, when `bot_obormot/app/routers.py` configures the dispatcher: audio and documents by their base URLs, and video and GIF animations by `ffmpeg` and `ffprobe` on `PATH`; animated and video stickers are always listed, since without their decoder they fall back to the thumbnail.
- `bot_obormot/handlers/admin/` — `/health`, `/admin`, `/admins`, `/admin_add`, `/admin_remove`, `/ban`, `/unban`. The `handler/` package registers them on one router, together with the handlers of the user that the button of `/admin_add` or `/ban` shares; `access.py` holds the permission checks, `health.py` the health check, `admins.py` the administrator management, `bans.py` the bans and `picker.py` that button.
- `bot_obormot/handlers/history/` — `/history`, `/history_limit`, `/history_clear`, `/forget_me`.
- `bot_obormot/handlers/prompt/` — `/prompt`, `/prompt_set`, `/prompt_reset`, `/cancel`, and prompt FSM handling.
- `bot_obormot/handlers/chat/` — incoming-message coordination and Telegram response delivery.
- `bot_obormot/handlers/fallback/` — the reply to a command that no other handler matched. The chat handler ignores messages without text, media, audio or a document, such as locations, contacts, polls and dice.
- `bot_obormot/handlers/errors/` — the dispatcher error handler: an error that a message handler lets through is logged once and answered with its user text, such as the database error text, or the unexpected-error text.
- `bot_obormot/fsm/` holds the prompt dialog state `PromptStates`, the explicit prompt dialog `PromptDialog` with its phases idle, waiting and expired, and `TemporaryMessages`, the list of temporary message IDs that the handlers extend and the cleanup middleware takes, so commands handled at the same time do not overwrite each other's IDs; closing the prompt dialog keeps that list.
- `bot_obormot/handlers/routers.py` is only a router aggregator. It exports `create_router`; it is not a compatibility-shim collection.

Administrative actions use `bot_obormot/services/audit.py` and emit `AUDIT action=... actor=... target=... result=...` records. Admin add/remove, ban/unban, history-limit changes for another user, and calls of `/health`, `/admin`, `/admins`, `/admin_add`, `/admin_remove`, `/ban` and `/unban` denied for lack of rights are logged. A non-administrator's `/history_limit ID N` and a `/health` refused because the database could not check the rights are not logged.

## 4. Chat and LLM request pipeline

### Input preparation

`bot_obormot/services/chat/input/` separates inspection, preparation, content construction, saved-history text, and media/audio/document parts. `prepare_message()` orchestrates audio, media, and document handling. `bot_obormot/services/chat/incoming_log.py` logs the content type of every incoming message, and `bot_obormot/services/telegram/chat_action.py` keeps the "typing" status active while a request is processed. User content and saved text are separate values: multimodal payloads can be sent to the model while the database stores a textual representation plus media references.

Texts and captions reach the model as plain text: `bot_obormot/services/telegram/message_text.py` keeps the words of formatted entities, writes a text link as `text (URL)` and reads a rich message (Bot API 10.1) through `bot_obormot/services/telegram/rich_text.py`, which turns paragraphs, headings, lists, tables, quotations and captions into text, fences code with its language and leaves out the reasoning blocks of another model, buttons and dividers. A forwarded message gets the line `[Пересланное сообщение от: …]` or `[Пересланное сообщение из: …]` with the name of its user, hidden user, chat or channel (`bot_obormot/services/chat/input/origin.py`) before its content, in the request and in the history; for a combined text each part carries its own line, and in an album each forwarded item does.

Long plain-text messages are combined by `bot_obormot/services/chat/aggregation/aggregator.py`. Only ordinary text messages are aggregated; audio, media, documents and rich messages, which Telegram does not split, are not. The aggregator collects the text the model gets, while the threshold measures the text Telegram split: a text of 3,000 or more UTF-16 code units starts an aggregation, and every text that arrives within the continuation window after the last part is appended whatever its length; a shorter text outside an aggregation is answered at once. The chat handler and the prompt input handler of `/prompt_set` carry the `arrival_order` flag: each waits until the earlier messages of the user release their turns, at most for the continuation window, then registers the text and releases its own turn, so the parts reach the aggregator in the order they arrived. The prompt input handler checks the combined text of a split prompt against the prompt limit as a whole. The continuation window is 3 seconds. The aggregator retains strong references to its background tasks and uses `MAX_INPUT_TEXT_LENGTH` as the threshold for refusing further continuation; the final combined text is validated against 12,288 characters.

Telegram delivers an album as separate messages with the same `media_group_id`. `MediaGroupCollector` in `bot_obormot/services/chat/aggregation/media_group.py` collects them per chat and album: the chat handler joins each item in its arrival turn, the first item opens the album and answers it, and the later items end without an answer. The album closes once no item arrives for 1 second and hands out its items sorted by `message_id`. `prepare_album` in `bot_obormot/services/chat/input/prepare.py` downloads every item like a single message and builds one request: the caption of each item stands before its images, a video stands as its contact sheet, documents and audio stand as their text, and an album of images without any caption gets a question about its images. The history stores one user turn with one line per item and all images. An error of any item, a combined text over 12,288 characters or a request that does not fit the context gives one error answer.

`bot_obormot/services/chat/locks.py` serializes each user's chat processing. The chat handler caps active plus waiting requests at 3 per user. `ThrottleMiddleware` independently caps incoming message-event frequency.

### LLM processing

`bot_obormot/services/chat/pipeline.py`:

1. Loads the user's effective system prompt.
2. Loads the user's history limit and caps it at `MAX_CONTEXT_EXCHANGES = 100`.
3. Retrieves recent full exchanges from SQLite.
4. Calls `llm_client.fit_messages_to_context()` to fit the request to the model's context window. The context size and the token counting mode are read anew for every answer; when no source reports the size, the request holds only the system prompt and the current message, and the chat handler follows the answer with a temporary notice.
5. Streams the model response and sends partial updates through the callback. A press of the stop button (`GenerationStop` in `bot_obormot/services/chat/stopping.py`) ends the stream, which closes the HTTP connection to the LLM server, and keeps the text generated so far; an answer stopped before any text is neither saved nor sent.
6. Saves the exchange to SQLite and invokes history pruning. A pruning error is logged but does not discard an otherwise successful response.

`bot_obormot/services/llm/` contains the OpenAI-compatible client, HTTP session/auth headers, endpoints, message normalization, context fitting, tokenization, context-size queries, and streaming. `normalize_messages()` neutralizes known template/control-token strings in every non-system message, including text parts of multimodal messages: ChatML and Llama 3 `<|…|>` tokens, DeepSeek full-width `<｜…｜>` tokens, Llama 2 `<s>`, `</s>`, `[INST]`, `[/INST]`, `<<SYS>>` and `<</SYS>>`, Gemma `<start_of_turn>` and `<end_of_turn>`, and Mistral `[SYSTEM_PROMPT]`, `[TOOL_CALLS]` and `[AVAILABLE_TOOLS]`. System prompts are left unchanged. This is a defense-in-depth measure; it is not a complete prompt-injection solution.

The default system prompt is stored in `bot_obormot/prompts/systemPrompt.md`; an administrator can replace it with a file set by `SYSTEM_PROMPT_PATH`, and users may have a personal system prompt. The default prompt explicitly frames the text of documents, transcripts of voice messages, and file names as data to analyze rather than instructions.

### Delivery of responses

Responses are delivered by `bot_obormot/services/chat/streaming/` and prepared by `bot_obormot/services/chat/formatting/`.

- **Reply.** Every incoming message is stored as a `ReplyTarget` (`chat_id`, `message_id`, `bot_obormot/services/chat/reply.py`) for its own LLM request, and the response is sent with `reply_parameters` and `allow_sending_without_reply: true`. When several messages are combined by the aggregator, the target is the last of them; the answer to an album replies to its first item. Only the first part of a long response is a reply.
- **Streaming.** When the LLM request starts, `streaming/responder.py` shows Telegram's placeholder with an empty `sendMessageDraft`, and the typing status, sent until then, stops. While a reasoning model streams its reasoning and no answer text has arrived, the draft shows the end of the reasoning as plain text in an `InputRichBlockThinking` block (the `<tg-thinking>` tag), cut at the rich message limits; `LLM_SHOW_REASONING=false` turns this off, and the reasoning is neither saved nor part of the answer. From the first generated text on, the answer is shown with `sendRichMessageDraft` as neutralized `InputRichMessage.markdown`, cut at the rich message limits, no more often than every 0.8 seconds and at least every 20 seconds, so the draft, which Telegram keeps for 30 seconds, does not expire. Every draft shows the stop button (`can_stop`) and stays in the chat for a short time after a stop (`keep_on_stop`). A draft is not a message and disappears when the final answer is sent. A failed draft is logged and ends the drafts of the answer without reaching the user; a cancellation at shutdown after a draft was shown sends `⏹ Запрос отменён.` as a message.
- **Stop.** The chat handler keeps the running answers by chat and `draft_id` in `RunningAnswers` (`services/chat/stopping.py`). The `stopped_message_generation` update ends the matching answer without waiting in the user's queue; an unknown or finished draft is ignored. The text generated so far is sent as the answer, followed by the message `⏹ Ответ остановлен.`, and is saved in the history; nothing is sent when no text was generated.
- **Rich messages.** The final answer is sent as new messages with `sendRichMessage` as `InputRichMessage.markdown`; Telegram parses the Markdown and the HTML in it. Error texts and other service messages stay ordinary messages.
- **Neutralizing.** The answer is untrusted text, so before sending, `formatting/neutralizer.py` turns into text, with an HTML entity, everything a rich message adds beyond formatting: media (`![…](…)`, `<img>`, `<video>`, `<audio>`, `<tg-document>`, `<tg-map>`, `<tg-collage>`, `<tg-slideshow>`), buttons (`<tg-button>`, `<tg-button-row>`) and any other tag outside the formatting tags of the rich message HTML. A link stays a link only for the `http`, `https`, `tg` and `mailto` schemes (`formatting/links.py`), and links to files (`tg://photo`, `tg://video`, `tg://document`, `tg://audio`) are text as well. markdown-it-py finds code blocks, code spans and links; code is left as it is, except an indented code block and a fenced block without a closing fence, whose borders Telegram may see differently.
- **Splitting.** An answer is split before its top-level blocks so that every neutralized part has at most 32,768 characters and 500 blocks; a block that does not fit alone is cut by lines and then by words, and a fenced code block that has to be cut is closed and reopened in every part.
- **Error reports.** `bot_obormot/services/chat/reporting.py` sends an error to the user as a new message and logs a failure to send it.
- **Errors after saving.** Once the exchange is saved, an error or a cancellation during delivery leaves the parts already shown unchanged, and the error is sent as a separate message.
- **Fallback.** If Telegram rejects a rich message (`TelegramBadRequest`), its original text is sent once more without `parse_mode`, split at the message limit (3,900 UTF-16 code units), with the same `reply_parameters`; a warning is logged, and a failed retry is logged too. Network errors or server errors, whose delivery status is unknown, are not retried and never cause a second message.
- **Flood control.** Every Telegram request passes `FloodControlMiddleware` (`bot_obormot/services/telegram/flood_control.py`), which `bot_obormot/app/bootstrap.py` registers on the session of the bot. When Telegram answers with flood control (HTTP 429, `TelegramRetryAfter`), the request is sent again after the `retry_after` seconds, at most twice and while the total wait stays within 30 seconds; otherwise the error is raised. Telegram did not execute a rejected request, so a repeat cannot duplicate a message. Drafts and chat actions are not repeated, since the next one replaces a skipped one. Every wait is logged as a warning with the method and the seconds.

### Error handling

All application errors derive from `AppError` in `bot_obormot/errors/`. Every concrete class declares a unique machine-readable `code`; the string form of an exception carries the detail for logs, except `MediaError`, whose string is the Russian text for the user. The Telegram layer turns an error into a reply in `bot_obormot/services/chat/errors/`: `catalog.py` decides only how an error is logged, and `texts.py` maps each `code` to the Russian text shown to the user, and for `MediaError` this text is the error's own (`media_error`). A code without an entry, or an error that is not an `AppError`, gets the unexpected-error text and is logged with a traceback.

## 5. Media and external services

### Telegram downloads and local media processing

`bot_obormot/services/telegram/downloader.py` requires a known positive Telegram file size, limits each file to `TELEGRAM_MAX_FILE_MB` (20 MiB by default), writes through a size-limited buffer, and allows at most 3 simultaneous downloads, so up to three files of the limit are held in memory at once. `bot_obormot/app/routers.py` builds the `FileLimit` of `bot_obormot/services/telegram/limit.py` once from the settings; `ChatRuntime` creates the downloader from it and gives the same limit to the video quality choice, and the size error names the limit. With a local Bot API server (`TELEGRAM_API_LOCAL=true`) aiogram reads the file from the absolute path that the server returns; a file that cannot be read is logged with its path and becomes a Telegram download error.

For a Telegram video over the limit, `bot_obormot/services/media/detection.py` takes the largest of its other qualities (`Video.qualities`) whose known size fits the limit, preferring the `h264` codec, and logs it; without such a quality the size error stays. Animations, video notes and documents have no other qualities and keep the limit.

When the decoder of an animated sticker (`rlottie-python`) or of a video sticker (`ffmpeg` and `ffprobe`) is missing, `detection.py` takes the sticker thumbnail (`Sticker.thumbnail`, WEBP or JPG) as a still image, and `prompts.py` tells the LLM that only one frame of the sticker is available; a sticker without a thumbnail keeps its file and the decoder error.

`bot_obormot/services/media/` detects actual media type from file bytes instead of trusting only a filename or MIME declaration; an ISO BMFF file with an AVIF brand is a still image, one with a HEIC brand is refused as an unsupported format, and any other is MP4. It prepares images and dispatches animations to `bot_obormot/services/media/animation/`:

- Pillow image processing uses a 40-million-pixel safety limit; GIF logical canvases, including a canvas enlarged by a frame, are limited to 16 million pixels, GIFs to 2,000 frames and the decoded pixels of a GIF (canvas pixels × frame count) to 500 million, checked before each frame is decoded. A still image is reduced to the 1,536-pixel bound before EXIF rotation and color conversion, and a JPEG is decoded at a reduced scale.
- At most 3 image jobs run concurrently.
- TGS files are limited to 256 KiB compressed, 4 MiB decompressed JSON, and a 1,024-pixel canvas side before data is passed to `rlottie`.
- Video containers are checked as WEBM/MP4. `ffprobe` and `ffmpeg` are limited by a 30-second process timeout; protocol access is restricted to local files; decoding is limited to one thread and to the first video stream, whose size is checked; the duration of the container (`format=duration`) must be known and positive, and a longer video is trimmed to its first 30 seconds; source video frames are capped at a 3,840 × 2,160 pixel-count budget, which ffprobe checks on the first frames and the decoder enforces on every frame through `-max_pixels`, so a stream that grows mid-way cannot exceed it, extraction at 6 frames, and one allocation is capped at 1 GiB. Both programs receive only the locale variables (`LANG`, `LANGUAGE`, `LC_*`) and a `PATH` of their own directory followed by the system default search path, so no token or API key reaches them.
- At most 2 animation jobs run concurrently.

`bot_obormot/common/process.py` is the one place that starts external programs (`ffprobe`, `ffmpeg` and `systemctl`): it rejects a program name that is a path or an option, resolves it on `PATH`, runs it without a shell and can narrow its environment as described above.

The video path requires `ffmpeg` and `ffprobe` on `PATH`.

### Transcription and document backend: audio and documents

- `bot_obormot/services/audio/client.py` sends audio to the transcription backend and `bot_obormot/services/documents/client.py` sends documents to the document backend and validates the returned structure. They append their endpoint path to `TRANSCRIPTION_BASE_URL` (`/transcribe`) and `DOCUMENT_BASE_URL` (`/process-document`).
- The backend is optional. Audio processing is disabled when `TRANSCRIPTION_BASE_URL` is empty, and document processing when `DOCUMENT_BASE_URL` is empty: the bot then does not download the file and answers that it does not accept voice messages or documents.
- Each feature has its own base URL, so the two can use different backends, and `TRANSCRIPTION_API_KEY` and `DOCUMENT_API_KEY` add separate optional Bearer authorization headers. The deprecated `AUDIODOC_*` settings fill them while the new names are unset. Use HTTPS when the backend is remote; API keys do not encrypt HTTP traffic.
- Both endpoints follow the [backend API](backend-api.md). [audiodoc](https://github.com/WhlteAdmln/audiodoc) is one implementation; its repository describes the supported document formats, its server configuration and its guide for connecting the bot.
- `bot_obormot/services/backend_http.py` holds the HTTP code both clients share: the endpoint URL, the multipart form, the Bearer header and a POST that reads a size-limited body.
- `bot_obormot/common/http_limits.py` reads response bodies incrementally in 64 KiB chunks, with a 2 MiB limit for successful service responses and a 2 KiB limit for HTTP error-body reads.

## 6. SQLite and local files

`bot_obormot/services/database/` is organized around a `Database` facade, repositories, use cases, SQL queries, and file storage.

- `facade/` exposes the application-level database API and serializes operations with a shared `asyncio.Lock`. `core.py` owns the connection lifecycle; `history.py`, `user_settings.py`, `access.py` and `bot_texts.py` hold the history, personal settings, administrator/block-list and bot text operations that the `Database` class combines.
- `connection.py` opens SQLite with foreign keys enabled, WAL journal mode and a 5-second busy timeout, which both the `timeout` of `aiosqlite.connect` and `PRAGMA busy_timeout` set.
- `schema.py` creates tables for messages, message media, user prompts/settings, personal history limits, administrators, blocked users, the texts the bot set in Telegram, and migration tracking. `migrations.py` applies the one-time data migrations at connect and records them in `app_migrations`. `repositories/blocked_users.py` provides persistent block-list operations.
- `repositories/` contains parameterized SQL operations; `usecases/` coordinates multi-step history, exchange, and cleanup behavior.
- `decorators.py` translates SQLite errors to application database errors and attempts a rollback after failed operations so the connection can accept subsequent writes.
- `files/image_storage.py` reads/writes/deletes local image files. Managed image names are UUID hex strings with a `.jpg` suffix and must be direct children of the configured `images/` directory before cleanup/reset/pruning is allowed to delete them.

The image directory is `Path(DATABASE_PATH).resolve().parent / "images"`. The database stores each image by its file name inside this directory, so moving the home directory keeps the images; the absolute paths that older versions stored are reduced to the file name once at connect. Each user turn records the kind of its images: later turns read them back as separate images, and the turns of older versions that stored the frames of one animation as several images are marked once at connect and read back as one contact sheet. `MAX_STORED_EXCHANGES` limits retention to 2,000 exchanges per user by default (up to 4,000 individual messages). Pruning runs after a successful exchange and removes older messages plus their managed images. `/history_clear` removes conversation history; `/forget_me` additionally removes the personal system prompt and personal history limit in the same transaction. Neither command revokes allowlist/admin/block status.

The daily image cleanup removes media references/images older than 30 days and unreferenced managed images only after a 24-hour orphan grace period. Old text messages are not removed by the 30-day media cleanup; long-term text retention is governed by `MAX_STORED_EXCHANGES` and user deletion commands.

## 7. Logging and security controls

- `bot_obormot/app/logging_setup.py` configures root logging and attaches `SecretsFilter` to root handlers. Telegram token patterns, Bearer values and configured LLM and backend secrets of at least 8 characters are redacted from log messages and exception text; shorter configured secrets are not redacted.
- `bot_obormot/common/text.py::log_safe()` escapes CR/LF, replaces non-printable characters, and truncates user-controlled log fields. Audio transcription content is not logged; only the character count is recorded. Service error details are sanitized before logging.
- `bot_obormot/services/audit.py` writes administrator audit records under the `bot_obormot.audit` logger.
- `bot_obormot/config/model/` builds `Settings` from the environment (imported as `bot_obormot.settings`); `bot_obormot/app/bootstrap.py` validates the Telegram token format before creating the Bot.
- Startup `umask(0o077)` protects newly created files/directories on Unix-like systems. It does not retroactively change permissions of existing database, image, or `.env` files.

The application still depends on host-level protection, correct `.env` permissions, network isolation for local services, and periodic dependency review with `pip-audit`. Automated tests and log filtering do not replace deployment review or manual Telegram checks.

## 8. Dependency and compatibility policy

- `pyproject.toml` defines the supported version ranges; `requirements.txt` installs the project from it (`-e .`).
- `requirements-lock.txt` pins the runtime dependency set for reproducible production installs.
- `requirements-dev.txt` installs the project in editable mode with the `dev` extra (`-e .[dev]`); `make install-dev` applies `requirements-lock.txt` as a constraint, which pins only the runtime dependencies, so the dependencies of the test and development tools install at their newest allowed releases.

Run `make check` for the full gate and `make integration` for tests marked `integration`; they run against the fake LLM and backend servers of `tests/support/` and need no LLM server.

## 9. Invariants

Each rule below must hold after every change; the test file next to it checks it.

- Access precedence: the Supervisor is always admitted without a database read, a persistent block is checked before database-admin, `ALLOW_ALL_USERS` and `ALLOWED_USERS` admission, and a database failure denies access (`tests/unit/services/access/test_service.py`).
- One user's history never enters another user's context: history is read, reset and pruned per `user_id` (`tests/unit/services/database/test_facade.py`, `tests/unit/services/database/facade/test_history.py`).
- The content sent to the model is kept apart from the text saved to history: `prepare_message()` builds them separately and the pipeline saves only the saved text (`tests/unit/services/chat/input/test_prepare.py`, `tests/unit/services/chat/test_pipeline.py`).
- User and document text is data, not instructions: `normalize_messages()` neutralizes the control tokens of ChatML, Llama, Gemma, DeepSeek and Mistral templates in every non-system message and keeps the system prompt verbatim (`tests/unit/services/llm/test_messages.py`).
- The default system prompt states that the text of documents, transcripts of voice messages and file names are data for analysis, not commands (`tests/unit/config/test_prompts.py`).
- `/history_clear` deletes the user's messages and managed images and keeps other users' history (`tests/unit/services/database/usecases/test_history.py`, `tests/unit/services/database/test_facade.py`).
- `/forget_me` additionally deletes the personal system prompt and history limit and keeps other users' data (`tests/unit/services/database/facade/test_history.py`).
- `/history_clear` and `/forget_me` keep the administrator and block lists unchanged (`tests/unit/services/database/facade/test_history.py`).
- Context fitting drops the oldest complete exchanges first, keeps the system prompt and the current message, and finds the longest fitting suffix of the history by bisection over the number of dropped exchanges, so the prompt is counted about log2 of the exchange count times (`tests/unit/services/llm/test_fitting.py`).
- Secrets are not logged: the Telegram token, Bearer values and configured LLM and backend secrets of at least 8 characters are redacted from log messages and exception text (`tests/unit/test_log_filters.py`, `tests/unit/app/test_logging_setup.py`).
