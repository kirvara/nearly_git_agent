# -*- coding: utf-8 -*-
"""Индикатор раскладки клавиатуры (Windows) для GUI NearlyGitAgent.

Использование:

    from ui.layout import attach_layout_indicator
    ...
    attach_layout_indicator(parent_frame, gui)

Создаёт два виджета в parent_frame:
- tk.Label «●» — кружок, цвет зависит от раскладки
- tk.Label «ENG» / «РУС» — текстовая метка

Запускает цикл обновления каждые 300 мс через gui.root.after.
Сохраняет ссылки в gui.layout_dot и gui.layout_label (для отладки).
"""

import tkinter as tk
import ctypes


def get_keyboard_layout():
    """
    Определить текущую раскладку клавиатуры (Windows).
    Возвращает: 'ENG', 'РУС' или '???'
    """
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        thread_id = user32.GetWindowThreadProcessId(hwnd, None)
        layout = user32.GetKeyboardLayout(thread_id)
        lang_id = layout & 0xFFFF

        langs = {
            0x0409: 'ENG',   # English US
            0x0809: 'ENG',   # English UK
            0x0419: 'РУС',   # Russian
            0x0422: 'УКР',   # Ukrainian
            0x0423: 'БЕЛ',   # Belarusian
            0x040C: 'FRA',   # French
            0x0407: 'DEU',   # German
        }
        return langs.get(lang_id, '???')
    except Exception:
        return '???'


def attach_layout_indicator(parent_frame, gui, bg='#34495e'):
    """
    Вставить индикатор раскладки (● ENG/РУС) в parent_frame.

    Параметры:
    - parent_frame: tk.Frame, куда положить индикатор
    - gui: экземпляр NearlyGitAgentGUI (нужен gui.root для after)
    - bg: цвет фона (по умолчанию тёмный, как панели управления)

    Возвращает:
    - (dot_label, text_label) — ссылки на виджеты
    """
    dot = tk.Label(
        parent_frame,
        text='●',
        font=('Segoe UI', 16),
        bg=bg,
        fg='#2ecc71'
    )
    dot.pack(side=tk.LEFT, padx=(10, 2))

    label = tk.Label(
        parent_frame,
        text='ENG',
        font=('Segoe UI', 9, 'bold'),
        bg=bg,
        fg='white',
        width=4,
        anchor=tk.W
    )
    label.pack(side=tk.LEFT, padx=(0, 10))

    # Сохраняем ссылки в gui (для возможной отладки)
    gui.layout_dot = dot
    gui.layout_label = label

    def update():
        layout = get_keyboard_layout()
        if layout == 'ENG':
            color = '#2ecc71'   # зелёный
        elif layout == 'РУС':
            color = '#e74c3c'   # красный
        else:
            color = '#ecf0f1'   # белый
        try:
            dot.config(fg=color)
            label.config(text=layout)
        except tk.TclError:
            return  # окно закрыто
        gui.root.after(300, update)

    update()

    return dot, label