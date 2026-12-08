# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Russian text displayed by the start handler."""

WELCOME_MESSAGE = (
    "Привет! 👋 Я бот для работы с LLM в формате чата.\n\n"
    "📋 Мои команды:\n"
    "/start — показать справку\n"
    "/history — показать текущий лимит истории\n"
    "/history_limit ЧИСЛО — изменить свой лимит\n"
    "/history_clear — очистить историю диалога\n\n"
    "/forget_me — удалить все свои данные\n\n"
    "🧠 Системный промпт:\n"
    "/prompt — показать текущий промпт\n"
    "/prompt_set — установить персональный промпт\n"
    "/prompt_reset — сбросить персональный промпт\n"
    "/cancel — отменить ввод промпта\n\n"
)

ADMIN_HELP_MESSAGE = (
    "🩺 Состояние бота:\n"
    "/health — проверить состояние компонентов\n\n"
    "📚 Управление историей:\n"
    "/history_limit ЧИСЛО — изменить свой лимит "
    "(до {max_history_exchanges}{context_note})\n"
    "/history_limit ID ЧИСЛО — изменить лимит пользователя\n"
    "/ban ID — заблокировать пользователя\n"
    "/unban ID — снять блокировку пользователя\n\n"
)

SUPERVISOR_HELP_MESSAGE = (
    "🛠 Управление администраторами:\n"
    "/admin — панель управления\n"
    "/admins — список администраторов\n"
    "/admin_add ID — добавить администратора\n"
    "/admin_remove ID — удалить администратора\n\n"
)

CONTEXT_LIMIT_NOTE = (
    "; модели отправляются только последние {max_context_exchanges} обменов"
)

CAPABILITIES_TITLE = "✨ Что я умею:\n"
CHAT_CAPABILITY = "💬 Общаться с помощью локальной языковой модели.\n"
AUDIO_CAPABILITY = "🎤 Распознавать голосовые сообщения и аудио.\n"
IMAGE_CAPABILITY = "🖼 Анализировать фотографии и изображения.\n"
VIDEO_CAPABILITY = "🎬 Анализировать видео.\n"
ANIMATION_CAPABILITY = "🎞 Обрабатывать GIF-анимации.\n"
ANIMATED_STICKER_CAPABILITY = "🎞 Обрабатывать анимированные стикеры и видеостикеры.\n"
DOCUMENT_CAPABILITY = "📄 Читать документы PDF, DOCX, XLSX, PPTX и другие форматы.\n"
SCAN_CAPABILITY = "🔍 Распознавать текст в сканированных документах.\n"
CAPABILITIES_ENDING = "\nЧтобы начать, просто напиши мне 😉"
