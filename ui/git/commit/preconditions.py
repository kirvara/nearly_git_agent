"""Проверка состояния репозитория перед коммитом."""

import tkinter as tk
from tkinter import messagebox


def check_git_state_before_commit(gui, check_has_changes=True):
    """Проверить состояние репозитория перед коммитом.

    Возвращает True — можно продолжать коммит; False — блокировать.

    check_has_changes=False отключает проверку «нечего коммитить»:
    она переехала в оркестратор (core.commit_flow) и выполняется
    всегда, независимо от настройки git_status_check.
    """
    from core.git_state import (
        conflicted_files,
        has_changes,
        in_progress_operation,
        is_detached_head,
    )

    cwd = gui.agent.cwd

    def _log(text, tag='info'):
        out = gui.git_output
        out.config(state=tk.NORMAL)
        out.insert(tk.END, text + '\n', tag)
        out.see(tk.END)
        out.config(state=tk.DISABLED)

    op = in_progress_operation(cwd=cwd)
    if op is not None:
        msg = (
            f'Идёт операция git: {op}. '
            'Завершите или отмените её перед коммитом.'
        )
        _log('Диагностика: ' + msg, 'fail')
        messagebox.showwarning('Коммит заблокирован', msg)
        return False

    conflicts = conflicted_files(cwd=cwd)
    if conflicts:
        msg = (
            'Есть конфликтные файлы:\n  ' + '\n  '.join(conflicts) +
            '\n\nРазрешите конфликты перед коммитом.'
        )
        _log('Диагностика: конфликты — ' + ', '.join(conflicts), 'fail')
        messagebox.showwarning('Коммит заблокирован', msg)
        return False

    if is_detached_head(cwd=cwd):
        _log('Диагностика: HEAD отсоединён (detached HEAD).', 'warn')
        if not messagebox.askyesno(
            'Detached HEAD',
            'HEAD отсоединён. Коммит создаст отвязанную историю, '
            'которая может потеряться.\n\nВсё равно создать коммит?'
        ):
            _log('Коммит отменён пользователем (detached HEAD).', 'dim')
            return False

    if check_has_changes and not has_changes(cwd=cwd):
        _log('Диагностика: нечего коммитить (нет изменений).', 'dim')
        messagebox.showinfo(
            'Нечего коммитить',
            'В рабочей копии нет изменений для коммита.'
        )
        return False

    _log('Диагностика: состояние репозитория в порядке.', 'ok')
    return True
