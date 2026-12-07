# Backend API

The bot sends voice messages, audio files, video notes and documents to an HTTP backend that transcribes audio and extracts the text of documents. Transcription and documents have their own base URLs, so they can be served by one backend or by two. This page describes the requests the bot sends and the responses it accepts, so any server that follows it can serve the bot. [audiodoc](https://github.com/WhlteAdmln/audiodoc) is one such server.

The machine-readable form is [backend-api.openapi.json](backend-api.openapi.json). The contract tests in `tests/contract/` check the bot's real requests and its handling of every documented status against it.

## Connection

| Setting | Use |
| --- | --- |
| `TRANSCRIPTION_BASE_URL` | Base URL of the transcription backend; the bot appends `/transcribe` to it. Empty disables audio. |
| `TRANSCRIPTION_API_KEY` | API key of `/transcribe`. |
| `TRANSCRIPTION_TIMEOUT` | Total time limit of a `/transcribe` request in seconds. |
| `DOCUMENT_BASE_URL` | Base URL of the document backend; the bot appends `/process-document` to it. Empty disables documents. |
| `DOCUMENT_API_KEY` | API key of `/process-document`. |
| `DOCUMENT_TIMEOUT` | Total time limit of a `/process-document` request in seconds. |

When a key is set, the bot sends it as `Authorization: Bearer <key>`; when it is empty, the bot sends no `Authorization` header. A backend that requires a key answers a missing or wrong key with HTTP 401.

## Endpoints

| Endpoint | Caller | Request |
| --- | --- | --- |
| `GET /health` | `bot-obormot doctor` | No key and no body. Any status below 400 means the backend is reachable; the body is not read and redirects are not followed. |
| `POST /transcribe` | Voice messages, audio files and video notes | `multipart/form-data` with the field `file`: the audio as `application/octet-stream` with the file name of the upload; a voice message is named `voice.ogg`, a video note `video_note.mp4` and an audio file without a name `audio.mp3`. |
| `POST /process-document` | Documents | `multipart/form-data` with the field `file`, as above, and the text field `max_characters`, currently `8028`. |

The `filename` parameter of the `file` field carries the name of the upload without a directory as UTF-8 text without percent-encoding, as browsers send it: the name is cut to 255 characters, a line break becomes `\r` or `\n`, another non-printable character becomes `?`, and `"` and `\` are escaped with a backslash.

`max_characters` is the most text the bot can use from one document. The backend cuts longer text to this length and reports it with `truncated`.

The uploads follow redirects, as aiohttp does by default. A 301, 302 or 303 turns the upload into a `GET` without the file, so the backend should answer `/transcribe` and `/process-document` at the configured URLs.

## Successful responses

A successful response has HTTP 200 and a JSON object of at most 2 MiB. A larger or non-JSON body is an error.

`/transcribe` returns:

| Field | Type | Meaning |
| --- | --- | --- |
| `text` | string | The recognized text. Optional; the bot strips surrounding whitespace, a missing, `null` or empty text means no speech was found, and a text of another type is rejected. |
| `language` | string | Detected language. Optional; the bot ignores it. |
| `duration` | number | Audio duration in seconds. Optional; the bot ignores it. |

`/process-document` returns:

| Field | Type | Meaning |
| --- | --- | --- |
| `format` | string | The detected document format. Required. |
| `text` | string | The extracted text. Required. |
| `characters` | integer | The number of characters of `text`, not negative. Required; the bot only logs it. |
| `truncated` | boolean | Whether the text was cut to `max_characters`. Optional; absent means `false`. |

The bot rejects a document response whose required fields are missing or have another type. It ignores fields it does not know. It rejects a document with `truncated: true` as too long and a document whose `text` is empty or only whitespace as having no text.

## Errors

Any status other than 200 is an error. The bot does not parse the error body: it reads at most the first 2,048 bytes, logs at most the first 300 characters of them and shows the user a general error message. The backend should answer with a JSON object that has a `detail` message and may add a machine-readable `code`.

| Status | Meaning |
| --- | --- |
| 400 | The audio cannot be read or is too long, or the document is rejected or its format is not supported. |
| 401 | The API key is missing or wrong. |
| 413 | The upload is too large. |
| 422 | The request is malformed; `detail` may be a list of validation errors. |
| 500 | Unexpected internal failure. |
| 503 | The backend is busy, not ready or misses a dependency. |
| 504 | Processing timed out on the backend. |

A connection failure and a request that exceeds its timeout are reported to the user as an unavailable service and a timeout.
