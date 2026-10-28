# -*- coding: utf-8 -*-
"""Диалоги работы с ветками: создание и переключение.

Пока — только создание (Шаг 4). Переключение — Шаг 5, ниже.

Почему отдельный модуль, а не кнопки в тулбаре Git:
в перспективе будет отдельная вкладка «Ветки» (граф веток),
и она должна звать те же диалоги, не дублируя код.

Стиль диалогов — по образцу ui/git/git_commit_dialog.py:
tk.Toplevel(gui.root), transient + grab_set, wait_window,
результат через result_holder.

cwd по умолчанию — gui.agent.cwd (текущий репозиторий).
"""

import re
import tkinter as tk
from tkinter import messagebox

from core import git_ops
from ui.git.git_branch_indicator import refresh_branch_label


# Запрещённые в имени ветки последовательности/символы.
# Окончательную проверку всё равно делает git; это лишь ранний фильтр.
_BAD_BRANCH_CHARS = re.compile(r'[\s~^:?*\[\\]|\.\.')


def _validate_branch_name(name):
    """Быстрая проверка имени ветки до вызова git.

    Возвращает:
    - '' — имя выглядит допустимым;
    - строку с причиной — если имя заведомо плохое.
    """
    if not name:
        return 'Имя ветки не может быть пустым'
    if _BAD_BRANCH_CHARS.search(name):
        return 'Имя содержит недопустимые символы (пробел, ~ ^ : ? * [ \\ ] | ..)'
    if name.startswith('/') or name.endswith('/'):
        return 'Имя не может начинаться или заканчиваться на /'
    if name.endswith('.lock'):
        return 'Имя не может заканчиваться на .lock'
    return ''


def ask_branch_name(gui, cwd=None):
    """Диалог создания новой локальной ветки.

    Параметры:
    - gui: объект приложения;
    - cwd: рабочая директория репозитория. None — gui.agent.cwd.

    Возвращает:
    - dict результата run_command — если ветка создана;
    - None — если пользователь отменил (или не создал из-за ошибки валидации).
    """
    if cwd is None:
        cwd = gui.agent.cwd

    dialog = tk.Toplevel(gui.root)
    dialog.title('Создать ветку')
    dialog.geometry('420x160')
    dialog.transient(gui.root)
    dialog.grab_set()
    dialog.configure(bg='#ecf0f1')

    tk.Label(
        dialog,
        text='Имя новой ветки:',
        font=('Segoe UI', 10, 'bold'),
        bg='#ecf0f1',
    ).pack(anchor='w', padx=10, pady=(12, 5))

    name_var = tk.StringVar()
    entry = tk.Entry(
        dialog,
        textvariable=name_var,
        font=('Consolas', 11),
    )
    entry.pack(fill=tk.X, padx=10)
    entry.focus_set()

    result_holder = {'result': None}

    def on_create(event=None):
        name = name_var.get().strip()
        err = _validate_branch_name(name)
        if err:
            messagebox.showwarning('Некорректное имя', err, parent=dialog)
            return
        result = git_ops.git_branch_create(name, cwd=cwd)
        if not result.get('success'):
            messagebox.showerror(
                'Не удалось создать ветку',
                (result.get('stderr') or '').strip() or 'Неизвестная ошибка git',
                parent=dialog,
            )
            return
        result_holder['result'] = result
        dialog.destroy()

    def on_cancel():
        result_holder['result'] = None
        dialog.destroy()

    entry.bind('<Return>', on_create)
    dialog.bind('<Escape>', lambda e: on_cancel())

    btn_frame = tk.Frame(dialog, bg='#ecf0f1')
    btn_frame.pack(fill=tk.X, padx=10, pady=10)

    tk.Button(
        btn_frame,
        text='Отмена',
        command=on_cancel,
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 10),
        padx=15,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.RIGHT, padx=5)

    tk.Button(
        btn_frame,
        text='Создать',
        command=on_create,
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.RIGHT, padx=5)

    dialog.wait_window()

    if result_holder['result'] is not None:
        # Ветка создана — обновляем лейбл в тулбаре Git.
        refresh_branch_label(gui, cwd=cwd)
    return result_holder['result']