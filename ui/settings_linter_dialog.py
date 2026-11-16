# -*- coding: utf-8 -*-
"""Диалог настроек линтера (режим проверки кода)."""

import tkinter as tk
from tkinter import ttk

from core import settings as app_settings


def open_linter_settings_dialog(gui):
    """Открыть окно настроек линтера."""
    dlg = tk.Toplevel(gui.root)
    dlg.title('Настройки: Линтер')
    dlg.geometry('550x400')
    dlg.transient(gui.root)
    dlg.resizable(False, False)
    dlg.configure(bg='#ecf0f1')

    # ==================== Переменные ====================
    linter_modes = {
        'Строгий (Style + Warning + Error)': 'strict',
        'Плавный (Warning + Error)': 'soft',
        'Простой (только Error)': 'simple',
    }
    current_mode = gui.settings_data.get('linter_mode', 'simple')
    current_label = next(
        (label for label, val in linter_modes.items() if val == current_mode),
        'Простой (только Error)'
    )
    linter_mode_var = tk.StringVar(value=current_label)

    def _save():
        gui.settings_data['linter_mode'] = linter_modes[linter_mode_var.get()]
        app_settings.save_settings(gui.settings_data)
        dlg.destroy()

    # ==================== UI ====================
    tk.Label(
        dlg,
        text='Настройки линтера',
        font=('Segoe UI', 14, 'bold'),
        bg='#ecf0f1',
    ).pack(pady=(15, 10), padx=20, anchor='w')

    # --- Блок: Режим ---
    frame = tk.LabelFrame(
        dlg,
        text='Режим проверки кода',
        bg='#ecf0f1',
        font=('Segoe UI', 10, 'bold'),
        padx=10,
        pady=10,
    )
    frame.pack(fill=tk.X, padx=20, pady=5)

    tk.Label(
        frame,
        text='Применяется при сохранении файла, коммите и архивации:',
        bg='#ecf0f1',
        font=('Segoe UI', 10),
        anchor='w',
    ).pack(fill=tk.X)

    combo = ttk.Combobox(
        frame,
        textvariable=linter_mode_var,
        values=list(linter_modes.keys()),
        state='readonly',
        font=('Segoe UI', 10),
    )
    combo.pack(fill=tk.X, pady=(4, 0))

    # Подсказки
    hints_frame = tk.Frame(frame, bg='#ecf0f1')
    hints_frame.pack(fill=tk.X, pady=(8, 0))

    tk.Label(
        hints_frame,
        text='Строгий: блокирует при Style, Warning и Error.\n'
             'Плавный: блокирует при Warning и Error (Style игнорируется).\n'
             'Простой: блокирует только при Error (Style и Warning игнорируются).',
        bg='#ecf0f1',
        fg='#7f8c8d',
        font=('Segoe UI', 9),
        anchor='w',
        justify='left',
    ).pack(fill=tk.X)

    # Кнопки
    btn_frame = tk.Frame(dlg, bg='#ecf0f1')
    btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=20, padx=20)

    tk.Button(
        btn_frame,
        text='Отмена',
        command=dlg.destroy,
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 10),
        padx=15,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.RIGHT, padx=5)

    tk.Button(
        btn_frame,
        text='Сохранить',
        command=_save,
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10),
        padx=15,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.RIGHT, padx=5)

    dlg.grab_set()
    gui.root.wait_window(dlg)