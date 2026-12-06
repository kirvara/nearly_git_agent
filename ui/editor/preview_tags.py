"""Настройка визуальных тегов для панели превью (Tkinter Text)."""
import tkinter as tk

from ui.editor.highlight import COLORS
from ui.editor.markdown_parser import (
    TAG_BOLD,
    TAG_CODE,
    TAG_H1,
    TAG_H2,
    TAG_H3,
    TAG_ITALIC,
    TAG_LIST,
)


def setup_tags(text_widget, size_pts):
    """Навесить все теги (цвета, шрифты, подсветка) на виджет Text."""
    # --- Базовые теги ---
    text_widget.tag_config('dim', foreground='#95a5a6')
    text_widget.tag_config('info', foreground='#3498db')
    text_widget.tag_config('warn', foreground='#f39c12')
    text_widget.tag_config('path', foreground='#2ecc71')

    # --- Теги для поиска ---
    text_widget.tag_config('find_all', background='#f39c12', foreground='#2c3e50')
    text_widget.tag_config('find_current', background='#e74c3c', foreground='white')

    # --- Теги для подсветки синтаксиса (Python) ---
    for tag, color in COLORS.items():
        text_widget.tag_config(f'syntax_{tag}', foreground=color)

    # --- Теги для Markdown ---
    text_widget.tag_config(TAG_H1, font=('Consolas', 16, 'bold'), foreground='#e74c3c')
    text_widget.tag_config(TAG_H2, font=('Consolas', 14, 'bold'), foreground='#e67e22')
    text_widget.tag_config(TAG_H3, font=('Consolas', 12, 'bold'), foreground='#f1c40f')
    text_widget.tag_config(TAG_BOLD, font=('Consolas', 10, 'bold'))
    text_widget.tag_config(TAG_ITALIC, font=('Consolas', 10, 'italic'))
    text_widget.tag_config(TAG_CODE, font=('Courier New', 10), background='#34495e')
    text_widget.tag_config(TAG_LIST, foreground='#3498db')

    # --- Теги для визуального форматирования .txt/.im ---
    text_widget.tag_config('fmt_bold', font=('Consolas', 10, 'bold'))
    text_widget.tag_config('fmt_italic', font=('Consolas', 10, 'italic'))
    text_widget.tag_config('fmt_h1', font=('Consolas', 18, 'bold'))
    text_widget.tag_config('fmt_h2', font=('Consolas', 16, 'bold'))
    text_widget.tag_config('fmt_h3', font=('Consolas', 14, 'bold'))
    text_widget.tag_config('fmt_h4', font=('Consolas', 12, 'bold'))

        # --- Теги для размеров шрифта ---
    for s in size_pts:
        text_widget.tag_config(f'fmt_size_{s}', font=('Consolas', s))

    # Выделение перекрывает подсветку и теги Markdown: без этого
    # код-блок при «Выделить всё» перебивает фон и цвет выделения.
    text_widget.tag_raise('sel')
    # inactiveselectionbackground есть не во всех сборках Tk.
    try:
        text_widget.config(inactiveselectionbackground='#2d4a66')
    except tk.TclError:
        pass

    # text_widget.config(inactiveselectionbackground='#2d4a66')

    # Поиск должен перекрывать подсветку и оставаться видимым
    # даже под выделением.
    text_widget.tag_raise('find_current')
    text_widget.tag_raise('find_all')