"""Диалоги работы с ветками: создание и переключение.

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
from core.git_state import dirty_status
from ui.git.git_branch_indicator import refresh_branch_label
from ui.text_helpers import (
    attach_entry_context_menu,
    attach_entry_copy_bindings,
)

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


def _friendly_switch_error(stderr):
    """Перевести типовую ошибку git checkout в понятный русский текст.

    Возвращает:
    - строку с объяснением — если ошибка распознана;
    - '' — если случай незнакомый (тогда покажем stderr как есть).
    """
    text = (stderr or '').lower()
    overwritten = (
        'would be overwritten by checkout' in text
        or 'please commit your changes or stash' in text
    )
    if overwritten:
        return (
            'В рабочей папке есть незакоммиченные изменения, которые '
            'будут перезаписаны при переключении.\n\n'
            'Сначала закоммитьте изменения (или спрячьте их: git stash), '
            'затем повторите переключение.'
        )
    unknown_path = (
        'did not match any file(s) known to git' in text
        or ('pathspec' in text and 'did not match' in text)
    )
    if unknown_path:
        return 'Ветка не найдена. Возможно, она была удалена. Обновите список.'
    if 'already checked out' in text:
        return 'Эта ветка уже используется в другом рабочем дереве (git worktree).'
    if 'not a git repository' in text:
        return 'Текущая папка не является git-репозиторием.'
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

    # --- Хоткеи и контекстное меню для поля ввода ---
    attach_entry_context_menu(entry, dialog)
    attach_entry_copy_bindings(entry, dialog)
    # ------------------------------------------------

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


def ask_branch_switch(gui, cwd=None):
    """Диалог переключения на существующую локальную ветку.

    Параметры:
    - gui: объект приложения;
    - cwd: рабочая директория репозитория. None — gui.agent.cwd.

    Возвращает:
    - dict результата run_command — если переключение выполнено;
    - None — если пользователь отменил (или переключение
      заблокировано барьером незакоммиченных изменений).
    """
    if cwd is None:
        cwd = gui.agent.cwd

    # Барьер до диалога выбора: при грязном дереве переключать всё
    # равно нельзя — незачем давать выбирать ветку. Та же политика,
    # что в консоли (ui.console_ui.execute), — единый dirty_status.
    dirty = dirty_status(cwd=cwd)
    if dirty is None:
        messagebox.showerror(
            'Git',
            'Не удалось получить состояние репозитория (git status). '
            'Переключение отменено.',
            parent=gui.root,
        )
        return None
    if dirty:
        messagebox.showerror(
            'Переключение заблокировано',
            'В рабочей папке есть незакоммиченные изменения:\n\n'
            f'{dirty}\n\n'
            'Сначала закоммитьте изменения (`коммит <текст>`) '
            'или спрячьте их (`git stash`).',
            parent=gui.root,
        )
        return None

    branches = git_ops.git_branch_list(cwd=cwd)
    if not branches:
        messagebox.showinfo('Ветки', 'Локальных веток не найдено', parent=gui.root)
        return None

    dialog = tk.Toplevel(gui.root)
    dialog.title('Переключиться на ветку')
    dialog.geometry('420x300')
    dialog.transient(gui.root)
    dialog.grab_set()
    dialog.configure(bg='#ecf0f1')

    tk.Label(
        dialog,
        text='Выберите ветку:',
        font=('Segoe UI', 10, 'bold'),
        bg='#ecf0f1',
    ).pack(anchor='w', padx=10, pady=(12, 5))

    listbox = tk.Listbox(
        dialog,
        font=('Consolas', 11),
        activestyle='none',
        exportselection=False,
    )
    listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

    for b in branches:
        name = b['name']
        if b['is_current']:
            listbox.insert(tk.END, f'{name}  (текущая)')
        else:
            listbox.insert(tk.END, name)

    # Стартовое выделение — первая не текущая ветка (или первая вообще).
    default_idx = 0
    for i, b in enumerate(branches):
        if not b['is_current']:
            default_idx = i
            break
    listbox.selection_set(default_idx)
    listbox.activate(default_idx)
    listbox.focus_set()

    result_holder = {'result': None}

    def on_switch(event=None):
        sel = listbox.curselection()
        if not sel:
            return
        target = branches[sel[0]]
        if target['is_current']:
            messagebox.showinfo('Ветка', 'Эта ветка уже текущая', parent=dialog)
            return
        result = git_ops.git_branch_switch(target['name'], cwd=cwd)
        if not result.get('success'):
            raw = (result.get('stderr') or '').strip()
            friendly = _friendly_switch_error(raw)
            if friendly:
                detail = f'\n\nПодробности git:\n{raw}' if raw else ''
                messagebox.showerror(
                    'Не удалось переключиться',
                    friendly + detail,
                    parent=dialog,
                )
            else:
                messagebox.showerror(
                    'Не удалось переключиться',
                    raw or 'Неизвестная ошибка git',
                    parent=dialog,
                )
            return
        result_holder['result'] = result
        dialog.destroy()

    def on_cancel():
        result_holder['result'] = None
        dialog.destroy()

    listbox.bind('<Double-Button-1>', on_switch)
    listbox.bind('<Return>', on_switch)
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
        text='Переключить',
        command=on_switch,
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.RIGHT, padx=5)

    dialog.wait_window()

    if result_holder['result'] is not None:
        refresh_branch_label(gui, cwd=cwd)
    return result_holder['result']
