"""Мост фоновых заданий ядра в Tk: очередь, after-поллинг, спиннер.

Единственное место, где соединяются:
- core.console.jobs.run_process (ядро, поток-читатель);
- Tk (queue.Queue + root.after-поллинг);
- ui.spinner (start_spinner / stop_spinner);
- tkinter.messagebox (подтверждения для изменяющих команд).

Контракт:
    run_job(gui, argv, cwd=..., title=..., on_done=None,
            confirm=None, confirm_text=None) -> JobHandle | None

- argv       — список аргументов процесса.
- cwd        — рабочая директория (по умолчанию gui.project_root).
- title      — метка для спиннера и статус-бара.
- on_done    — callable(rc), вызывается из UI-потока по завершении.
- confirm    — str: если задан, сначала messagebox.askyesno с этим текстом.
- confirm_text — необязательный заголовок messagebox.

Возвращает JobHandle (или None, если confirm отклонён).

Вывод процесса идёт построчно в gui.console_output. UI не блокируется.
"""

import queue
import tkinter as tk
from tkinter import messagebox

from core.console import jobs
from ui.spinner import start_spinner, stop_spinner


POLL_MS = 50


def _append(gui, text):
    """Дописать текст в console_output (без перевода состояния)."""
    gui.console_output.config(state=tk.NORMAL)
    gui.console_output.insert(tk.END, text)
    gui.console_output.see(tk.END)
    gui.console_output.config(state=tk.DISABLED)


def run_job(gui, argv, cwd=None, title='Задание', on_done=None,
            confirm=None, confirm_text=None):
    """Запустить argv в фоне, строчки — в консоль, спиннер в статус-бар.

    Возвращает JobHandle или None (если confirm отклонён).
    """
    if confirm is not None:
        ok = messagebox.askyesno(
            title or 'Подтверждение',
            confirm_text or confirm,
            parent=gui.root,
        )
        if not ok:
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