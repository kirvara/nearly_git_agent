# ui/console_ui/background.py

"""Мост фоновых заданий ядра в Tk: очередь, after-поллинг, спиннер.

Единственное место, где соединяются:
- core.console.jobs.run_process (ядро, поток-читатель);
- Tk (queue.Queue + root.after-поллинг);
- ui.spinner (start_spinner / stop_spinner);
- ui.console_ui.dialogs (окна подтверждения для изменяющих/опасных
  команд — свои Tk.Toplevel, без messagebox.askyesno).

Контракт:
    run_job(gui, argv, cwd=..., title=..., on_done=None,
            confirm=None, confirm_word=None,
            confirm_title=None, confirm_message=None,
            confirm_warning=None) -> JobHandle | None

- argv           — список аргументов процесса.
- cwd            — рабочая директория (по умолчанию gui.project_root).
- title          — метка для спиннера и статус-бара.
- on_done        — callable(rc), вызывается из UI-потока по завершении.
- confirm        — str: если задан, окно ⚠ (confirm_changing) с
                   кнопками «Выполнить»/«Отмена». Строка используется
                   как заголовок, если не задан confirm_title.
- confirm_word   — str: если задан, окно ⛔ (confirm_dangerous) с
                   красной кнопкой-словом (FORCE/RESTORE/RESET) /
                   «Отмена». Приоритетнее confirm, если заданы оба.
- confirm_title  — заголовок окна подтверждения.
- confirm_message — развёрнутый текст окна (обучающая сторона).
- confirm_warning — красная строка-предупреждение (str или None).

Возвращает JobHandle (или None, если подтверждение отклонено).

Вывод процесса идёт построчно в gui.console_output. UI не блокируется.

Настройки подтверждений (читаются из gui.settings_data, дефолты —
безопасные, ключей может не быть):
- confirm_changing (bool, дефолт True): показывать ли окно ⚠.
  False — опытный режим, ⚠-команды выполняются без диалога.
- confirm_dangerous — читается, но на ⛔ НЕ влияет: слово-барьер
  (FORCE/RESTORE/RESET) не отключается настройками никогда.
  Опытный разработчик тоже ошибается, устаёт, отвлекается —
  последний барьер для необратимого не снимаем.
"""

import queue
import tkinter as tk

from core.console import jobs
from ui.spinner import start_spinner, stop_spinner
from ui.console_ui import dialogs


POLL_MS = 50


def _append(gui, text):
    """Дописать текст в console_output (без перевода состояния)."""
    gui.console_output.config(state=tk.NORMAL)
    gui.console_output.insert(tk.END, text)
    gui.console_output.see(tk.END)
    gui.console_output.config(state=tk.DISABLED)


def _ask_confirm(gui, title, confirm, confirm_word,
                 confirm_title, confirm_message, confirm_warning):
    """Показать нужное окно подтверждения. True — выполнять.

    ⚠ (confirm_changing) отключается настройкой confirm_changing=False.
    ⛔ (confirm_dangerous, слово) — всегда окно, настройкой не снимается.
    """
    settings = getattr(gui, 'settings_data', None) or {}

    if confirm_word is not None:
        # ⛔: слово-барьер не отключается настройками никогда.
        dlg_title = confirm_title or confirm or title
        dlg_message = confirm_message or (
            'Выполнить «{}»?\n\nДействие необратимо.'.format(title)
        )
        return dialogs.confirm_dangerous(
            parent=gui.root,
            title=dlg_title,
            message=dlg_message,
            word=confirm_word,
            warning=confirm_warning,
        )

    if confirm is not None:
        # ⚠: опытный режим может отключить диалог.
        if not settings.get('confirm_changing', True):
            return True
        dlg_title = confirm_title or title
        dlg_message = confirm_message or (
            'Выполнить «{}»?'.format(title)
        )
        return dialogs.confirm_changing(
            parent=gui.root,
            title=dlg_title,
            message=dlg_message,
            warning=confirm_warning,
        )

    return True


def run_job(gui, argv, cwd=None, title='Задание', on_done=None,
            confirm=None, confirm_word=None,
            confirm_title=None, confirm_message=None,
            confirm_warning=None):
    """Запустить argv в фоне, строчки — в консоль, спиннер в статус-бар.

    Возвращает JobHandle или None (если подтверждение отклонено).
    """
    if not _ask_confirm(
        gui,
        title=title,
        confirm=confirm,
        confirm_word=confirm_word,
        confirm_title=confirm_title,
        confirm_message=confirm_message,
        confirm_warning=confirm_warning,
    ):
        _append(gui, 'Отменено пользователем.\n\n')
        return None

    if cwd is None:
        cwd = getattr(gui, 'project_root', None)

    line_queue = queue.Queue()

    def on_line(text):
        line_queue.put(('line', text))

    def on_job_done(rc):
        line_queue.put(('done', rc))

    start_spinner(gui.status_bar, title, color='#f39c12')

    handle = jobs.run_process(
        root=cwd,
        argv=argv,
        on_line=on_line,
        on_done=on_job_done,
    )

    def poll():
        drained_done = None
        try:
            while True:
                kind, payload = line_queue.get_nowait()
                if kind == 'line':
                    _append(gui, payload + '\n')
                elif kind == 'done':
                    drained_done = payload
                    break
        except queue.Empty:
            pass

        if drained_done is None:
            gui.root.after(POLL_MS, poll)
            return

        rc = drained_done
        if rc == 0:
            stop_spinner(gui.status_bar, text=f'{title}: OK', color='#2ecc71')
        else:
            stop_spinner(
                gui.status_bar,
                text=f'{title}: код {rc}',
                color='#e74c3c',
            )
        _append(gui, '\n')
        if on_done is not None:
            try:
                on_done(rc)
            except Exception as e:
                _append(gui, 'ОШИБКА on_done: {}\n'.format(e))

    gui.root.after(POLL_MS, poll)
    return handle