# -*- coding: utf-8 -*-
"""Запись текста на диск для редактора.

Одна публичная функция write_text(path, text, encoding).
Перед записью .py / .json проверяется содержимое —
при ошибке запись не производится.

Логика чистая, tkinter не зависит.
"""

import os

from core.filetype import (
    JSON,
    PYTHON,
    get_file_type,
    is_checked_type,
)
from core.syntax_check import check_json, check_text

# ---------------------------------------------------------------------------
# Публичная функция
# ---------------------------------------------------------------------------

def write_text(path, text, encoding='utf-8'):
    """Записать текст в файл.

    Возвращает (ok, error):
        ok=True,  error=None   — успех;
        ok=False, error=<текст> — ошибка (проверка или OSError).

    Для .py — проверка синтаксиса, для .json — проверка структуры.
    Если проверка не прошла, файл НЕ создаётся и НЕ изменяется.
    """
    file_type = get_file_type(path)

    if is_checked_type(file_type):
        error = _validate(file_type, text, path)
        if error:
            return False, error

    try:
        with open(path, 'w', encoding=encoding, newline='') as f:
            f.write(text)
    except OSError as e:
        return False, f'Не удалось записать файл: {e}'

    return True, None


# ---------------------------------------------------------------------------
# Внутреннее
# ---------------------------------------------------------------------------

def _validate(file_type, text, path):
    """Проверить содержимое перед записью. None — ок, иначе текст ошибки."""
    if file_type == PYTHON:
        return check_text(text, path)
    if file_type == JSON:
        return check_json(text, path)
    return None