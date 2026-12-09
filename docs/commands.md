# Commands

## Telegram commands

The bot works in private chats. `/start` registers the command menu that matches the role of the user, so administrators and the supervisor see more commands than regular users. `/admin_add` and `/admin_remove` update the menu of the target user at once; a user who has never opened the bot gets it with `/start`.

An unknown command gets "Access denied". Text that only starts with a slash, such as a file path, is not a command: Telegram marks no command at its start, so it goes to the LLM like any other text, or becomes the new prompt after `/prompt_set`.

### All users

| Command | Description |
| --- | --- |
| `/start` | Show the help message and register the command menu. The help always lists animated and video stickers and lists audio, video, GIF animations and documents only when they are enabled; for administrators it adds that at most 100 exchanges are sent when `MAX_HISTORY_EXCHANGES` is higher. |
| `/history` | Show the history limit, and that at most 100 exchanges are sent when the limit is higher. |
| `/history_limit N` | Change the number of exchanges that are sent as context, from 1 to 30, or to `MAX_HISTORY_EXCHANGES` when it is lower. Administrators and the supervisor can set up to `MAX_HISTORY_EXCHANGES`. At most 100 exchanges are sent as context, whatever the limit. |
| `/history_clear` | Delete the conversation history. |
| `/forget_me` | Delete the conversation history with its images, the personal system prompt and the personal history limit. The administrator and block lists stay unchanged. |
| `/prompt` | Show the current system prompt. |
| `/prompt_set` | Set a personal system prompt. The bot opens the reply field to its request with the hint "Новый системный промпт"; the next text becomes the prompt whether or not it is a reply. The input ends after 10 minutes without a message; a later text goes to the LLM with a note that the input expired. `/prompt`, `/prompt_reset`, `/start` and `/forget_me` also end it. |
| `/prompt_reset` | Return to the default system prompt. |
| `/cancel` | Cancel entering a system prompt; outside that dialog the bot says there is nothing to cancel. |

### Administrators

| Command | Description |
| --- | --- |
| `/health` | Check the state of the bot's components. |
| `/ban ID` | Block a user; the supervisor and administrators cannot be blocked. Without an ID the bot shows a button that chooses the user from your chats, and the reply names the chosen user. |
| `/unban ID` | Unblock a user. |
| `/history_limit ID N` | Set the history limit of another user, from 1 to `MAX_HISTORY_EXCHANGES`. |

### Supervisor

| Command | Description |
| --- | --- |
| `/admin` | Open the administration panel. |
| `/admins` | List the administrators. |
| `/admin_add ID` | Add an administrator. A blocked user is refused; lift the block with `/unban ID` first. Without an ID the bot shows a button that chooses the user from your chats, and the reply names the chosen user. |
| `/admin_remove ID` | Remove an administrator. |

## Console commands

| Command | Description |
| --- | --- |
| `bot-obormot run` | Run the bot. Use `--env-file PATH` to load an extra file. |
| `bot-obormot version` | Show the installed version. |
| `bot-obormot init` | Create a protected `.env` file. Options: `--token`, `--supervisor`, `--force`. |
| `bot-obormot config check` | Validate the settings and warn about settings that are no longer read, such as `ADMIN_IDS`. Use `--env-file PATH` to load an extra file. Secret values are never printed. |
| `bot-obormot doctor` | Check Python, every environment file the bot loads and its permissions, the settings, the Telegram token format, ffmpeg, animated sticker support, the database, the Telegram Bot API server set by `TELEGRAM_API_URL` (with `getMe`), the other servers and whether the LLM server reports the context size (see [LLM servers](llm-servers.md#tested-servers)). Use `--env-file PATH` to load and check an extra file, `--offline` to skip network checks and `--quiet` to print only warnings and failures. |
| `bot-obormot service install` | Install a systemd unit without starting it; the unit runs the `bot-obormot` next to the Python of the command, which must exist. Options: `--user` (default), `--system`, `--print`, `--force`. |
| `bot-obormot service uninstall` | Remove the unit file without stopping the service; an enabled unit is refused until `systemctl disable --now bot-obormot.service` runs. Options: `--user` (default), `--system`. |
| `bot-obormot service status` | Show the systemd status of the service. Options: `--user` (default), `--system`. |

`python -m bot_obormot` is the same as `bot-obormot`.
