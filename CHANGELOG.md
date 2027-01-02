# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- [#514](https://github.com/WhlteAdmln/bot-obormot/issues/514) The LLM receives the original Telegram message timestamp in its system prompt as UTC metadata, and aggregated messages use the timestamp of their last item.
- [#500](https://github.com/WhlteAdmln/bot-obormot/issues/500) `TELEGRAM_MAX_FILE_MB` sets the largest file the bot downloads, up to 2000 MB with a local Bot API server, and the size error names it.
- [#493](https://github.com/WhlteAdmln/bot-obormot/issues/493) `bot-obormot doctor` checks that the LLM server reports its context size, and warns when the bot would answer without history.
- [#499](https://github.com/WhlteAdmln/bot-obormot/issues/499) `TELEGRAM_API_URL` and `TELEGRAM_API_LOCAL` connect the bot to a self-hosted Telegram Bot API server, and `bot-obormot doctor` checks it with `getMe`.
- [#417](https://github.com/WhlteAdmln/bot-obormot/issues/417) The LLM gets the addresses of text links, the origin of forwarded messages and the text of rich messages, such as a forwarded answer of another AI bot.
- [#416](https://github.com/WhlteAdmln/bot-obormot/issues/416) `/admin_add` and `/ban` without an ID show a button that chooses the user from the chats of the administrator, and the reply names the chosen user.
- [#415](https://github.com/WhlteAdmln/bot-obormot/issues/415) At every start the bot sets its Telegram description and short description from the enabled capabilities, unless the owner wrote another text in BotFather.
- [#414](https://github.com/WhlteAdmln/bot-obormot/issues/414) An animated or video sticker reaches the LLM by its thumbnail when its decoder is missing, and `/start` always lists stickers.
- [#413](https://github.com/WhlteAdmln/bot-obormot/issues/413) A Telegram video over 20 MB is analyzed through the largest of its other qualities that fits the limit, preferring the h264 codec.
- [#412](https://github.com/WhlteAdmln/bot-obormot/issues/412) After `/prompt_set` Telegram opens the reply field with a short hint, and the prompt is taken whether or not it is sent as a reply.
- [#366](https://github.com/WhlteAdmln/bot-obormot/issues/366) Prompt input ends after 10 minutes without input and on `/start` and `/forget_me`, and a later text goes to the LLM with a note that the input expired instead of becoming the prompt.
- [#410](https://github.com/WhlteAdmln/bot-obormot/issues/410) At every start the bot turns off adding it to groups, since it answers only in private chats, and aiogram 3.34 is the lowest supported version.
- [#409](https://github.com/WhlteAdmln/bot-obormot/issues/409) A Telegram request rejected by flood control is sent again after the wait Telegram asks for, at most twice and within 30 seconds, so an answer, a command reply or a service message no longer fails on a short limit.
- [#408](https://github.com/WhlteAdmln/bot-obormot/issues/408) While a reasoning model thinks, the answer draft shows its reasoning until the answer starts, and `LLM_SHOW_REASONING=false` turns this off.
- [#407](https://github.com/WhlteAdmln/bot-obormot/issues/407) A stop button on the answer draft ends the generation, and the text written so far is sent with a note and saved in the history.

### Changed

- [#506](https://github.com/WhlteAdmln/bot-obormot/issues/506) `bot_obormot/doctor.py` is split into the package `bot_obormot/doctor/` with modules for the probes, the installation checks and the server checks, and its tests mirror the new modules.
- [#411](https://github.com/WhlteAdmln/bot-obormot/issues/411) Temporary messages and the messages of the prompt input are deleted with one `deleteMessages` request per 100 messages, and one by one only when Telegram rejects the request.
- [#381](https://github.com/WhlteAdmln/bot-obormot/issues/381) While the model writes, the answer is shown as a formatted Telegram draft from the first text on, and the final answer arrives as a new rich message instead of an edit of a streamed message.
- [#406](https://github.com/WhlteAdmln/bot-obormot/issues/406) Shutdown waits for the running handlers through the `tasks_shutdown_timeout` of aiogram, and the own `UpdateTaskMiddleware` is removed.
- [#352](https://github.com/WhlteAdmln/bot-obormot/issues/352) LLM answers arrive as Telegram rich messages of up to 32,768 characters with headings, tables, task lists and formulas, media, buttons and links to files or other schemes are shown as text, and the own MarkdownV2 converter, HTML sanitizer and format detection are removed.
- [#392](https://github.com/WhlteAdmln/bot-obormot/issues/392) The tests of `run_application` live in `tests/unit/app/test_lifecycle.py`, the test file that mirrors `bot_obormot/app/lifecycle.py`.

### Fixed

- [#481](https://github.com/WhlteAdmln/bot-obormot/issues/481) Video frame extraction uses `-/filter:v` instead of the removed `-filter_script:v`, so FFmpeg 9 extracts frames from videos, video stickers and MP4 animations.
- [#436](https://github.com/WhlteAdmln/bot-obormot/issues/436) AVIF, HEIC and HEIF documents without an image MIME type are routed through the image pipeline by their file extensions.
- [#520](https://github.com/WhlteAdmln/bot-obormot/issues/520) `doctor` no longer places an invalid `BOT_TOKEN` into the getMe request path, so a token with a space or a control character fails the check instead of an `InvalidURL` traceback that showed the bot token.
- [#501](https://github.com/WhlteAdmln/bot-obormot/issues/501) The settings reject a base URL that contains a space or a control character, so `config check`, `doctor` and the bot report one configuration error that names the setting instead of a traceback that could show the bot token.
- [#492](https://github.com/WhlteAdmln/bot-obormot/issues/492) The bot reads the context size and the token counting mode before every answer, waits for a model that llama.cpp router mode loads, and answers without history with a notice when the server reports no context size.
- [#376](https://github.com/WhlteAdmln/bot-obormot/issues/376) The contributing guide says that Renovate updates Python and the image base only through image digests, the changelog dates of 0.2.0, 0.2.1 and 0.2.2 are their release dates, and the nightly apt cache no longer fails when every package is already installed.
- [#375](https://github.com/WhlteAdmln/bot-obormot/issues/375) The history saves a document name without square brackets and line breaks, as the LLM request sends it, and `doctor` sends no `Authorization` header to the LLM server for `LLM_API_KEY=not-needed`, as the bot does.
- [#374](https://github.com/WhlteAdmln/bot-obormot/issues/374) A GIF sent as a Telegram animation is no longer refused as a type mismatch, a video whose frames grow mid-stream can no longer make ffmpeg take gigabytes of memory, upload file names reach the backends as UTF-8 text without a path, and reading old animation history and the orphan image cleanup no longer block other users.
- [#373](https://github.com/WhlteAdmln/bot-obormot/issues/373) `/prompt` fits a prompt of emoji into one Telegram message, `/admin_add` and `/admin_remove` update the command menu of the target user, and commands sent almost at once no longer leave their replies in the chat.
- [#372](https://github.com/WhlteAdmln/bot-obormot/issues/372) The `latest` image that Compose pulls is the newest stable release instead of the newest `main`, the systemd unit starts from a home with a space, `service uninstall` refuses an enabled unit, the user unit no longer waits for a network target it cannot see, and the installer explains a failure to create a directory under the root.
- [#371](https://github.com/WhlteAdmln/bot-obormot/issues/371) The contributing and architecture guides say that the lock pins only the runtime dependencies, that Renovate regenerates it without the release age cutoff and that the repository has no `.gitattributes`, and the READMEs keep every paragraph and list item on one line.
- [#370](https://github.com/WhlteAdmln/bot-obormot/issues/370) The backend API description allows two backends, a 2 MiB response, a `null` transcription text, video notes and redirects of the uploads as the clients handle them.
- [#369](https://github.com/WhlteAdmln/bot-obormot/issues/369) The architecture guide describes the image cleanup at start, the deprecated and ignored settings modules, the messages the cleanup middleware deletes, the unknown command reply, the aggregation of later parts, the user text of media errors, the trimming of long videos and the SQLite busy timeout.
- [#368](https://github.com/WhlteAdmln/bot-obormot/issues/368) The README and the security guide describe how Compose reaches servers on the host, that the health check skips the network, lingering for the user unit and the account, home and command of the system unit.
- [#367](https://github.com/WhlteAdmln/bot-obormot/issues/367) The configuration and security guides and the `.env` templates describe which configuration errors show the rejected value, which images are stored and for how long, `DATABASE_PATH` under `docker run --env-file`, the probes of `LLM_TOKEN_COUNTING=auto`, `LLM_API_KEY=not-needed`, the 5-minute audio limit and video notes.
- [#365](https://github.com/WhlteAdmln/bot-obormot/issues/365) The repository checks catch `unittest.mock` and `time.sleep` used through a module alias and the `mocker` fixture in `usefixtures`, read fenced code blocks as CommonMark does, keep underscores in heading anchors, and the PR size report accepts a tab in a file name.
- [#364](https://github.com/WhlteAdmln/bot-obormot/issues/364) `/start` lists only the enabled capabilities, and the history limit texts of `/start` and `/history` say that at most 100 exchanges are sent.
- [#363](https://github.com/WhlteAdmln/bot-obormot/issues/363) The error output of ffprobe and ffmpeg and an invalid LLM stream chunk are escaped and cut to 300 characters before they reach the log.
- [#451](https://github.com/WhlteAdmln/bot-obormot/issues/451) A message exchange cancelled while it saves an image waits for the write to end and removes the file before the cancellation propagates.
- [#450](https://github.com/WhlteAdmln/bot-obormot/issues/450) A message exchange cancelled while it starts its transaction ends that transaction before the cancellation propagates, and a transaction it did not open stays untouched.
- [#362](https://github.com/WhlteAdmln/bot-obormot/issues/362) A database write cancelled midway, for example at shutdown, rolls back its transaction and removes the images it saved before the cancellation propagates.
- [#361](https://github.com/WhlteAdmln/bot-obormot/issues/361) A configuration error, including a `BOT_TOKEN` of an invalid format, ends `run` with exit status 2, and the systemd unit does not restart the bot after this status.
- [#360](https://github.com/WhlteAdmln/bot-obormot/issues/360) Messages outside private chats no longer count towards a user's rate limit, so activity in a group the bot is in does not drop the user's private messages.
- [#359](https://github.com/WhlteAdmln/bot-obormot/issues/359) `/ban` and `/admin_add` check the other role and write in one database transaction, so concurrent commands can no longer make a user both an administrator and blocked.
- [#358](https://github.com/WhlteAdmln/bot-obormot/issues/358) `/prompt` during prompt input no longer leaves the `/prompt_set` command and the input instructions in the chat, since they are deleted with the next message like the other dialog messages.
- [#357](https://github.com/WhlteAdmln/bot-obormot/issues/357) Audit records of administrator actions are written whatever `LOG_LEVEL` is, so `WARNING` and above no longer drop them.
- [#356](https://github.com/WhlteAdmln/bot-obormot/issues/356) An empty setting takes its default, and `config check`, `doctor` and the bot reject a base URL without an `http` or `https` scheme and a host and an unknown `LOG_LEVEL` instead of accepting them.
- [#355](https://github.com/WhlteAdmln/bot-obormot/issues/355) A missing `--env-file` and an unreadable environment file stop `run` and `config check` with a one-line error, `doctor` checks every environment file the bot loads and takes `--env-file`, and `init` names a home that is not a directory.
- [#354](https://github.com/WhlteAdmln/bot-obormot/issues/354) A document of up to 8,028 characters is accepted with any caption and the too-long text names this limit, a document without text gets its own answer, and an unreadable backend response is no longer logged with an invented HTTP status.
- [#353](https://github.com/WhlteAdmln/bot-obormot/issues/353) An image over the resolution limit gets the resolution text instead of the generic processing error, an AVIF image is processed, and a HEIC image gets a text that names the unsupported format.
- [#425](https://github.com/WhlteAdmln/bot-obormot/issues/425) The photos of an album stay separate images in later turns of the history, and only the animation frames that older versions stored as several images become one contact sheet.
- [#405](https://github.com/WhlteAdmln/bot-obormot/issues/405) An album gets one answer: its items reach the LLM in one request with the caption, in album order, the history stores one user turn, and the throttle counts the album as one event.
- [#351](https://github.com/WhlteAdmln/bot-obormot/issues/351) Long HTML answers are split at blank lines, line breaks or spaces, every part and its plain fallback stay within the Telegram limit, tags inside `<pre>` and `<code>` count as text, and parts without visible text are not sent.
- [#350](https://github.com/WhlteAdmln/bot-obormot/issues/350) `doctor` reports an invalid URL as a failure instead of crashing, warns instead of failing when the LLM server has no `/models`, and checks that the database directory is writable.
- [#349](https://github.com/WhlteAdmln/bot-obormot/issues/349) A command that fails, for example on a database error, answers with the database error text or the unexpected-error text instead of giving no reply, and the error is logged once.
- [#348](https://github.com/WhlteAdmln/bot-obormot/issues/348) A `MAX_HISTORY_EXCHANGES` below 30 also caps the default history limit and the limit a regular user can set, so `/history_limit` no longer fails without a reply.
- [#347](https://github.com/WhlteAdmln/bot-obormot/issues/347) The release build finds the source distribution root from the built archive, so prereleases such as `0.2.0-rc.1` and `make build` without `VERSION` build again, and the release workflow rejects a version that is not a Python package version.
- [#346](https://github.com/WhlteAdmln/bot-obormot/issues/346) `service install` writes a unit that starts the `bot-obormot` of the installation that ran it and refuses when that program is missing, so a source install no longer gets a unit with a missing program.
- [#345](https://github.com/WhlteAdmln/bot-obormot/issues/345) The coverage gate measures functions whose lines contain `...`, since only stub bodies are excluded from the coverage report.
- [#344](https://github.com/WhlteAdmln/bot-obormot/issues/344) The database stores images by their name inside the images directory and migrates the absolute paths of earlier versions, so moving the home directory no longer deletes the images of the history.
- [#343](https://github.com/WhlteAdmln/bot-obormot/issues/343) A network error or timeout while downloading a file from Telegram asks the user to send the file again instead of reporting an unexpected error.
- [#342](https://github.com/WhlteAdmln/bot-obormot/issues/342) Shutdown waits up to 20 seconds for the running handlers and cancels the rest before it closes the database, the LLM client and the Telegram session, so an answer that is still streaming is finished instead of failing on a closed resource.
- [#341](https://github.com/WhlteAdmln/bot-obormot/issues/341) `/cancel` outside the prompt dialog says there is nothing to cancel, and text that only starts with a slash goes to the LLM, or becomes the prompt during prompt input, instead of getting "Access denied".
- [#340](https://github.com/WhlteAdmln/bot-obormot/issues/340) The parts of a prompt that Telegram split into several messages are combined in the order they arrived and checked as one prompt, so no part of a prompt over the limit is saved.
- [#386](https://github.com/WhlteAdmln/bot-obormot/issues/386) The parts of a long text reach the aggregator in the order they arrived, so a later part that overtakes the first one is still combined with it.
- [#339](https://github.com/WhlteAdmln/bot-obormot/issues/339) `LLM_TIMEOUT` limits the wait for the connection and between streamed parts of the answer, so a long answer that keeps streaming is no longer cut off.
- [#338](https://github.com/WhlteAdmln/bot-obormot/issues/338) An error or a cancellation after the answer was saved no longer replaces the delivered parts, and the error is sent as a separate message.
- [#337](https://github.com/WhlteAdmln/bot-obormot/issues/337) A GIF frame that enlarges the canvas past the GIF limits is refused as too large before it is decoded.
- [#336](https://github.com/WhlteAdmln/bot-obormot/issues/336) `/history_clear` and `/forget_me` run after the user's earlier requests, and `/forget_me` deletes the history, the prompt and the limit in one transaction.
- [#335](https://github.com/WhlteAdmln/bot-obormot/issues/335) Images in the history no longer make every request fail the context check, since old exchanges with images are dropped until the request fits.

### Removed

- [#381](https://github.com/WhlteAdmln/bot-obormot/issues/381) `LLMClient.count_text_tokens` and the `count_text_tokens` function of the tokenizer are removed, since the answer preview no longer counts tokens.
- [#381](https://github.com/WhlteAdmln/bot-obormot/issues/381) The `status` parameter of `handle_chat_error` and `report_error` and the `safe_edit` helper are removed, since an error is always sent as a new message.

## [0.4.0] - 2026-12-01

### Added

- [#242](https://github.com/WhlteAdmln/bot-obormot/issues/242) `TRANSCRIPTION_BASE_URL`, `TRANSCRIPTION_API_KEY`, `TRANSCRIPTION_TIMEOUT`, `DOCUMENT_BASE_URL`, `DOCUMENT_API_KEY` and `DOCUMENT_TIMEOUT` configure audio and documents separately, and `doctor` checks each configured base URL.
- [#241](https://github.com/WhlteAdmln/bot-obormot/issues/241) `docs/backend-api.md` and `docs/backend-api.openapi.json` describe the requests the bot sends to the transcription and document backend and the responses it accepts, and the contract tests check the bot against them instead of a copy of the audiodoc contract.
- [#225](https://github.com/WhlteAdmln/bot-obormot/issues/225) `normalize_messages()` also neutralizes the full-width `<｜…｜>` control tokens of DeepSeek and the `[SYSTEM_PROMPT]`, `[TOOL_CALLS]` and `[AVAILABLE_TOOLS]` tokens of Mistral in non-system messages.
- [#232](https://github.com/WhlteAdmln/bot-obormot/issues/232) Tests check that a message after the expired window completes the previous aggregation and is returned on its own, and that a failed wait releases the collected text and forgets the aggregation.
- [#231](https://github.com/WhlteAdmln/bot-obormot/issues/231) Tests check that `safe_edit` edits with and without HTML formatting, ignores the "message is not modified" error and re-raises other Telegram errors, and that `report_error` sends the error text and logs a failed status edit.
- [#233](https://github.com/WhlteAdmln/bot-obormot/issues/233) Tests check that `sanitize_html` keeps Telegram and numeric entities, decodes other named entities, escapes unknown ones, and keeps custom emoji and expandable blockquotes only with valid attributes.
- [#230](https://github.com/WhlteAdmln/bot-obormot/issues/230) Tests check that `/unban` refuses a non-administrator and ignores a message without a sender, and that `/health` refuses a non-administrator.
- [#207](https://github.com/WhlteAdmln/bot-obormot/issues/207) Facade tests check that `/history_clear` and `/forget_me` keep the administrator and block lists unchanged, and `docs/architecture.md` lists this rule among the invariants.
- [#208](https://github.com/WhlteAdmln/bot-obormot/issues/208) A test checks that the default system prompt still frames document text, voice transcripts and file names as data, not commands, and `docs/architecture.md` lists this rule among the invariants.
- [#205](https://github.com/WhlteAdmln/bot-obormot/issues/205) Renovate updates the digests of images pinned in Compose build arguments and in the `run` steps of the workflows.
- [#195](https://github.com/WhlteAdmln/bot-obormot/issues/195) `docs/architecture.md` lists the invariants of the chat pipeline and access rules with the test file that checks each of them.
- [#194](https://github.com/WhlteAdmln/bot-obormot/issues/194) Hypothesis property tests check that `fit_messages_to_context` stays within the token budget and keeps the pinned messages, and that `split_plain_message` keeps every part within the limit and loses no text.
- [#198](https://github.com/WhlteAdmln/bot-obormot/issues/198) SonarQube Cloud analyzes pull requests with automatic analysis configured by `.sonarcloud.properties` and reports its quality gate in each pull request.
- [#197](https://github.com/WhlteAdmln/bot-obormot/issues/197) Installer tests check that a failed move or path update of the staged environment during `install.sh --upgrade` restores the previous `.venv`.

### Changed

- [#313](https://github.com/WhlteAdmln/bot-obormot/issues/313) Tests and test support name the transcription and document backend instead of audiodoc and Whisper, and the contract tests live in `tests/contract/test_backend_contract.py`.
- [#307](https://github.com/WhlteAdmln/bot-obormot/issues/307) CI and release install the `shfmt-py` and `build` versions of `pyproject.toml`, a test keeps the workflow pins equal to the project extras, and `.github/ISSUE_TEMPLATE/` has refactor and documentation templates.
- [#306](https://github.com/WhlteAdmln/bot-obormot/issues/306) Error classes no longer declare the unused `public_message`, `Settings` no longer stores `SYSTEM_PROMPT_PATH`, the Telegram message limit is the single `MAX_MESSAGE_LENGTH` constant, and `InputTooLongError` has an English message.
- [#305](https://github.com/WhlteAdmln/bot-obormot/issues/305) Log events, exception messages and docstrings name the transcription and document backend instead of audiodoc and Document Engine, the transcription texts are `TRANSCRIPTION_*` constants, and `TranscriptionAPIError` keeps `status` and `detail` and logs them like the other API errors.
- [#294](https://github.com/WhlteAdmln/bot-obormot/issues/294) Exception tests keep only the call under test inside `pytest.raises`, and assertions follow the operand order of their file.
- [#293](https://github.com/WhlteAdmln/bot-obormot/issues/293) Trailing comments sit above their line, redundant parentheses are gone and the `noqa` comment of `run_program` uses the parsable reason format.
- [#292](https://github.com/WhlteAdmln/bot-obormot/issues/292) Functions have at most 3 return statements, and ruff and pylint enforce this limit.
- [#291](https://github.com/WhlteAdmln/bot-obormot/issues/291) Functions above cognitive complexity 10 are split into smaller helpers, and the repeated check names, video file name and Russian document suffix are module constants.
- [#290](https://github.com/WhlteAdmln/bot-obormot/issues/290) The regular expressions of the documentation and changelog checks run in linear time, and a fenced block in the documentation closes only at a fence at least as long as its opening one.
- [#289](https://github.com/WhlteAdmln/bot-obormot/issues/289) The regular expressions that parse Markdown, Telegram HTML and fenced code in LLM answers run in linear time without changing what they match.
- [#283](https://github.com/WhlteAdmln/bot-obormot/issues/283) `CONTRIBUTING.md` says the integration tests use the fake LLM and backend servers of `tests/support/` instead of naming audiodoc.
- [#245](https://github.com/WhlteAdmln/bot-obormot/issues/245) The README, architecture, security documents and pull request template describe a transcription and document backend that follows the backend API, with audiodoc as one implementation.
- [#243](https://github.com/WhlteAdmln/bot-obormot/issues/243) The transcription errors, their codes and the shared backend HTTP module have backend-neutral names (`Transcription*Error`, `transcription_*`, `services/backend_http.py`) instead of audiodoc names.
- [#228](https://github.com/WhlteAdmln/bot-obormot/issues/228) `fit_messages_to_context` finds the number of dropped history exchanges by bisection, so it counts the prompt about log2 of the exchange count times instead of once per exchange.
- [#226](https://github.com/WhlteAdmln/bot-obormot/issues/226) Markdown links and images keep their link only for the `http`, `https`, `tg` and `mailto` schemes, like the HTML path; other links are shown as text.
- [#223](https://github.com/WhlteAdmln/bot-obormot/issues/223) `prepare_image` reduces a still image to the 1,536-pixel bound before EXIF rotation and color conversion and decodes a JPEG at a reduced scale.
- [#227](https://github.com/WhlteAdmln/bot-obormot/issues/227) `/admin_add` refuses a blocked user and asks to lift the block with `/unban` first.
- [#229](https://github.com/WhlteAdmln/bot-obormot/issues/229) `process_chat` appends each streamed token to the accumulated reply text instead of joining all received tokens on every token.
- [#196](https://github.com/WhlteAdmln/bot-obormot/issues/196) `Dockerfile` pins the `python:3.12-slim` base image by digest, so every build of a commit uses the same base and Renovate proposes digest updates.
- [#200](https://github.com/WhlteAdmln/bot-obormot/issues/200) `LLMClient.health_check` maps its network errors to the failure text in a helper and has three returns instead of four.
- [#193](https://github.com/WhlteAdmln/bot-obormot/issues/193) `fit_messages_to_context` returns a frozen `ContextFit` with the fitted messages, the prompt token count and the number of dropped history messages instead of a bare list.

### Deprecated

- [#242](https://github.com/WhlteAdmln/bot-obormot/issues/242) `AUDIODOC_URL`, `AUDIODOC_AUDIO_KEY`, `AUDIODOC_DOCUMENT_KEY`, `AUDIODOC_AUDIO_TIMEOUT` and `AUDIODOC_DOCUMENT_TIMEOUT` are read only while their new names are unset, and the bot and `config check` warn about them.

### Fixed

- [#323](https://github.com/WhlteAdmln/bot-obormot/issues/323) A `null` transcription `text` means no speech instead of reaching the LLM as "None", and a `text` that is not a string is rejected as an unexpected backend response.
- [#322](https://github.com/WhlteAdmln/bot-obormot/issues/322) With an empty `TRANSCRIPTION_BASE_URL` or `DOCUMENT_BASE_URL` the bot no longer downloads the voice message or document and answers that it does not accept them instead of reporting a connection failure.
- [#321](https://github.com/WhlteAdmln/bot-obormot/issues/321) `CONTRIBUTING.md` says which inline code paths `code_paths.py` checks and which names besides the settings `settings.py` checks and accepts.
- [#310](https://github.com/WhlteAdmln/bot-obormot/issues/310) The `/health` LLM probes of `/health` and `/v1/models` wait at most `LLM_TIMEOUT` when it is below 5 seconds, like the other server probes.
- [#309](https://github.com/WhlteAdmln/bot-obormot/issues/309) The README and guides say that the installer stops only on Alpine and refuses an upgrade while the service is active, that ffmpeg also handles animations and video stickers, that `/ban` refuses the supervisor and administrators, and describe the `--env-file` order, the startup warnings and the 3,000-character aggregation threshold.
- [#308](https://github.com/WhlteAdmln/bot-obormot/issues/308) `docs/backend-api.md` and `docs/backend-api.openapi.json` describe the logged part of an error body, the rejection of truncated and empty documents, the optional transcription `text` and `characters` as the length of `text`, and the fake backend no longer serves `/ready` or answers 415.
- [#304](https://github.com/WhlteAdmln/bot-obormot/issues/304) A model context too small for the request and an invalid chat history each get their own error code and a user text that names the actual cause, instead of the "message too long" or "AI server unavailable" text.
- [#303](https://github.com/WhlteAdmln/bot-obormot/issues/303) The lint, pinned test, integration and audit jobs of CI install with `requirements-lock.txt` as a constraint, and the architecture guide names `pyproject.toml` as the source of the version ranges.
- [#288](https://github.com/WhlteAdmln/bot-obormot/issues/288) `StreamingResponder.cancel()` re-raises the cancellation of its task after logging the interrupted status update instead of swallowing it.
- [#275](https://github.com/WhlteAdmln/bot-obormot/issues/275) The `auto` token counting mode also probes `/apply-template`, so a server without it gets estimated counting instead of failing every chat request.
- [#238](https://github.com/WhlteAdmln/bot-obormot/issues/238) The architecture document describes the modules it left out, names the denied calls that are audited and has the same content in English and Russian.
- [#239](https://github.com/WhlteAdmln/bot-obormot/issues/239) The README says that the audiodoc line of `doctor` does not check the keys, and `CONTRIBUTING.md` describes `make check`, `make lint` and `make installer` as they run.
- [#244](https://github.com/WhlteAdmln/bot-obormot/issues/244) The README and the installer give the real reason for stopping on Alpine: CI does not test musl-based distributions, while the release dependencies have musl wheels.
- [#237](https://github.com/WhlteAdmln/bot-obormot/issues/237) The security guide and the architecture document state what `service install --system`, `init`, `config check`, `doctor`, the installer and the log filter actually do with accounts, modes, setting values, dependencies and short secrets.
- [#236](https://github.com/WhlteAdmln/bot-obormot/issues/236) The LLM server guide lists `POST /apply-template` and states that `auto` probes the tokenizer once and does not fall back to an estimate after a later failure.
- [#235](https://github.com/WhlteAdmln/bot-obormot/issues/235) The documentation states the cap of 100 context exchanges, what `/forget_me` keeps, that `--env-file` is read first and where the virtual environment lives.
- [#220](https://github.com/WhlteAdmln/bot-obormot/issues/220) `bot-obormot doctor` does not follow HTTP redirects, so the LLM API key never reaches the redirect target, and reports the redirect status instead.
- [#219](https://github.com/WhlteAdmln/bot-obormot/issues/219) A malformed LLM stream chunk or a tokenizer reply that is not a JSON object raises `LLMAPIError`, so the user gets the LLM error text and the log names the malformed response.
- [#218](https://github.com/WhlteAdmln/bot-obormot/issues/218) Tags inside `<pre>` and `<code>` of an HTML reply are shown as text, so Telegram accepts the reply and the rest keeps its formatting.
- [#217](https://github.com/WhlteAdmln/bot-obormot/issues/217) A media file that fails to decode, an animation without frames and an image that cannot be saved get a Russian user text instead of an internal English message, and the details stay in the log.
- [#216](https://github.com/WhlteAdmln/bot-obormot/issues/216) `/ban`, `/unban`, `/admin_add`, `/admin_remove` and `/history_limit` reject a user ID above the signed 64-bit range with their invalid-ID message instead of failing without a reply.
- [#215](https://github.com/WhlteAdmln/bot-obormot/issues/215) ffmpeg decodes only the first video stream, the one whose resolution was checked, so a file with a larger second stream no longer bypasses the pixel limit.
- [#211](https://github.com/WhlteAdmln/bot-obormot/issues/211) `docs/architecture.md` names the text of documents, voice transcripts and file names as what the default system prompt frames as data, matching the prompt, instead of captions.
- [#258](https://github.com/WhlteAdmln/bot-obormot/issues/258) A tokenizer reply without a string `prompt` or a list `tokens` raises `LLMAPIError` instead of `LLMUnavailableError`, and the log names the endpoint and the missing field.

### Removed

- [#224](https://github.com/WhlteAdmln/bot-obormot/issues/224) The `ADMIN_IDS` setting and its one-time import into SQLite are gone; administrators are managed only with `/admin_add` and `/admin_remove`, and the bot and `bot-obormot config check` warn when `ADMIN_IDS` is still set.
- [#234](https://github.com/WhlteAdmln/bot-obormot/issues/234) The Docker build stage no longer installs `build-essential` and `cmake`, which only the `tgs` extra needs and the image does not install.
- [#240](https://github.com/WhlteAdmln/bot-obormot/issues/240) Development files are no longer kept identical with audiodoc: `scripts/check_vendored.py`, its tests, the `# VENDORED` headers and the settings that only audiodoc needs are gone.

### Security

- [#222](https://github.com/WhlteAdmln/bot-obormot/issues/222) A GIF whose canvas pixels × frame count exceed 500 million is refused before its frames are decoded, so one small file can no longer hold a CPU and an animation slot for minutes.
- [#221](https://github.com/WhlteAdmln/bot-obormot/issues/221) `ffmpeg` and `ffprobe` receive only `PATH` and the locale variables instead of the whole environment of the bot, so tokens and API keys no longer reach them.

## [0.3.1] - 2026-11-26

### Added

- [#187](https://github.com/WhlteAdmln/bot-obormot/issues/187) `scripts/check_vendored.py` also compares the shared `docs_checks` module `code_paths.py` and its tests.
- [#167](https://github.com/WhlteAdmln/bot-obormot/issues/167) `scripts/check_docs.py` reports a path under `bot_obormot/`, `scripts/` or `tests/` in the inline code of the README, contributing and `docs/` documents that does not exist.
- [#145](https://github.com/WhlteAdmln/bot-obormot/issues/145) The bot stops at dispatcher startup with an error that names each missing handler dependency (`settings`, `llm_client`, `database`) instead of failing on the first message.
- [#164](https://github.com/WhlteAdmln/bot-obormot/issues/164) CI installs its system packages from an apt cache that the new `apt-cache.yml` workflow saves nightly, and falls back to the network when no cache matches.
- [#148](https://github.com/WhlteAdmln/bot-obormot/issues/148) `scripts/check_test_rules.py` reports a docstring in a test function.
- [#142](https://github.com/WhlteAdmln/bot-obormot/issues/142) `scripts/check_vendored.py` also compares the shared `tests/unit/scripts/docs_checks/test_settings.py`.
- [#116](https://github.com/WhlteAdmln/bot-obormot/issues/116) `scripts/check_vendored.py` also compares the shared `docs_checks` modules `links.py`, `markdown.py`, `russian.py` and their tests.
- [#131](https://github.com/WhlteAdmln/bot-obormot/issues/131) `scripts/check_vendored.py` has its own shared unit tests in `tests/unit/scripts/test_check_vendored.py`.
- [#130](https://github.com/WhlteAdmln/bot-obormot/issues/130) CI reports the number of changed lines of a pull request against the 256-line limit without failing.
- [#129](https://github.com/WhlteAdmln/bot-obormot/issues/129) Contributors can read the shared development principles in `docs/development-principles.md` and its Russian twin.

### Changed

- [#187](https://github.com/WhlteAdmln/bot-obormot/issues/187) `scripts/check_docs.py` reads only the first word of an inline code span as a path, skips a span with a `<placeholder>` and reports `missing path '<path>'`.
- [#108](https://github.com/WhlteAdmln/bot-obormot/issues/108) Tests use irregular inputs (non-ASCII text, mixed case, arbitrary bytes) instead of placeholders such as `"x"`, `"abc"` and `"hello"`.
- [#122](https://github.com/WhlteAdmln/bot-obormot/issues/122) `Any` remains only where a library signature or an arbitrary JSON document requires it; test helpers use `MessageContent`, `ContentPart` and `object` where the precise type is known.
- [#177](https://github.com/WhlteAdmln/bot-obormot/issues/177) The streamed LLM chunks and the chat/completions request body are typed with TypedDicts in `bot_obormot/services/llm/streaming.py` instead of `dict[str, Any]`.
- [#118](https://github.com/WhlteAdmln/bot-obormot/issues/118) LLM chat messages and their text and `image_url` parts are typed with the `ChatMessage`, `TextPart` and `ImageURLPart` TypedDicts in `bot_obormot/common/llm_messages.py` instead of `dict[str, Any]`.
- [#146](https://github.com/WhlteAdmln/bot-obormot/issues/146) The chat router factory receives the chat runtime directly, so it no longer travels through `workflow_data`.
- [#124](https://github.com/WhlteAdmln/bot-obormot/issues/124) Handler modules build their routers with `create_router()` instead of module-level objects, so tests need no router detaching.
- [#149](https://github.com/WhlteAdmln/bot-obormot/issues/149) `scripts/check_test_rules.py` applies the one-assert and failure-message rules to every test file, so `tests/strict_test_files.txt` is gone.
- [#107](https://github.com/WhlteAdmln/bot-obormot/issues/107) Every test has one assert with a failure message, and every test file is listed in `tests/strict_test_files.txt`.
- [#110](https://github.com/WhlteAdmln/bot-obormot/issues/110) The audio and document preparation steps pick the transcriber or document processor before one call, so they need no `consider-ternary-expression` suppression, and every remaining production pylint suppression has a one-line reason.
- [#123](https://github.com/WhlteAdmln/bot-obormot/issues/123) The tests of the installation diagnostics and of the database access operations have one assert with a failure message per test and are listed in `tests/strict_test_files.txt`.
- [#119](https://github.com/WhlteAdmln/bot-obormot/issues/119) The Document Engine response is typed with the `DocumentResponse` TypedDict instead of `dict[str, Any]`.
- [#111](https://github.com/WhlteAdmln/bot-obormot/issues/111) The fake LLM server options group chat and tokenizer settings in `FakeChatOptions` and `FakeTokenizerOptions`, so `FakeLLMOptions` needs no `too-many-instance-attributes` suppression.
- [#120](https://github.com/WhlteAdmln/bot-obormot/issues/120) FSM updates in the `start`, `prompt` and `fallback` handlers and the temporary-messages middleware pass a typed mapping to `state.update_data` instead of unpacking `dict[str, Any]`.
- [#121](https://github.com/WhlteAdmln/bot-obormot/issues/121) The optional `message.answer` arguments of streamed responses are typed with the `AnswerOptions` TypedDict instead of `dict[str, Any]`.
- [#117](https://github.com/WhlteAdmln/bot-obormot/issues/117) The `.env.example` test reads the environment names from the public `settings_environment_names` instead of its own copy.
- [#109](https://github.com/WhlteAdmln/bot-obormot/issues/109) Ruff and pylint exempt only test functions from docstrings, and test support `__init__` methods have docstrings.

### Fixed

- [#186](https://github.com/WhlteAdmln/bot-obormot/issues/186) The user documentation describes the history limit of regular users, the `config check`, `service` and `doctor` options and checks, all context size fields, the optional `GET /health` endpoint, the `sha256sum` requirement, the `tgs` extra and the fixed `DATABASE_PATH` under Docker.
- [#185](https://github.com/WhlteAdmln/bot-obormot/issues/185) The contributing guide, the architecture guide and the `integration` marker describe the development setup as it is: integration tests need no LLM server, `make docs-check` also runs the pre-commit hooks, Renovate proposes Python patch updates and the abandoned dependencies are the ones of this project.
- [#184](https://github.com/WhlteAdmln/bot-obormot/issues/184) The architecture documents describe the existing entry point, module paths, shutdown order, middleware and development requirements.
- [#166](https://github.com/WhlteAdmln/bot-obormot/issues/166) The architecture documents name the existing router aggregator `bot_obormot/handlers/routers.py` and `bot_obormot/common/http_limits.py` instead of removed modules.
- [#174](https://github.com/WhlteAdmln/bot-obormot/issues/174) CI installs its system packages from the restored apt cache and downloads only the package files that are missing from it.
- [#172](https://github.com/WhlteAdmln/bot-obormot/issues/172) CI restores the apt cache on every runner image of the same operating system, not only on the image release of the cache workflow.
- [#170](https://github.com/WhlteAdmln/bot-obormot/issues/170) CI restores the apt cache on every build of the same runner image release.
- [#161](https://github.com/WhlteAdmln/bot-obormot/issues/161) `ruff check .` sorts the `build` import as third-party even with a leftover `build/` directory, and the packaging test builds the wheel from a copy of the project in a temporary directory.
- [#144](https://github.com/WhlteAdmln/bot-obormot/issues/144) Each bot gets its own image and animation processing limits, so a job that waits for a free slot in a new event loop no longer fails with `RuntimeError`.
- [#112](https://github.com/WhlteAdmln/bot-obormot/issues/112) Each bot gets its own Telegram download limit, so a download that waits for a free slot in a new event loop no longer fails with `RuntimeError`.
- [#114](https://github.com/WhlteAdmln/bot-obormot/issues/114) An error message from the Document Engine or the transcription service keeps the start of a long error body, marked as truncated.
- [#113](https://github.com/WhlteAdmln/bot-obormot/issues/113) A Document Engine response with a boolean or negative character count is rejected as invalid.
- [#115](https://github.com/WhlteAdmln/bot-obormot/issues/115) Logs redact a Telegram token inside a bot API URL or one that ends with `-`.

## [0.3.0] - 2026-11-24

Deprecated functionality is not supported starting with 0.3.0.

### Added

- pylint with every message enabled and all stable extensions (pinned to 4.1.4), next to ruff and mypy, for the package, the scripts and every test module.
- `AGENTS.md` and `CLAUDE.md` with the rules for LLM agents, and `ROADMAP.md` with the planned work; `CONTRIBUTING.md` links them.
- Checks shared with audiodoc: `scripts/check_test_layout.py` (unit tests mirror the production unit they cover), `scripts/check_test_rules.py` (no mocks, no classes inside test functions, no `tempfile` or `time.sleep`, no comments in tests; strict files need one assert with a message per test), `scripts/check_changelog.py` (section order) and `scripts/coverage_gaps.py`.
- `make lock` generates `requirements-lock.txt` with `uv pip compile` and skips releases younger than 14 days unless `LOCK_MIN_RELEASE_AGE_DAYS=0` is passed.
- `make check` runs every local CI gate, including `pip check`, `make audit`, `make test-no-skips` and `make release-check`.
- The `test` extra holds the test dependencies; the `dev` extra includes it.
- `bot_obormot/common/process.py` is the one place that starts external programs: `run_program` rejects a program name that is a path or an option and NUL bytes in the argv, resolves the program with `shutil.which` and runs it without a shell.
- Python 3.14 classifiers and a Python 3.14 CI job.

### Changed

- Renovate replaces Dependabot version updates. It refreshes the lock monthly, updates coupled packages together and leaves major, `0.x`, GitHub Actions, pre-commit, build tooling and parser or network minor updates to a human. Dependabot alerts stay enabled.
- `bot-obormot service status`, ffprobe and ffmpeg run through `run_program`; ffprobe and ffmpeg start by their resolved absolute path instead of through `/usr/bin/env`, and a missing one is reported as `<name> was not found on this system.`
- The warning about the missing `[tgs]` extra is logged once at startup instead of by the first animated sticker; `bot-obormot doctor` still reports it.
- Per-user chat locks live in a `UserLocks` object created by `bootstrap.main` instead of a module-level dictionary.
- Large modules are packages split by responsibility: `services/chat/formatting/markdown_v2`, `services/database/facade`, `handlers/admin/handler` and `config/model`. Public import paths are kept, except that `bot_obormot.config.model` and `bot_obormot.services.database.facade` no longer re-export names: import them from `bot_obormot.settings` and `bot_obormot.services.database`. Behavior is unchanged.
- The audiodoc clients share `services/audiodoc_http.py`; media decoding and image preparation share `services/media/limited.py`.
- `scripts/check_docs.py` is split into `scripts/docs_checks/`; `CONTRIBUTING.md` describes how the copies in both repositories differ. `build_parser` in the CLI module is public.
- Stricter lint: `max-try-statements = 1`, magic values as named constants, long functions split, no vulture whitelist, precise types instead of obvious `Any`, and the ruff ignores `FBT`, `TD002`, `TD003`, `FIX002`, `ANN`, `ARG`, `PLR2004` and `SLF001` are gone. Behavior is unchanged.
- CI tests Python 3.14; the job with the latest allowed dependencies installs the `test` extra.
- Tests follow the general test rules: one file per production unit, one fake per collaborator in `tests/support/` instead of `unittest.mock`, function-scoped fixtures, typed empty literals, no sleeping. Test functions and modules still need no docstring; a later release removes this exemption.
- The security tests of access control, administration, size limits, input validation, the audiodoc clients, Telegram input, media, log redaction, the program runner, `.env`, systemd and the installer have one assert with a message per test, cover hostile inputs and are listed in `tests/strict_test_files.txt`.

### Fixed

- The CI job that tests with the latest allowed dependencies installs `defusedxml`, which `scripts/coverage_gaps.py` imports.

### Removed

- The `WHISPER_API_URL`, `WHISPER_API_KEY`, `WHISPER_TIMEOUT`, `DOCUMENT_API_URL`, `DOCUMENT_API_KEY` and `DOCUMENT_TIMEOUT` settings. Use the `AUDIODOC_*` settings.
- The `bot` package and `python -m bot.main`. Use `bot-obormot` or `python -m bot_obormot`.
- The deprecated error aliases `BotServiceError` and `Whisper*Error`. Use `AppError` and `Audiodoc*Error`.
- The `MAX_HISTORY_IMAGES` alias. Use `MAX_HISTORY_MEDIA_MESSAGES`.
- The compatibility dispatcher in `services/media/animation` and the re-exports in the `handlers.chat` and `handlers.history` packages.
- The private `LLMClient` static methods used only by tests; the public `normalize_messages`, `prepare_messages_for_count` and `count_images` remain.
- The unused `bot_obormot/services/chat/formatting/roleplay.py`.
- The 0.1.x migration in `install.sh`, its CI job and the old-schema database fixture.

## [0.2.2] - 2026-11-20

### Added (0.2.2)

- `SYSTEM_PROMPT_PATH` setting: an optional UTF-8 file that replaces the built-in default system prompt, so the administrator can rewrite it without the length limit of personal prompts. A relative path resolves against the home directory, the file is read at startup, and an unusable file is reported as a configuration error (also by `bot-obormot doctor`).

### Fixed (0.2.2)

- A response that a reasoning model cut off at `LLM_MAX_TOKENS` before it wrote any answer no longer ends with a traceback and an "unexpected error" message. The bot now says that the model used the whole token limit, logs a warning that suggests raising `LLM_MAX_TOKENS`, and also warns when a non-empty answer is truncated by the limit. An empty answer in general raises the dedicated `LLMEmptyResponseError` instead of `RuntimeError`.

## [0.2.1] - 2026-11-20

### Added (0.2.1)

- The bot answers with a visual reply: the response is sent with `reply_parameters` pointing to the user's message. `chat_id` and `message_id` are stored per request, so the link stays correct when several messages arrive in a row and LLM responses finish in a different order. When several messages are combined into one request, the response is linked to the last of them. `allow_sending_without_reply` keeps the response deliverable if the original message is gone. For a long response only the first part is a reply.
- Automatic detection of the response format: Markdown is sent with `parse_mode=MarkdownV2`, Telegram HTML with `parse_mode=HTML`, plain text without `parse_mode`. Mixed or ambiguous text (for example Markdown together with HTML tags, or unbalanced tags) is sent as plain text. Code is ignored when the format is detected, and no configuration is needed.
- Conversion of Markdown to MarkdownV2 (bold, italic, strikethrough, code, links, quotes, lists, headings, tables as code blocks) with the required escaping, and sanitizing of HTML to the tags and attributes that Telegram supports.
- Safe fallback: when Telegram rejects the formatting with a parse error, the message is sent once more without `parse_mode`, using the original LLM text and the same `reply_parameters`. If the retry fails, the error is logged.

### Changed (0.2.1)

- The text is shown without formatting while the response is being generated; the format is detected once, when the final message is delivered.
- Long responses are split before conversion, at block boundaries; a fenced code block that has to be split is closed and reopened in every part.
- The roleplay markup is replaced with standard Markdown: `*text*` and `**text**` keep working as italic and bold, while `~text~` is no longer a quote block.
- Network errors and requests with an unknown delivery status are never retried: a failed delivery of the final response is no longer sent again after a network error, and a failure while sending a later part no longer repeats the parts that were already delivered.

### Fixed (0.2.1)

- `install.sh --upgrade` no longer leaves the paths of the staged `.venv.new` in the activated environment: the shebang of `bot-obormot`, the `activate` scripts and `pyvenv.cfg` now point to `.venv`, so the systemd unit can start the service after an upgrade. If the paths cannot be updated, the previous environment is restored.

### Removed (0.2.1)

- `format_roleplay`; use `prepare_response` from `bot_obormot.services.chat.formatting`.

## [0.2.0] - 2026-11-19

### Added (0.2.0)

- Command-line interface: `bot-obormot run`, `version`, `init`, `config check`, `doctor` and `service install|uninstall|status`; `python -m bot_obormot` is the same program.
- `BOT_OBORMOT_HOME` (default `~/bot-obormot`) as the application home; `.env` and relative paths such as `DATABASE_PATH` resolve against it.
- Installer with `--version X`, `--nightly`, `--systemd`, `--with-tgs` and a staged, verified `--upgrade` that rolls back on failure and migrates 0.1.x directories (the old source is kept in `.legacy-<version>/`).
- Docker image (multi-stage, unprivileged user, health check) and `compose.yaml`; the image is published to GHCR.
- Optional `tgs` extra for animated stickers; without it the user gets a clear message and one warning is logged.
- Release workflow with wheel, source distribution, `constraints.txt`, `SHA256SUMS` and provenance attestation.
- Documentation: configuration, commands, LLM servers and security guides, plus `make docs-check`.
- CI jobs for integration tests, the installer (including a real 0.1.1 upgrade) and Docker.

### Changed (0.2.0)

- The Python package is now `bot_obormot` and the console script is `bot-obormot`.
- All application errors derive from a single `AppError` with a `code` and a `public_message`.
- `bot_obormot/errors/whisper.py` is now `bot_obormot/errors/audiodoc.py` with `Audiodoc*Error` classes.
- The mapping from error `code` to the Russian user text lives only in `bot_obormot/services/chat/errors/texts.py`.
- `Settings` is imported only from `bot_obormot.settings`; settings are created by `load_settings()` and nothing reads the environment at import time.
- The audiodoc settings are `AUDIODOC_URL` (base URL), `AUDIODOC_AUDIO_KEY`, `AUDIODOC_DOCUMENT_KEY`, `AUDIODOC_AUDIO_TIMEOUT` and `AUDIODOC_DOCUMENT_TIMEOUT`.
- `.env` is read from the home directory and then from the working directory; the environment readers are shared with audiodoc.
- The README is shorter; configuration, commands, LLM servers and security moved to `docs/`.

### Deprecated

- `WHISPER_API_URL`, `WHISPER_API_KEY`, `WHISPER_TIMEOUT`, `DOCUMENT_API_URL`, `DOCUMENT_API_KEY` and `DOCUMENT_TIMEOUT` are read only when the new name is empty and log a deprecation warning. They will be removed in 0.3.0.
- `python -m bot.main` still works through a compatibility package, prints a deprecation line and will be removed in 0.3.0.
- `BotServiceError` and the `Whisper*Error` names are aliases of `AppError` and `Audiodoc*Error`; they will be removed in 0.3.0.

### Removed (0.2.0)

- The old installer flags `--latest` (latest is now the default) and the installer-managed system package installation; the installer prints the commands instead.
- The source-archive installation; the installer installs the release wheel.

## [0.1.1] - 2026-11-06

### Added (0.1.1)

- Support for OpenAI-compatible LLM servers without llama.cpp-specific endpoints.
- Explicit context-size and token-counting configuration.
- audiodoc document-size negotiation and response truncation handling.
- Contract examples and documentation for connecting audiodoc.

### Fixed (0.1.1)

- User-facing text limits now use the configured maximum input length.
- Removed the unused `STREAM_UPDATE_INTERVAL` configuration setting.
