# -*- coding: utf-8 -*-
"""Настройка визуальной темы (Spyder Dark) для панели предпросмотра."""

import tkinter as tk

SIZE_PTS = tuple(range(10, 19))


def apply_theme(text_widget, line_numbers_widget):
    """Применяет темную тему и настраивает теги подсветки синтаксиса."""
    from ui.editor.preview_tags import setup_tags
    setup_tags(text_widget, SIZE_PTS)
    
    line_numbers_widget.config(
        background='#19232d',
        foreground='#7f8c8d',
        font=('Consolas', 10)
    )
    
    text_widget.config(
        bg='#19232d',
        fg='#dfe1e2',
        insertbackground='white',
        font=('Consolas', 10)
    )