# -*- coding: utf-8 -*-
"""Проверки синтаксиса: текст и JSON."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class SyntaxIssue:
    """Одна ошибка синтаксиса в файле."""
    rel_path: str          # относительно project_root, через '/'
    message: str           # текст ошибки от py_compile


def check_text(text: str, filename: str = '<editor>') -> str | None:
    """Проверить синтаксис Python-текста.

    Возвращает None, если всё хорошо, иначе строку с описанием ошибки
    вида 'filename:line: message'.

    Использует compile() — НЕ выполняет код, только парсит.
    """
    try:
        compile(text, filename, 'exec')
    except SyntaxError as e:
        line = e.lineno if e.lineno is not None else '?'
        msg = e.msg or 'синтаксическая ошибка'
        return f'{filename}:{line}: {msg}'
    except ValueError as e:
        # Например, нулевой байт в исходнике (compile ругается ValueError).
        return f'{filename}: {e}'
    return None


def check_json(text: str, filename: str = '<editor>') -> str | None:
    """Проверить структуру JSON-текста.

    Возвращает None, если всё хорошо, иначе строку с описанием ошибки
    вида 'filename:line: message'.
    """
    import json
    try:
        json.loads(text)
    except json.JSONDecodeError as e:
        line = e.lineno if e.lineno is not None else '?'
        return f'{filename}:{line}: {e.msg}'
    return None