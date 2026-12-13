"""Логика закрытия окна NearlyGitAgent GUI.

Вынесено из ui/gui.py (рефакторинг 2026-10-23).

- on_closing(gui) — обработчик WM_DELETE_WINDOW (крестик / Файл → Выход);
- archive_on_close_now(gui) -> bool — синхронная архивация при закрытии;
- show_close_syntax_dialog(gui, issues) -> str — F-диалог для syntax;
- show_close_error_dialog(gui, title, message) -> bool — F-диалог для pc/cloud;
- show_close_archive_dialog(gui) -> str — основной диалог [Архивировать/Выход/Отмена].

Логика:
- archive_on_close=False — закрываемся сразу;
- archive_on_close_ask=True — диалог [Архивировать] [Выход без архивации] [Отмена];
- иначе — архивируем молча;
- при syntax/pc/cloud — F-диалог, «Отмена» отменяет закрытие.
"""

import tkinter as tk

from core import logger as session_logger


def _destroy(gui):
    """Записать session_close и уничтожить главное окно."""
    try:
        session_logger.close_session(getattr(gui.agent, 'session_id', None))
    except Exception as e:
        print(f'Журнал сессий: ошибка при закрытии сессии: {e}')
    gui.root.destroy()


def on_closing(gui):
    """Закрытие окна.

    1. Отменить таймер архивации.
    2. Если archive_on_close=False — закрываемся сразу.
    3. Если archive_on_close_ask=True — диалог [Архивировать/Выход/Отмена].
    4. Иначе — архивируем молча.
    5. «Архивировать» — синхронный do_archive_once, потом закрытие.
    6. При syntax/pc/cloud — F-диалог, «Отмена» отменяет закрытие.
    """
    if gui._archive_timer_id is not None:
        try:
            gui.root.after_cancel(gui._archive_timer_id)
        except Exception:
            pass
        gui._archive_timer_id = None

    if not gui.settings_data.get('archive_on_close', True):
        _destroy(gui)
        return

    ask = gui.settings_data.get('archive_on_close_ask', True)

    if ask:
        answer = show_close_archive_dialog(gui)
        if answer == 'cancel':
            gui._schedule_archive_tick()
            return
        if answer == 'exit_no_archive':
            _destroy(gui)
            return

    if not archive_on_close_now(gui):
        gui._schedule_archive_tick()
        return

    _destroy(gui)


def archive_on_close_now(gui) -> bool:
    """Синхронная архивация при закрытии.

    Возвращает True, если можно закрываться; False — отмена
    закрытия (F-диалог: пользователь выбрал «Исправить»/«Отмена»).
    """
    from tkinter import messagebox

    from core.archive import ArchiveReason
    from core.archive_flow import do_archive_once

    project_root = gui.agent.cwd or ''
    settings_snapshot = dict(gui.settings_data)

    try:
        result = do_archive_once(
            project_root,
            settings_snapshot,
            ArchiveReason.CLOSE,
        )
    except Exception as e:
        try:
            messagebox.showerror(
                'Ошибка архивации при закрытии',
                f'Не удалось создать архив: {e}',
            )
        except Exception:
            pass
        return False

    # P1: барьер синтаксиса — F-диалог «Исправить / Выйти без архива»
    if result.stage == 'syntax':
        answer = show_close_syntax_dialog(gui, result.issues or [])
        return answer == 'exit'

    if result.stage == 'empty':
        return True

    if result.stage == 'pc':
        return show_close_error_dialog(
            gui,
            'Архив не создан',
            result.pc_message or 'Не удалось создать архив.',
        )
    if result.stage == 'cloud':
        return show_close_error_dialog(
            gui,
            'Облако недоступно',
            'Архив создан на диске, но не скопирован в облако.\n'
            f'Путь: {result.archive_path}\n'
            + (result.cloud_message or ''),
        )

    # done — молча (A: успех при закрытии без окна)
    return True


def show_close_syntax_dialog(gui, issues) -> str:
    """F-диалог при закрытии: syntax-ошибки.

    Возвращает 'exit' (выйти без архива) или 'fix' (отмена закрытия).
    """
    from tkinter import messagebox

    from ui.widgets.error_list_format import format_issues_for_dialog

    root = gui.agent.cwd or ''
    lines = format_issues_for_dialog(issues, root)
    body = (
        'Обнаружены синтаксические ошибки, архив не создан.\n'
        'Исправьте синтаксис и повторите попытку.\n\n'
        + '\n'.join(lines[:10])
    )
    if len(lines) > 10:
        body += f'\n…и ещё {len(lines) - 10}'

    return 'exit' if messagebox.askyesno(
        'Архив не создан',
        body + '\n\nВсё равно выйти?',
    ) else 'fix'


def show_close_error_dialog(gui, title: str, message: str) -> bool:
    """F-диалог при закрытии: pc/cloud. True = выйти, False = отмена."""
    from tkinter import messagebox
    return messagebox.askyesno(
        title,
        message + '\n\nВсё равно выйти?',
    )


def show_close_archive_dialog(gui) -> str:
    """Диалог при закрытии: Архивировать / Выход без архивации / Отмена.

    Возвращает: 'archive' | 'exit_no_archive' | 'cancel'.
    """
    dialog = tk.Toplevel(gui.root)
    dialog.title('Закрытие')
    dialog.geometry('480x200')
    dialog.resizable(False, False)
    dialog.transient(gui.root)
    dialog.grab_set()
    dialog.configure(bg='#ecf0f1')

    result = {'answer': 'cancel'}

    tk.Label(
        dialog,
        text='Создать архив изменений перед выходом?',
        font=('Segoe UI', 11, 'bold'),
        bg='#ecf0f1',
        fg='#2c3e50',
    ).pack(pady=(25, 20))

    btn_frame = tk.Frame(dialog, bg='#ecf0f1')
    btn_frame.pack(pady=10)

    def close(answer):
        result['answer'] = answer
        dialog.destroy()

    tk.Button(
        btn_frame,
        text='Архивировать',
        command=lambda: close('archive'),
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=20, pady=5,
        bd=0,
        cursor='hand2',
        activebackground='#229954',
        activeforeground='white',
    ).pack(side=tk.LEFT, padx=5)

    tk.Button(
        btn_frame,
        text='Выход без архивации',
        command=lambda: close('exit_no_archive'),
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 10),
        padx=20, pady=5,
        bd=0,
        cursor='hand2',
        activebackground='#7f8c8d',
        activeforeground='white',
    ).pack(side=tk.LEFT, padx=5)

    tk.Button(
        btn_frame,
        text='Отмена',
        command=lambda: close('cancel'),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=20, pady=5,
        bd=0,
        cursor='hand2',
        activebackground='#2980b9',
        activeforeground='white',
    ).pack(side=tk.LEFT, padx=5)

    dialog.protocol('WM_DELETE_WINDOW', lambda: close('cancel'))
    dialog.bind('<Return>', lambda e: close('archive'))
    dialog.bind('<Escape>', lambda e: close('cancel'))

    dialog.wait_window()
    return result['answer']
