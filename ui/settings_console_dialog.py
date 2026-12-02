"""Диалог настроек консоли."""

import tkinter as tk
from tkinter import messagebox

from core import settings as app_settings


def open_console_settings_dialog(gui):
    """Открыть окно настроек консоли."""
    dlg = tk.Toplevel(gui.root)
    dlg.title('Настройки: Консоль')
    dlg.geometry('600x160')
    dlg.transient(gui.root)
    dlg.resizable(False, False)
    dlg.configure(bg='#ecf0f1')

    # Переменные
    barrier_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('tests_before_dangerous', True))
    )

    def _toggle_barrier():
        """Снятие галочки барьера — только через подтверждение.

        Результаты тестов на этот диалог не влияют: он про отключение
        защиты в целом. Постановка галочки — свободно, без диалога.
        """
        if barrier_var.get():
            return  # постановка — свободно
        if not messagebox.askyesno(
            'Отключить барьер тестов?',
            'Опасные команды (merge, pull, restore, stash, push) будут\n'
            'выполняться без прогона тестов. Ошибочный код может попасть\n'
            'в рабочую копию и в удалённый репозиторий.\n\n'
            'Отключить барьер?',
        ):
            barrier_var.set(True)

    def _save():
        gui.settings_data['tests_before_dangerous'] = barrier_var.get()
        app_settings.save_settings(gui.settings_data)
        dlg.destroy()

    # --- UI ---
    tk.Label(
        dlg, text='Настройки консоли',
        font=('Segoe UI', 14, 'bold'), bg='#ecf0f1'
    ).pack(pady=(15, 10), padx=20, anchor='w')

    tk.Checkbutton(
        dlg, text='Прогонять тесты перед опасными командами',
        variable=barrier_var, command=_toggle_barrier,
        bg='#ecf0f1', font=('Segoe UI', 10), anchor='w'
    ).pack(fill=tk.X, padx=20, pady=4)

    # Кнопки
    btn_frame = tk.Frame(dlg, bg='#ecf0f1')
    btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=15, padx=20)

    tk.Button(
        btn_frame, text='Отмена', command=dlg.destroy,
        bg='#95a5a6', fg='white', font=('Segoe UI', 10), padx=15, bd=0,
        cursor='hand2'
    ).pack(side=tk.RIGHT, padx=5)

    tk.Button(
        btn_frame, text='Сохранить', command=_save,
        bg='#27ae60', fg='white', font=('Segoe UI', 10), padx=15, bd=0,
        cursor='hand2'
    ).pack(side=tk.RIGHT, padx=5)

    dlg.grab_set()
    gui.root.wait_window(dlg)
