# -*- coding: utf-8 -*-
"""Парсер Markdown для визуального отображения в редакторе.

Находит заголовки, жирный, курсив, код и списки.
Возвращает список (start, end, tag) для навешивания тегов Tkinter.
"""

import re
from typing import List, Tuple

# Имена тегов (будут использоваться в preview.py)
TAG_H1 = 'md_h1'
TAG_H2 = 'md_h2'
TAG_H3 = 'md_h3'
TAG_BOLD = 'md_bold'
TAG_ITALIC = 'md_italic'
TAG_CODE = 'md_code'
TAG_LIST = 'md_list'

# Регулярные выражения
_RE_H1 = re.compile(r'^#\s+.*$', re.MULTILINE)
_RE_H2 = re.compile(r'^##\s+.*$', re.MULTILINE)
_RE_H3 = re.compile(r'^###\s+.*$', re.MULTILINE)
_RE_BOLD = re.compile(r'\*\*(.+?)\*\*|__(.+?)__')
_RE_ITALIC = re.compile(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)|(?<!_)_(?!_)(.+?)(?<!_)_(?!_)')
_RE_CODE = re.compile(r'`([^`]+)`')
_RE_LIST = re.compile(r'^(\s*[-*+]\s+.*|\s*\d+\.\s+.*)$', re.MULTILINE)
_RE_CODE_BLOCK = re.compile(r'```.*?```', re.DOTALL)


def parse_markdown(text: str) -> List[Tuple[int, int, str]]:
    """Вернуть список (start, end, tag) для подсветки Markdown.
    
    Приоритет: заголовки > блоки кода > инлайн-код > жирный > курсив > списки.
    """
    spans = []
    occupied = []

    def _add(start: int, end: int, tag: str):
        # Не перекрываем существующие теги
        for (s, e) in occupied:
            if start < e and end > s:
                return
        spans.append((start, end, tag))
        occupied.append((start, end))

    # 1. Заголовки (весь текст строки, включая #)
    for m in _RE_H1.finditer(text):
        _add(m.start(), m.end(), TAG_H1)
    for m in _RE_H2.finditer(text):
        _add(m.start(), m.end(), TAG_H2)
    for m in _RE_H3.finditer(text):
        _add(m.start(), m.end(), TAG_H3)

    # 2. Блоки кода (тройные бэктики) — обрабатываем ПЕРВЫМИ, 
    # чтобы они забирали себе весь текст внутри, включая одиночные бэктики.
    for m in _RE_CODE_BLOCK.finditer(text):
        _add(m.start(), m.end(), TAG_CODE)

    # 3. Инлайн-код (одиночные бэктики) — только вне блоков
    for m in _RE_CODE.finditer(text):
        _add(m.start(), m.end(), TAG_CODE)

    # 4. Жирный
    for m in _RE_BOLD.finditer(text):
        _add(m.start(), m.end(), TAG_BOLD)

    # 5. Курсив
    for m in _RE_ITALIC.finditer(text):
        _add(m.start(), m.end(), TAG_ITALIC)

    # 6. Списки (только символы в начале строки, не весь текст)
    for m in _RE_LIST.finditer(text):
        # Выделяем только маркер (первые 2 символа для - * +, или номер до точки для 1.)
        stripped = m.group().lstrip()
        if stripped.startswith(('- ', '* ', '+ ')):
            marker_len = 2
        else:
            marker_len = stripped.find('.') + 1
            
        leading_space = len(m.group()) - len(stripped)
        _add(m.start() + leading_space, m.start() + leading_space + marker_len, TAG_LIST)

    return spans