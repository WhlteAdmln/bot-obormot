# bot-obormot

Асинхронный Telegram-бот (Python 3.11+, aiogram 3), который даёт доступ к языковой модели в личных чатах через OpenAI-совместимый API. История диалогов хранится в SQLite. Аудио и документы можно по желанию обрабатывать через бэкенд транскрипции и документов, например [audiodoc](https://github.com/WhlteAdmln/audiodoc).

English version: [README.md](README.md).

## Возможности

- Потоковые ответы от любого OpenAI-совместимого сервера, например llama.cpp или vLLM: пока модель пишет, ответ виден в чате как отформатированный черновик.
- Кнопка остановки на черновике прерывает длинный ответ: уже написанный текст остаётся ответом и сохраняется в истории.
- Ответ приходит reply на ваше сообщение в виде rich-сообщения Telegram: заголовки, списки, таблицы, списки задач, блоки кода и формулы отображаются как форматирование, а ответ длиной до 32 768 символов приходит одним сообщением.
- История у каждого пользователя с настраиваемыми лимитами и личные системные промпты.
- В системный промпт передаётся время отправки текущего сообщения Telegram в UTC, не изменяя текст пользователя.
- Изображения, GIF, видео и анимированные стикеры обрабатываются локально. Для анимированных стикеров нужен необязательный extra `tgs`, которого нет в Docker-образе, а для видеостикеров — `ffmpeg`; без них LLM видит только превью стикера.
- Голосовые сообщения, аудиофайлы и документы через бэкенд транскрипции и документов (по желанию).
- Пересланное сообщение доходит до LLM с именем автора или чата, у скрытых ссылок сохраняется адрес, а пересланное rich-сообщение, например ответ другого ИИ-бота, читается как текст.
- Супервайзер, администраторы и список разрешённых пользователей управляют доступом.
- При каждом запуске бот задаёт своё описание и краткое описание в Telegram по включённым возможностям и не трогает текст, который владелец написал в BotFather.
- `bot-obormot doctor` проверяет установку, а установщик безопасно обновляет её.

## Установка

Нужны дистрибутив Linux на glibc (на Alpine, где есть `apk`, установщик останавливается, так как CI не проверяет дистрибутивы с musl), Python 3.11+ с модулем `venv`, `curl`, `sha256sum` и токен бота от [@BotFather](https://t.me/BotFather). Для видео, анимаций MP4 и WebM и видеостикеров установите `ffmpeg`.

### Установщик (рекомендуется)

```bash
curl -fsSL https://raw.githubusercontent.com/WhlteAdmln/bot-obormot/main/install.sh | sh
```

Установщик скачивает wheel последнего релиза GitHub, проверяет его SHA-256, создаёт `~/bot-obormot` с виртуальным окружением и защищённым `.env` и никогда не ставит системные пакеты. Параметры указываются после `-s --`: `--version X`, `--nightly` (новейший prerelease), `--systemd` (пользовательский unit без запуска), `--with-tgs` (анимированные стикеры, нужны компилятор C и CMake).

```bash
nano ~/bot-obormot/.env                      # укажите BOT_TOKEN и SUPERVISOR_ID
~/bot-obormot/.venv/bin/bot-obormot doctor   # проверка установки
~/bot-obormot/.venv/bin/bot-obormot run      # или: service install, см. ниже
```

Для обновления выполните ту же команду с `-s -- --upgrade`. Обновление сохраняет `.env`, `data/` и unit, подменяет виртуальное окружение только после успешной проверки в staging и откатывается при сбое. Пока пользовательский сервис `bot-obormot` активен, обновление не запускается, поэтому сначала остановите сервис.

### Docker Compose

```bash
cp .env.example .env                 # укажите BOT_TOKEN и SUPERVISOR_ID
docker compose up -d
```

Образ работает от непривилегированного пользователя, хранит данные в томе `bot_obormot_data` и проверяет себя командой `bot-obormot doctor --offline`. Он собирается из `python:3.12-slim`, закреплённого по digest в `Dockerfile`; обновления digest Renovate предлагает через pull request.

Внутри контейнера `127.0.0.1` — это сам контейнер, поэтому `LLM_BASE_URL` по умолчанию не достаёт до LLM-сервера на хосте. Чтобы обратиться к хосту, положите фрагмент ниже в `compose.override.yaml`, который Compose объединяет с `compose.yaml`, и укажите `LLM_BASE_URL=http://host.docker.internal:8080/v1` или адрес хоста. Сервер должен слушать этот адрес, а не только `127.0.0.1`. То же касается `TRANSCRIPTION_BASE_URL` и `DOCUMENT_BASE_URL`.

```yaml
services:
  bot-obormot:
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Проверка здоровья пропускает сетевые проверки, поэтому здоровый контейнер ещё не значит, что серверы доступны; проверьте их командой `docker compose exec bot-obormot bot-obormot doctor`.

### Из исходников

```bash
python3 -m venv .venv && .venv/bin/pip install -c requirements-lock.txt .
.venv/bin/bot-obormot init           # создаёт ~/bot-obormot/.env
.venv/bin/bot-obormot run
```

Чтобы запускать бота через systemd, используйте `.venv/bin/bot-obormot service install` (для системного unit добавьте `--system`). Команда только записывает unit; включать и запускать сервис вы будете сами. Unit запускает `bot-obormot` из того виртуального окружения, из которого запущена команда, а если этой программы нет, команда завершается с ошибкой. Ошибка конфигурации, например неверный `BOT_TOKEN`, останавливает сервис, а не перезапускает его каждые 5 секунд.

Пользовательский unit запускается при загрузке и продолжает работать после выхода из системы, только если включён lingering: `sudo loginctl enable-linger "$USER"`. Системному unit нужны учётная запись `bot-obormot` и домашний каталог, которым она владеет; порядок действий описан в [docs/security.md](docs/security.md#installation).

## Настройка

Настройки берутся из `.env` в `BOT_OBORMOT_HOME` (по умолчанию `~/bot-obormot`) и из окружения. Все параметры описаны в [docs/configuration.md](docs/configuration.md).

| Параметр | Значение |
| --- | --- |
| `BOT_TOKEN` | Токен Telegram-бота (обязателен) |
| `SUPERVISOR_ID` | Числовой Telegram ID владельца (обязателен) |
| `ALLOWED_USERS` | Статический список разрешённых; администраторы назначаются через `/admin_add` |
| `ALLOW_ALL_USERS` | `true` открывает бота всем, кто не заблокирован |
| `LLM_BASE_URL`, `LLM_MODEL` | OpenAI-совместимый сервер и имя модели |
| `LLM_API_KEY` | API-ключ сервера LLM |
| `LLM_CONTEXT_SIZE` | Укажите, если сервер не сообщает размер контекста |
| `DATABASE_PATH` | Файл SQLite относительно домашнего каталога |
| `TRANSCRIPTION_BASE_URL`, `DOCUMENT_BASE_URL` | Базовые URL бэкендов расшифровки и документов; пустое значение отключает аудио или документы |

Подробности о серверах LLM — в [docs/llm-servers.md](docs/llm-servers.md).

## Команды

Для всех: `/start`, `/history`, `/history_limit`, `/history_clear`, `/forget_me`, `/prompt`, `/prompt_set`, `/prompt_reset`, `/cancel`. Администраторы: `/health`, `/ban`, `/unban`. Супервайзер: `/admin`, `/admins`, `/admin_add`, `/admin_remove`. Консольные команды: `run`, `version`, `init`, `config check`, `doctor` и `service`. Подробности — в [docs/commands.md](docs/commands.md).

## Подключение бэкенда транскрипции и документов

Бэкендом может быть любой сервер, который следует [API бэкенда](docs/backend-api.md); [audiodoc](https://github.com/WhlteAdmln/audiodoc) — одна из реализаций, и шаги ниже используют его как пример.

1. Установите и запустите audiodoc на хосте, доступном боту.
2. В audiodoc создайте отдельные API-ключи для аудио и для документов.
3. Укажите в `TRANSCRIPTION_BASE_URL` и `DOCUMENT_BASE_URL` базовый адрес бэкенда, например `http://127.0.0.1:8000`.
4. Укажите в `TRANSCRIPTION_API_KEY` и `DOCUMENT_API_KEY` ключи из шага 2.
5. Выполните `bot-obormot doctor`; строки `Transcription backend` и `Document backend` должны быть `OK`. Они показывают только, что бэкенд отвечает на `/health`, а этот адрес не требует ключа, поэтому и с неверными ключами строки будут `OK`; ключи проверяет голосовое сообщение или документ.
6. Перезапустите бота.

Между сервисами используйте частную сеть или HTTPS. Схема сети, ротация ключей и диагностика описаны в руководстве audiodoc [connecting the bot](https://github.com/WhlteAdmln/audiodoc/blob/main/docs/connecting-the-bot.md).

## Документация

- [Настройка](docs/configuration.md) и [команды](docs/commands.md)
- [Серверы LLM](docs/llm-servers.md), [API бэкенда](docs/backend-api.md) и [безопасность](docs/security.md)
- [Архитектура](docs/architecture.md) ([на русском](docs/architecture.ru.md))
- [Участие в разработке](CONTRIBUTING.md), [политика безопасности](SECURITY.md) и [журнал изменений](CHANGELOG.md)

Лицензия MIT. Для разработки выполните `make install-dev` и `make check`.
