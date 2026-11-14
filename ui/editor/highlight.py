# -*- coding: utf-8 -*-
"""Подсветка синтаксиса Python (regex, без Tkinter).

Модуль возвращает список (start, end, tag) в символьных индексах.
Использование:
    from ui.editor.highlight import highlight_python
    spans = highlight_python(text)  # [(start, end, 'keyword'), ...]
"""

import re
from typing import List, Tuple

# Палитра (VS Code Dark)
COLORS = {
    'keyword': '#c586c0',
    'string': '#ce9178',
    'comment': '#6a9955',
    'number': '#b5cea8',
    'decorator': '#dcdcaa',
    'function': '#dcdcaa',
    'class': '#4ec9b0',
}

# Ключевые слова Python
_KEYWORDS = (
    'def', 'class', 'if', 'else', 'elif', 'for', 'while', 'import', 'from',
    'return', 'try', 'except', 'finally', 'with', 'as', 'in', 'is', 'not',
    'and', 'or', 'True', 'False', 'None', 'pass', 'break', 'continue',
    'lambda', 'yield', 'global', 'nonlocal', 'assert', 'del', 'raise',
    'async', 'await', 'match', 'case', 'self',
)

# Регулярные выражения (порядок важен: строки/комментарии раньше слов)
_RE_COMMENT = re.compile(r'#[^\n]*')
_RE_STRING = re.compile(r'(\'\'\'.*?\'\'\'|""".*?"""|\'.*?\'|".*?")', re.DOTALL)
_RE_DECORATOR = re.compile(r'@[A-Za-z_][A-Za-z0-9_\.]*')
_RE_NUMBER = re.compile(r'\b(?:0x[0-9A-Fa-f]+|\d+\.\d+|\d+)\b')
_RE_KEYWORD = re.compile(r'\b(?:' + '|'.join(_KEYWORDS) + r')\b')
_RE_FUNC = re.compile(r'\bdef\s+([A-Za-z_][A-Za-z0-9_]*)')
_RE_CLASS = re.compile(r'\bclass\s+([A-Za-z_][A-Za-z0-9_]*)')


def highlight_python(text: str) -> List[Tuple[int, int, str]]:
    """Вернуть список (start, end, tag) для подсветки.

    Приоритет тегов: strings/comments > decorators > numbers > keywords.
    Перекрывающиеся диапазоны отбрасываются (сначала побеждает более ранний).
    """
    spans: List[Tuple[int, int, str]] = []
    occupied = []

    def _add(start: int, end: int, tag: str):
        for (s, e) in occupied:
            if start < e and end > s:
                return
        spans.append((start, end, tag))
        occupied.append((start, end))

    # 1. Строки
    for m in _RE_STRING.finditer(text):
        _add(m.start(), m.end(), 'string')

    # 2. Комментарии
    for m in _RE_COMMENT.finditer(text):
        _add(m.start(), m.end(), 'comment')

    # 3. Декораторы
    for m in _RE_DECORATOR.finditer(text):
        _add(m.start(), m.end(), 'decorator')

    # 4. Числа
    for m in _RE_NUMBER.finditer(text):
        _add(m.start(), m.end(), 'number')

    # 5. Имена функций
    for m in _RE_FUNC.finditer(text):
        _add(m.start(1), m.end(1), 'function')

    # 6. Имена классов
    for m in _RE_CLASS.finditer(text):
        _add(m.start(1), m.end(1), 'class')

    # 7. Ключевые слова
    for m in _RE_KEYWORD.finditer(text):
        _add(m.start(), m.end(), 'keyword')

    return spans