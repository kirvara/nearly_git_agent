# -*- coding: utf-8 -*-
"""Парсер Markdown для визуального отображения в редакторе."""

import re
from typing import List, Tuple

# Имена тегов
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
_RE_LIST = re.compile(r'^(\s*[-*+]\s+.*|\s*\d+\.\s+.*)$', re.MULTILINE)


def _find_code_blocks(text: str) -> List[Tuple[int, int]]:
    """Найти блоки кода (открывающие и закрывающие ``` на отдельных строках)."""
    blocks = []
    lines = text.splitlines(keepends=True)
    start_pos = 0
    in_block = False
    block_start = 0

    for line in lines:
        stripped = line.strip()
        if stripped.startswith('```'):
            if not in_block:
                in_block = True
                block_start = start_pos
            else:
                in_block = False
                block_end = start_pos + len(line)
                blocks.append((block_start, block_end))
        start_pos += len(line)

    if in_block:
        blocks.append((block_start, len(text)))

    return blocks


def _find_inline_code(text: str, occupied: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """Найти инлайн-код (одиночные бэктики на одной строке)."""
    spans = []
    lines = text.splitlines(keepends=True)
    start_pos = 0

    for line in lines:
        # Находим все одиночные бэктики (не тройные, не двойные)
        # Ищем пары: первый бэктик, потом следующий за ним.
        line_clean = line.replace('```', '   ').replace('``', '  ')  # временно убираем тройные/двойные
        # Ищем пары одиночных бэктиков
        bt_positions = []
        for i, ch in enumerate(line_clean):
            if ch == '`':
                bt_positions.append(i)

        # Группируем по парам (1-2, 3-4, и т.д.)
        for i in range(0, len(bt_positions) - 1, 2):
            s = start_pos + bt_positions[i]
            e = start_pos + bt_positions[i+1] + 1
            # Проверяем, не пересекается ли с occupied
            if any(s < oe and e > os_ for os_, oe in occupied):
                continue
            spans.append((s, e))

        start_pos += len(line)

    return spans


def parse_markdown(text: str) -> List[Tuple[int, int, str]]:
    """Вернуть список (start, end, tag) для подсветки Markdown."""
    spans = []
    occupied = []

    def _add(start: int, end: int, tag: str):
        for (s, e) in occupied:
            if start < e and end > s:
                return
        spans.append((start, end, tag))
        occupied.append((start, end))

    # 1. Заголовки
    for m in _RE_H1.finditer(text):
        _add(m.start(), m.end(), TAG_H1)
    for m in _RE_H2.finditer(text):
        _add(m.start(), m.end(), TAG_H2)
    for m in _RE_H3.finditer(text):
        _add(m.start(), m.end(), TAG_H3)

    # 2. Блоки кода
    for (start, end) in _find_code_blocks(text):
        _add(start, end, TAG_CODE)

    # 3. Инлайн-код (построчно)
    for (start, end) in _find_inline_code(text, occupied):
        _add(start, end, TAG_CODE)

    # 4. Жирный
    for m in _RE_BOLD.finditer(text):
        _add(m.start(), m.end(), TAG_BOLD)

    # 5. Курсив
    for m in _RE_ITALIC.finditer(text):
        _add(m.start(), m.end(), TAG_ITALIC)

    # 6. Списки
    for m in _RE_LIST.finditer(text):
        stripped = m.group().lstrip()
        if stripped.startswith(('- ', '* ', '+ ')):
            marker_len = 2
        else:
            marker_len = stripped.find('.') + 1
        leading_space = len(m.group()) - len(stripped)
        _add(m.start() + leading_space, m.start() + leading_space + marker_len, TAG_LIST)

    return spans