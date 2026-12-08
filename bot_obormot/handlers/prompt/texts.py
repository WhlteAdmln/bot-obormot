# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Russian text displayed by prompt handlers."""

PROMPT_TRUNCATION_SUFFIX = "\n\n... (промпт сокращён при отображении)"
PERSONAL_PROMPT_SOURCE = "👤 Персональный"
DEFAULT_PROMPT_SOURCE = "📄 Стандартный"

PROMPT_DISPLAY_TEMPLATE = """Текущий системный промпт
Источник: {source}

{prompt}

Изменить:
/prompt_set

Сбросить персональный промпт:
/prompt_reset"""

PROMPT_INPUT_TEMPLATE = """✍️ Отправь следующим сообщением новый системный промпт.

Максимальная длина — {max_length} символов.
Для отмены используй /cancel."""
PROMPT_INPUT_PLACEHOLDER = "Новый системный промпт"

PROMPT_EMPTY_ERROR = "Промпт не может быть пустым. Попробуй ещё раз."
PROMPT_TOO_LONG_ERROR = "Промпт слишком длинный. Максимум {max_length} символов."
PROMPT_SAVED = """✅ Персональный системный промпт сохранён.

Теперь он используется только в твоём чате."""
PROMPT_RESET_ALREADY_DEFAULT = (
    "ℹ\ufe0f У тебя уже используется стандартный системный промпт."
)
PROMPT_RESET_DONE = """🔄 Персональный системный промпт удалён.
Теперь используется стандартный промпт."""
PROMPT_CANCELLED = "❎ Ввод системного промпта отменён."
NOTHING_TO_CANCEL = "ℹ\ufe0f Сейчас нечего отменять."
