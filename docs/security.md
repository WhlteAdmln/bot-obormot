# Security

## Access control

- The bot answers only the supervisor, administrators and users on the static
  allowlist. An empty `ALLOWED_USERS` does not make it public.
- `ALLOW_ALL_USERS=true` opens the bot to every user who is not blocked. Use it
  only on purpose.
- Only the supervisor can add or remove administrators.
- Administrator actions are written to the audit log.
- The bot works only in private chats. At every start it turns off adding it to groups, so allowing groups in BotFather lasts only until the next start; the events of groups the bot is already in are ignored.

## Secrets

- `bot-obormot init` creates `.env` with mode 600 and a new home directory with mode 700; it does not change the mode of an existing home directory. `bot-obormot doctor` warns when `.env` is readable by other users.
- `bot-obormot config check` and `doctor` never print `BOT_TOKEN` or the API keys. They show the rejected ID of an ID list setting and the file path of `SYSTEM_PROMPT_PATH` and hide the rejected value of every other setting. `bot-obormot run` prints each configuration error in full, with the rejected value.
- `BOT_TOKEN`, `LLM_API_KEY`, `TRANSCRIPTION_API_KEY` and `DOCUMENT_API_KEY` must not be committed or
  posted in issues. Rotate a key if it has leaked.
- `bot-obormot init --token TOKEN` puts the token in the shell history. Edit the file
  instead when that matters.

## Network

- Connect to the transcription and document backend over a private network (loopback, WireGuard or HTTPS).
  Do not send API keys over plain HTTP across the internet.
- The LLM server should not be reachable from the internet.

## Installation

- The installer verifies the SHA-256 checksums of the GitHub Release assets (the wheel and `constraints.txt`) before installing. pip downloads the dependencies from PyPI at the versions pinned in `constraints.txt`, without hash checking.
- Docker: the container runs as an unprivileged user with a read-only root file
  system and no extra capabilities (`compose.yaml`).
- systemd: `bot-obormot service install --system` writes a unit that runs as `User=bot-obormot` and `Group=bot-obormot` with a file system sandbox. It creates neither that account nor a home the account can read, so prepare both before starting the service:
  1. Create the account: `sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin bot-obormot`.
  2. Install the bot outside your own home directory, for example `curl -fsSL https://raw.githubusercontent.com/WhlteAdmln/bot-obormot/main/install.sh | sudo env BOT_OBORMOT_HOME=/srv/bot-obormot sh`. The installer and `init` create the home with mode 700 for the user that runs them, so the account cannot read a home that belongs to someone else.
  3. Write the unit for that home. `sudo` often sets `HOME` to `/root` and drops `BOT_OBORMOT_HOME`, so pass it through `env`: `sudo env BOT_OBORMOT_HOME=/srv/bot-obormot /srv/bot-obormot/.venv/bin/bot-obormot service install --system`.
  4. Give the home to the account with `sudo chown -R bot-obormot:bot-obormot /srv/bot-obormot`, then run `sudo systemctl daemon-reload` and `sudo systemctl enable --now bot-obormot.service`.
- The user unit runs with your own account. It starts at boot and keeps running after you log out only when lingering is on: `sudo loginctl enable-linger "$USER"`.

## Stored data

The SQLite database holds the conversation history and user settings. Users can delete their own data with `/forget_me`; it does not touch the logs, which hold user IDs.

The bot does not keep downloaded files. It stores the JPEG it prepared for the LLM, at most 1,536 pixels on the longer side, in the `images` directory next to the database; an animation or video is stored as one contact sheet of its frames. Images are removed with the history, and a daily cleanup deletes images older than 30 days.

## Reporting a vulnerability

See [SECURITY.md](../SECURITY.md).
