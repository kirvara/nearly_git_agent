"""Создание базовых виджетов для панели предпросмотра (Tkinter)."""

import tkinter as tk
from tkinter import ttk

from ui.h_scroll import attach_horizontal_scroll


def build_editor_widgets(parent_frame):
    """Создает и упаковывает виджеты: номера строк, текст и скроллбар."""

    # --- Номера строк ---
    line_numbers = tk.Text(
        parent_frame, width=4, padx=4, takefocus=0, border=0,
        background='#19232d', foreground='#7f8c8d', state='disabled',
        font=('Consolas', 10), wrap=tk.NONE
    )
    line_numbers.pack(side=tk.LEFT, fill=tk.Y)

    # --- Контейнер для текста и Canvas ---
    text_container = tk.Frame(parent_frame, bg='#19232d')
    text_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # --- Canvas для вертикальной линии (накладываем через place) ---
    ruler_canvas = tk.Canvas(
        text_container,
        bg='#19232d',
        highlightthickness=0,
        bd=0
    )
    ruler_canvas.place(x=0, y=0, relwidth=1, relheight=1)

    # --- Text (накладываем поверх Canvas; pack вместо place,
    #     чтобы h_scroll мог добавить полосу снизу) ---
    text = tk.Text(
        text_container,
        font=('Consolas', 10),
        wrap=tk.NONE,
        bg='#19232d',
        fg='#dfe1e2',
        insertbackground='white',
        padx=8, pady=8, bd=0,
        highlightthickness=0,
        state=tk.NORMAL,
        undo=True,
        autoseparators=True,
        maxundo=-1,
    )
    text.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    # --- Скролл ---
    scroll_y = ttk.Scrollbar(parent_frame, orient=tk.VERTICAL, command=text.yview)
    scroll_y.pack(side=tk.RIGHT, fill=tk.Y)

    line_numbers.config(yscrollcommand=scroll_y.set)

    # --- Горизонтальный скролл NGA ---
    attach_horizontal_scroll(text, text_container)

    return line_numbers, text, scroll_y, ruler_canvas