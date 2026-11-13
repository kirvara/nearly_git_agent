# -*- coding: utf-8 -*-
"""Визуальное форматирование для .txt/.im файлов (Tkinter-теги)."""

import tkinter as tk


def apply_visual_format(controller, fmt_type):
    """Наложить визуальный Tkinter-тег на выделенный текст (.txt/.im)."""
    text_widget = controller._panel.text

    try:
        sel_start = text_widget.index(tk.SEL_FIRST)
        sel_end = text_widget.index(tk.SEL_LAST)
    except tk.TclError:
        controller._status.show_text('Выделите текст для форматирования')
        return

    if not text_widget.get(sel_start, sel_end).strip():
        controller._status.show_text('Выделите текст для форматирования')
        return

    tag_map = {
        'bold': ['fmt_bold'],
        'italic': ['fmt_italic'],
        'bold_italic': ['fmt_bold', 'fmt_italic'],
        'H1': ['fmt_h1'],
        'H2': ['fmt_h2'],
        'H3': ['fmt_h3'],
        'H4': ['fmt_h4'],
    }
    tags = tag_map.get(fmt_type)
    if not tags:
        return

    try:
        for tag in tags:
            text_widget.tag_add(tag, sel_start, sel_end)
        text_widget.focus_set()
        controller._panel._notify_modified()
        controller._status.show_text('Форматирование применено')
        controller._panel.mark_visual_changed() # Активирует кнопку "Сохранить"
    except tk.TclError:
        controller._status.show_text('Редактор в режиме "Только чтение"')