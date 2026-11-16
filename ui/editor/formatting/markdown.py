# -*- coding: utf-8 -*-
"""Форматирование Markdown (жирный, курсив, заголовки) в редакторе."""

import tkinter as tk


def apply_format(controller, fmt_type):
    """Применить форматирование к выделенному тексту."""
    text_widget = controller._panel.text

    # Определяем .md это или .txt/.im
    full_path = controller._panel.get_full_path() or ''
    is_markdown = full_path.lower().endswith('.md')

    # Если файл НЕ .md — уходим в ветку визуальных тегов
    if not is_markdown:
        controller._apply_visual_format(fmt_type)
        return

    # Если нет выделения — сообщаем и выходим.
    try:
        sel_start = text_widget.index(tk.SEL_FIRST)
        sel_end = text_widget.index(tk.SEL_LAST)
        selected_text = text_widget.get(sel_start, sel_end)
    except tk.TclError:
        controller._status.show_text('Выделите текст для форматирования')
        return

    # Если выделение пустое (например, кликнули в пустое место) — не применяем
    if not selected_text.strip():
        controller._status.show_text('Выделите текст для форматирования')
        return

    # Формируем замену
    if fmt_type == 'bold':
        new_text = f'**{selected_text}**'
    elif fmt_type == 'italic':
        new_text = f'*{selected_text}*'
    elif fmt_type == 'bold_italic':
        new_text = f'***{selected_text}***'
    elif fmt_type.startswith('H'):
        level = fmt_type[1]
        new_text = f'{"#" * int(level)} {selected_text}'
    else:
        return

    # Пытаемся заменить (если поле read-only — выбросит TclError)
    try:
        text_widget.delete(sel_start, sel_end)
        text_widget.insert(sel_start, new_text)
        text_widget.focus_set()
        
        # Получаем позиции для нового форматирования
        end_idx = f'{sel_start}+{len(new_text)}c'
        text_widget.mark_set(tk.INSERT, end_idx)
        
        controller._panel._notify_modified()
        controller._status.show_text('Форматирование применено')
        
        # --- ФИКС: Перерисовка Markdown-тегов вручную ---
        try:
            from ui.editor.markdown_parser import (
                TAG_BOLD,
                TAG_H1,
                TAG_H2,
                TAG_H3,
                TAG_ITALIC,
            )
        except ImportError:
            return # Если парсер не найден, выходим (теги останутся как есть)

        # 1. Удаляем старые теги форматирования со всего текста
        text_widget.tag_remove(TAG_H1, '1.0', tk.END)
        text_widget.tag_remove(TAG_H2, '1.0', tk.END)
        text_widget.tag_remove(TAG_H3, '1.0', tk.END)
        text_widget.tag_remove(TAG_BOLD, '1.0', tk.END)
        text_widget.tag_remove(TAG_ITALIC, '1.0', tk.END)
        
        # 2. Накладываем нужный тег ровно на измененный кусок
        if fmt_type == 'bold':
            text_widget.tag_add(TAG_BOLD, sel_start, end_idx)
        elif fmt_type == 'italic':
            text_widget.tag_add(TAG_ITALIC, sel_start, end_idx)
        elif fmt_type == 'bold_italic':
            text_widget.tag_add(TAG_BOLD, sel_start, end_idx)
            text_widget.tag_add(TAG_ITALIC, sel_start, end_idx)
        elif fmt_type.startswith('H'):
            level = fmt_type[1]
            if level == '1': text_widget.tag_add(TAG_H1, sel_start, end_idx)
            elif level == '2': text_widget.tag_add(TAG_H2, sel_start, end_idx)
            elif level == '3': text_widget.tag_add(TAG_H3, sel_start, end_idx)
            # H4 можно добавить по аналогии, если он есть в markdown_parser.py

    except tk.TclError:
        controller._status.show_text('Редактор в режиме "Только чтение"')