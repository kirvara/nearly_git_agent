"""Списки для режима редактирования: маркированный и нумерованный."""

import re
import tkinter as tk

BULLET = '* '
INDENT_RE = re.compile(r'^\s*')
BULLET_RE = re.compile(r'^(\s*)\*\s+')
NUMBER_RE = re.compile(r'^(\s*)(\d+)\.\s+')


def toggle_bullet_list(controller):
    """Добавить/снять маркер «* » на выделенных строках или строке курсора."""
    _toggle(controller, BULLET_RE, BULLET, 'Маркированный список')


def toggle_numbered_list(controller):
    """Пронумеровать строки подряд или снять нумерацию."""
    _toggle(controller, NUMBER_RE, None, 'Нумерованный список')


# ---------------------------------------------------------------------
# Вспомогательные
# ---------------------------------------------------------------------

def _insert_line(text) -> int:
    return int(text.index(tk.INSERT).split('.')[0])


def _sel_line_range(text):
    """Диапазон строк выделения; без выделения — строка курсора."""
    if text.tag_ranges(tk.SEL):
        first = int(text.index(tk.SEL_FIRST).split('.')[0])
        last = int(text.index(tk.SEL_LAST).split('.')[0])
        return first, last
    line = _insert_line(text)
    return line, line


def _add_marker(line: str, marker: str) -> str:
    """Заменить существующий маркер списка (если есть) на новый."""
    m = INDENT_RE.match(line)
    indent = m.group(0) if m else ''
    rest = line[len(indent):]
    if rest.startswith('* '):
        rest = rest[2:]
    else:
        num = NUMBER_RE.match(rest)
        if num:
            rest = rest[num.end():]
    return f'{indent}{marker}{rest}'


def _strip_marker(line: str, marker_re) -> str:
    """Снять маркер, сохранив отступ: убрать совпадение после группы 1."""
    m = marker_re.match(line)
    if not m:
        return line
    return line[:m.end(1)] + line[m.end():]


def _next_number(text, first: int) -> int:
    """Номер первой строки: продолжает нумерацию строки выше, иначе 1."""
    if first > 1:
        m = NUMBER_RE.match(text.get(f'{first - 1}.0', f'{first - 1}.end'))
        if m:
            return int(m.group(2)) + 1
    return 1


def _toggle(controller, marker_re, prefix, label):
    text = controller._panel.text
    try:
        first, last = _sel_line_range(text)
        lines = [text.get(f'{n}.0', f'{n}.end') for n in range(first, last + 1)]
    except tk.TclError as e:
        print(f'Не удалось прочитать строки: {e}')
        return

    content = [line for line in lines if line.strip()]
    if content and all(marker_re.match(line) for line in content):
        # Все содержательные строки уже с этим маркером — снимаем.
        new_lines = [_strip_marker(line, marker_re) for line in lines]
        action = 'снят'
    elif prefix is None:
        # Нумерованный: продолжаем счёт от строки выше, пустые не нумеруем.
        counter = _next_number(text, first)
        new_lines = []
        for line in lines:
            if not line.strip():
                new_lines.append(line)
            else:
                new_lines.append(_add_marker(line, f'{counter}. '))
                counter += 1
        action = 'добавлен'
    else:
        # Маркированный: пустые строки не трогаем.
        new_lines = [
            line if not line.strip() else _add_marker(line, prefix)
            for line in lines
        ]
        action = 'добавлен'

    text.edit_separator()
    try:
        for offset, new in enumerate(new_lines):
            if new != lines[offset]:
                n = first + offset
                text.delete(f'{n}.0', f'{n}.end')
                if new:
                    text.insert(f'{n}.0', new)

        # Одиночная строка без выделения: курсор после маркера
        # при добавлении, после отступа при снятии.
        if first == last and not text.tag_ranges(tk.SEL):
            new_line = text.get(f'{first}.0', f'{first}.end')
            if action == 'добавлен':
                mm = BULLET_RE.match(new_line) or NUMBER_RE.match(new_line)
                col = mm.end() if mm else len(new_line)
            else:
                mm = INDENT_RE.match(new_line)
                col = len(mm.group(0)) if mm else 0
            text.mark_set(tk.INSERT, f'{first}.{col}')
        text.see(tk.INSERT)
    finally:
        text.edit_separator()

    panel = controller._panel
    if hasattr(panel, '_notify_modified'):
        panel._notify_modified()
    controller._status.show_text(f'{label}: {action}')
