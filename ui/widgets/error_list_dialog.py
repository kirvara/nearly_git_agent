"""Модальное окно со списком ошибок и кнопкой «Копировать».

Используется для блокировки архивации (stage='syntax'),
рестарта и других операций, где нужно показать список путей
с возможностью скопировать их в буфер обмена.
"""

from __future__ import annotations

import tkinter as tk


INTRO_ARCHIVE_SYNTAX = (
    'Создание архива в данный момент невозможно, в файле/файлах '
    'обнаружены ошибки синтаксиса/кодировки. Исправьте ошибки '
    'синтаксиса в файле/файлах, повторите попытку архивации.'
)


def show_error_list(
    parent: tk.Misc,
    title: str,
    intro: str,
    lines: list[str],
) -> None:
    """Показать модальное окно: пояснение + readonly-список + кнопки."""
    win = tk.Toplevel(parent)
    win.title(title)
    win.geometry('640x320')
    win.transient(parent)
    win.grab_set()
    win.configure(bg='#ecf0f1')

    tk.Label(
        win, text=intro, justify='left', wraplength=600,
        bg='#ecf0f1', fg='#2c3e50', font=('Segoe UI', 10),
    ).pack(anchor='w', padx=10, pady=(10, 6))

    text = tk.Text(
        win, height=8, width=80, font=('Consolas', 10),
        bg='white', fg='#2c3e50', bd=1, relief=tk.SOLID,
        padx=6, pady=4, highlightthickness=0, wrap='none',
    )
    text.insert('1.0', '\n'.join(lines))
    text.pack(padx=10, fill=tk.BOTH, expand=True)

    # Блокируем ввод, но разрешаем выделение мышью и Ctrl+C/навигацию.
    _NAV_KEYSYMS = {
        'Left', 'Right', 'Up', 'Down', 'Home', 'End',
        'Prior', 'Next', 'Shift_L', 'Shift_R',
        'Control_L', 'Control_R',
    }

    def _on_key(event):
        if event.keysym in _NAV_KEYSYMS:
            return None
        if event.state & 0x4 and event.keysym.lower() in ('c', 'insert'):
            return None  # Ctrl+C / Ctrl+Insert
        return 'break'

    text.bind('<Key>', _on_key)

    buttons = tk.Frame(win, bg='#ecf0f1')
    buttons.pack(pady=10)

    def _copy():
        try:
            win.clipboard_clear()
            win.clipboard_append(text.get('1.0', 'end-1c'))
        except tk.TclError:
            pass

    tk.Button(
        buttons, text='Копировать', command=_copy,
        bg='#3498db', fg='white', bd=0, padx=16, pady=5,
        cursor='hand2',
    ).pack(side=tk.LEFT, padx=4)

    tk.Button(
        buttons, text='Ок', command=win.destroy,
        bg='#95a5a6', fg='white', bd=0, padx=16, pady=5,
        cursor='hand2',
    ).pack(side=tk.LEFT, padx=4)

    win.bind('<Escape>', lambda e: win.destroy())
    win.focus_set()