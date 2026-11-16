# -*- coding: utf-8 -*-
"""Вспомогательные функции форматирования (размер, код, 80 символов)."""

import tkinter as tk

from ui.editor.markdown_parser import TAG_CODE


def apply_size(controller, pt):
    """Применить размер шрифта к выделенному тексту (.txt/.im)."""
    full_path = controller._panel.get_full_path() or ''
    is_markdown = full_path.lower().endswith('.md')

    if is_markdown:
        controller._status.show_text('Размер доступен только для .txt/.im')
        return

    text_widget = controller._panel.text
    try:
        sel_start = text_widget.index(tk.SEL_FIRST)
        sel_end = text_widget.index(tk.SEL_LAST)
    except tk.TclError:
        controller._status.show_text('Выделите текст для изменения размера')
        return

    if not text_widget.get(sel_start, sel_end).strip():
        controller._status.show_text('Выделите текст для изменения размера')
        return

    try:
        controller._panel.apply_size(sel_start, sel_end, pt)
        text_widget.focus_set()
        controller._status.show_text(f'Размер {pt} pt применён')
    except tk.TclError:
        controller._status.show_text('Редактор в режиме "Только чтение"')


def apply_code_block(controller):
    """Обернуть выделенный текст в блок кода (```) или вставить пустой."""
    text_widget = controller._panel.text
    full_path = controller._panel.get_full_path() or ''
    is_markdown = full_path.lower().endswith('.md')

    if not is_markdown:
        controller._status.show_text('Вставка кода доступна только в .md файлах')
        return

    try:
        sel_start = text_widget.index(tk.SEL_FIRST)
        sel_end = text_widget.index(tk.SEL_LAST)
        selected_text = text_widget.get(sel_start, sel_end)
    except tk.TclError:
        # Нет выделения — вставляем пустой блок
        text_widget.insert(tk.INSERT, "```\n\n```\n")
        text_widget.mark_set(tk.INSERT, "insert-5c")
        text_widget.focus_set()
        controller._panel._notify_modified()
        controller._status.show_text('Вставлен блок кода')
        return

    if not selected_text.strip():
        controller._status.show_text('Выделите текст для оборачивания в код')
        return

    # Если текст выделен — оборачиваем
    new_text = f"```\n{selected_text}\n```"
    try:
        text_widget.delete(sel_start, sel_end)
        text_widget.insert(sel_start, new_text)
        text_widget.focus_set()

        # Принудительно удаляем теги кода со всего текста, чтобы парсер не красил лишнее
        text_widget.tag_remove(TAG_CODE, '1.0', tk.END)

        # Теперь накладываем тег кода ровно на наш блок
        text_widget.tag_add(TAG_CODE, sel_start, f'{sel_start}+{len(new_text)}c')

        text_widget.mark_set(tk.INSERT, f'{sel_start}+{len(new_text)}c')
        controller._panel._notify_modified()
        controller._status.show_text('Текст обёрнут в блок кода')

    except tk.TclError:
        controller._status.show_text('Редактор в режиме "Только чтение"')


def format_80_chars(controller):
    """Разбить выделенные строки по 80 символов (по ближайшему пробелу)."""
    text_widget = controller._panel.text
    try:
        sel_start = text_widget.index(tk.SEL_FIRST)
        sel_end = text_widget.index(tk.SEL_LAST)
    except tk.TclError:
        controller._status.show_text('Выделите текст для форматирования')
        return

    selected_text = text_widget.get(sel_start, sel_end)
    if not selected_text.strip():
        controller._status.show_text('Выделите текст для форматирования')
        return

    def wrap_line(line: str, limit: int = 80) -> str:
        if len(line) <= limit:
            return line
        split_pos = line.rfind(' ', 0, limit + 1)
        if split_pos == -1:
            split_pos = limit
        return line[:split_pos] + '\n' + wrap_line(line[split_pos+1:], limit)

    lines = selected_text.split('\n')
    new_lines = [wrap_line(l, 80) for l in lines]
    new_text = '\n'.join(new_lines)

    text_widget.delete(sel_start, sel_end)
    text_widget.insert(sel_start, new_text)

    controller._panel._notify_modified()
    controller._status.show_text('Выделенный блок разбит по 80 символов')

    text_widget.focus_set()
    controller._on_selection_changed()