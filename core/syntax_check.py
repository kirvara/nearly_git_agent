# -*- coding: utf-8 -*-
"""Проверка синтаксиса всех .py файлов проекта.

Фасад для обратной совместимости.
Все функции перенесены в пакет core/syntax/.
"""

from __future__ import annotations

# Реэкспорт из нового пакета
from core.syntax.checks import SyntaxIssue, check_json, check_text
from core.syntax.editor import (
    collect_editor_errors,
    ensure_clean,
    ensure_clean_files,
)
from core.syntax.project import check_syntax

__all__ = [
    'SyntaxIssue',
    'check_syntax',
    'check_text',
    'check_json',
    'collect_editor_errors',
    'ensure_clean',
    'ensure_clean_files',
]