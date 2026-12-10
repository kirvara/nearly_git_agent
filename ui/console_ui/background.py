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

Спиннер запускается на всех целевых лейблах сразу:
- gui.console_status — лейбл в тулбаре вкладки Консоль (правее поля
  ввода, левее кнопки «Выполнить»; создаётся в ui/console_ui/tab.py,
  его же использует ui/git/test_barrier.py);
- gui.status_bar     — статус-бар главного окна.
Лейбл, которого нет, просто пропускается.

Кнопка «Выполнить» (gui.execute_button, создаётся в
ui/console_ui/tab.py) на время фонового задания дезейблится и
перекрашивается (_set_execute_button); счётчик gui._active_jobs
учитывает одновременные задания — кнопка оживает, когда все
завершились. Гвард в начале run_job ловит повторный запуск
(Enter в поле ввода) до любых подтверждений.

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
from ui.console_ui import dialogs
from ui.spinner import start_spinner, stop_spinner

POLL_MS = 50

# Цвета кнопки «Выполнить»: обычное состояние (как в tab.py) и
# дезейбл-состояние (бледно-зелёное тело, светло-коричневая надпись —
# инверсия активной пары «тёмное поле / белый текст», различимо
# с первого взгляда).
BTN_NORMAL_BG = '#27ae60'
BTN_NORMAL_FG = 'white'
BTN_DISABLED_BG = '#c8e6c9'
BTN_DISABLED_FG = '#8b5e34'


def _append(gui, text):
    """Дописать текст в console_output (без перевода состояния)."""
    gui.console_output.config(state=tk.NORMAL)
    gui.console_output.insert(tk.END, text)
    gui.console_output.see(tk.END)
    gui.console_output.config(state=tk.DISABLED)


def _set_execute_button(gui, enabled):
    """Кнопка «Выполнить»: вкл/выкл с ручной перекраской тела.

    В Tk дезейбл не приглушает цвет тела автоматически, поэтому
    цвета задаём явно: enabled=False — бледно-зелёное тело со
    светло-коричневой надписью, True — обычные (тёмно-зелёное тело,
    белая надпись). Виджет может не существовать (tab.py не собран
    или старая версия) — тогда тихо выходим.
    """
    button = getattr(gui, 'execute_button', None)
    if button is None:
        return
    try:
        if enabled:
            button.config(
                state=tk.NORMAL,
                bg=BTN_NORMAL_BG,
                fg=BTN_NORMAL_FG,
                disabledforeground=BTN_NORMAL_FG,
            )
        else:
            button.config(
                state=tk.DISABLED,
                bg=BTN_DISABLED_BG,
                fg=BTN_DISABLED_FG,
                disabledforeground=BTN_DISABLED_FG,
            )
    except tk.TclError:
        pass


def _spinner_targets(gui):
    """Лейблы, на которых показывается спиннер выполнения задания.
    Состояние спиннера хранится на самом виджете (ui/spinner.py),
    поэтому несколько одновременных анимаций не мешают друг другу.
    """
    targets = []
    for attr in ('console_status', 'status_bar'):
        label = getattr(gui, attr, None)
        if label is not None:
            targets.append(label)
    return targets

def _start_all(gui, title):
    """Запустить спиннер на всех целевых лейблах."""
    for label in _spinner_targets(gui):
        try:
            start_spinner(label, title, color='#f39c12')
        except tk.TclError:
            pass


def _stop_all(gui, title, rc):
    """Остановить спиннер на всех целевых лейблах с итоговым текстом."""
    if rc == 0:
        text, color = f'{title}: OK', '#2ecc71'
    else:
        text, color = f'{title}: код {rc}', '#e74c3c'
    for label in _spinner_targets(gui):
        try:
            stop_spinner(label, text=text, color=color)
        except tk.TclError:
            pass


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
            f'Выполнить «{title}»?\n\nДействие необратимо.'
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
            f'Выполнить «{title}»?'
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
    """Запустить argv в фоне, строчки — в консоль, спиннер — на всех
    целевых лейблах (тулбар Консоли, если создан, и статус-бар).

    Пока выполняется хоть одно задание (gui._active_jobs > 0), новые
    запуски отклоняются гвардом до любых подтверждений.

    Возвращает JobHandle или None (если подтверждение отклонено или
    сработал гвард).
    """
    # Гвард повторного запуска — до подтверждений: окно ⚠/⛔ поверх
    # выполняющегося задания запутывает, а не защищает.
    if getattr(gui, '_active_jobs', 0) > 0:
        _append(gui, 'Задание уже выполняется, ожидайте завершения.\n\n')
        return None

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

    # Задание реально стартует: счётчик вверх, кнопка в дезейбл.
    gui._active_jobs = getattr(gui, '_active_jobs', 0) + 1
    _set_execute_button(gui, enabled=False)

    line_queue = queue.Queue()

    def on_line(text):
        line_queue.put(('line', text))

    def on_job_done(rc):
        line_queue.put(('done', rc))

    _start_all(gui, title)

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
        # Задание завершено: счётчик вниз, кнопка оживает только когда
        # завершились все одновременные задания.
        gui._active_jobs = max(getattr(gui, '_active_jobs', 1) - 1, 0)
        if gui._active_jobs == 0:
            _set_execute_button(gui, enabled=True)
        _stop_all(gui, title, rc)
        _append(gui, '\n')
        if on_done is not None:
            try:
                on_done(rc)
            except Exception as e:
                _append(gui, f'ОШИБКА on_done: {e}\n')

    gui.root.after(POLL_MS, poll)
    return handle
