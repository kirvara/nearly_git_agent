"""Логика закрытия окна NearlyGitAgent GUI.

Вынесено из ui/gui.py (рефакторинг 2026-10-23).

- on_closing(gui) — обработчик WM_DELETE_WINDOW (крестик / Файл → Выход);
- archive_on_close_now(gui) -> bool — синхронная архивация при закрытии;
- show_close_syntax_dialog(gui, issues) -> str — F-диалог для syntax;
- show_close_error_dialog(gui, title, message) -> bool — F-диалог для pc/cloud;
- show_close_archive_dialog(gui) -> str — основной диалог [Архивировать/Выход/Отмена];
- install_end_session_handler(gui) — перехват завершения сеанса Windows
  (WM_QUERYENDSESSION/WM_ENDSESSION);
- restore_wndproc() — вернуть родную оконную процедуру перед destroy().

Логика:
- archive_on_close=False — закрываемся сразу;
- archive_on_close_ask=True — диалог [Архивировать] [Выход без архивации] [Отмена];
- иначе — архивируем молча;
- при syntax/pc/cloud — F-диалог, «Отмена» отменяет закрытие.

Завершение сеанса (Завершение работы, выход из учётной записи):
записывается session_close с result: 'ok' — без диалогов и архивации
(на реакцию системы у приложения секунды). Крестик поведение
не меняет: сессия остаётся повисшей, её судьбу решает следующий
запуск (core/logger.py).
"""

import sys
import tkinter as tk


def _destroy(gui):
    """Уничтожить главное окно.

    Запись session_close при выходе НЕ выполняется: сессия остаётся
    повисшей, её судьбу решает следующий запуск (core/logger.py).
    Исключение — завершение сеанса: там session_close с result: 'ok'
    пишет обработчик WM_ENDSESSION (см. install_end_session_handler).
    """
    restore_wndproc()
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


# ==================== Завершение сеанса Windows ====================

if sys.platform == 'win32':
    import ctypes
    WM_QUERYENDSESSION = 0x0011
    WM_ENDSESSION = 0x0016
    GWLP_WNDPROC = -4
    _user32 = ctypes.windll.user32
    WNDPROC = ctypes.WINFUNCTYPE(
        ctypes.c_ssize_t,
        ctypes.c_void_p,
        ctypes.c_uint,
        ctypes.c_size_t,
        ctypes.c_ssize_t,
    )
    _user32.CallWindowProcW.restype = ctypes.c_ssize_t
    _user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    _user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    _user32.GetParent.restype = ctypes.c_ssize_t
    _user32.GetParent.argtypes = [ctypes.c_void_p]
    GA_ROOT = 2
    _user32.GetAncestor.restype = ctypes.c_ssize_t
    _user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]

    _user32.GetWindowLongPtrW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
    ]
    _user32.SetWindowLongPtrW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_void_p,
    ]
    _user32.CallWindowProcW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint,
        ctypes.c_size_t,
        ctypes.c_ssize_t,
    ]


# Держим глобально: если отпустить, GC уничтожит колбэк,
# и оконная процедура укажет в мёртвую память.
_prev_wndproc = None
_shutdown_hwnd = None
_shutdown_closed = False


def _write_shutdown_close(gui):
    """Однократно записать session_close (result: 'ok') в журнал.

    Без диалогов и архивации: на реакцию системы у приложения
    секунды, синхронная архивация сюда не укладывается.
    """
    global _shutdown_closed
    if _shutdown_closed:
        return
    _shutdown_closed = True
    try:
        from core.logger import close_session
        close_session(getattr(gui.agent, 'session_id', None), result='ok')
    except Exception:
        pass


def _make_end_session_proc(gui, orig):
    def _proc(hwnd, msg, wparam, lparam):
        if msg == WM_QUERYENDSESSION:
            # Разрешаем завершение; закрывать рано — его можно отменить.
            return 1
        if msg == WM_ENDSESSION and wparam:
            # Сеанс завершается окончательно: фиксируем сессию.
            _write_shutdown_close(gui)
        return _user32.CallWindowProcW(orig, hwnd, msg, wparam, lparam)
    return _proc


def install_end_session_handler(gui):
    """Поймать завершение сеанса Windows (Завершение работы,
    выход из учётной записи).

    Tkinter не пробрасывает WM_QUERYENDSESSION/WM_ENDSESSION,
    поэтому оконная процедура рамки главного окна подменяется
    вручную через SetWindowLongPtrW.
    """
    global _prev_wndproc, _shutdown_hwnd
    if sys.platform != 'win32':
        return
    try:
        # winfo_id() в разных сборках Tk отдаёт то дочернее окно Tcl,
        # то само окно-рамку; GetAncestor(GA_ROOT) поднимает до
        # верхнего окна в обоих случаях.
        raw = gui.root.winfo_id()
        hwnd = _user32.GetAncestor(raw, GA_ROOT)
        if not hwnd:
            print(f'shutdown-hook: GetAncestor вернул 0 (raw={raw:#x})')
            return
        old = _user32.GetWindowLongPtrW(hwnd, GWLP_WNDPROC)
        print(f'shutdown-hook: hwnd={hwnd:#x}, old_wndproc={old:#x}')
        if not old:
            print('shutdown-hook: GetWindowLongPtrW вернул 0 — не установлено')
            return
        _prev_wndproc = WNDPROC(_make_end_session_proc(gui, old))
        _shutdown_hwnd = hwnd
        _user32.SetWindowLongPtrW(hwnd, GWLP_WNDPROC, _prev_wndproc)
    except Exception as e:
        print(f'shutdown-hook: установка не удалась: {e}')


def restore_wndproc():
    """Вернуть родную оконную процедуру перед destroy()."""
    global _prev_wndproc, _shutdown_hwnd
    if sys.platform != 'win32' or _prev_wndproc is None:
        return
    try:
        _user32.SetWindowLongPtrW(
            _shutdown_hwnd, GWLP_WNDPROC, _prev_wndproc)
    except Exception:
        pass
    _prev_wndproc = None
