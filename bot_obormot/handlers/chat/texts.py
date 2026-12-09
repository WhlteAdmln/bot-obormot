# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""User-facing text constants for chat handlers."""

PENDING_REQUESTS_MESSAGE = (
    "⏳ Я ещё обрабатываю твои предыдущие " + "сообщения. Подожди немного."
)

CONTEXT_UNKNOWN_NOTICE = (
    "⚠️ Сервер модели не сообщил размер контекста, поэтому этот ответ дан без "
    "учёта истории диалога. Если предупреждение повторяется, сообщи "
    "администратору бота."
)
