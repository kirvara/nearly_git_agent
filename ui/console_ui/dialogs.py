# ui/console_ui/dialogs.py

"""Диалоги подтверждения для изменяющих/опасных команд консоли.

Два своих окна (tk.Toplevel), без messagebox.askyesno:
- confirm_changing — для ⚠ (push/pull/stash/switch/merge): развёрнутый
  текст + кнопки «Выполнить» / «Отмена».
- confirm_dangerous — для ⛔ (push --force/restore/reset --hard):
  развёрнутый текст + поле ввода со словом-подтверждением
  (FORCE/RESTORE/RESET/CLEAN) и красная кнопка-слово.

Слово-барьер: кнопка неактивна, пока в поле не набрано точное слово
(сверка строгая, с учётом регистра; пробелы по краям обрезаются).
Enter в поле подтверждает только при совпадении. Escape и закрытие
крестиком = Отмена.

Обучающая сторона: в тексте — что именно произойдёт, чего ждать,
что откатить нельзя.

Модуль — чистый UI, без бизнес-логики и без вызова команд.
"""

import tkinter as tk

BG = '#ecf0f1'
FG = '#2c3e50'
BTN_OK = '#27ae60'
BTN_OK_ACTIVE = '#229954'
BTN_DANGER = '#e74c3c'
BTN_DANGER_ACTIVE = '#c0392b'
BTN_DANGER_DISABLED = '#f5b7b1'
BTN_DANGER_DISABLED_FG = '#fdf0ee'
BTN_CANCEL = '#95a5a6'
BTN_CANCEL_ACTIVE = '#7f8c8d'


def _center_on_parent(dlg, parent):
    """Центрировать окно dlg относительно parent (с учётом размера)."""
    pw = parent.winfo_width()
    ph = parent.winfo_height()
    px = parent.winfo_rootx()
    py = parent.winfo_rooty()

    # Запрашиваем размер по содержимому, а не текущий (который может быть 1x1).
    w = dlg.winfo_reqwidth()
    h = dlg.winfo_reqheight()

    x = px + (pw - w) // 2
    y = py + (ph - h) // 2
    x = max(x, 0)
    y = max(y, 0)

    # Явно задаём и размер, и позицию.
    dlg.geometry(f'{w}x{h}+{x}+{y}')


def _make_buttons(dlg, ok_text, ok_bg, ok_active, on_ok, on_cancel,
                  ok_initial_state=tk.NORMAL, disabled_bg=None,
                  disabled_fg=None):
    """Построить строку кнопок: «Отмена» слева, ok-кнопка справа.

    disabled_bg/disabled_fg — цвета ok-кнопки в DISABLED-состоянии
    (tk сам перекрашивает только надпись, тело кнопки меняем вручную).
    Возвращает ok-кнопку (для confirm_dangerous нужен доступ к state).
    """
    buttons = tk.Frame(dlg, bg=BG, padx=18, pady=15)
    buttons.pack(fill=tk.X)

    tk.Button(
        buttons,
        text='Отмена',
        command=on_cancel,
        bg=BTN_CANCEL,
        fg='white',
        font=('Segoe UI', 10),
        activebackground=BTN_CANCEL_ACTIVE,
        activeforeground='white',
        bd=0,
        padx=15,
        pady=5,
        cursor='hand2',
    ).pack(side=tk.LEFT)

    is_disabled = ok_initial_state == tk.DISABLED
    ok_btn = tk.Button(
        buttons,
        text=ok_text,
        command=on_ok,
        bg=(disabled_bg if is_disabled and disabled_bg else ok_bg),
        fg='white',
        disabledforeground=(disabled_fg if disabled_fg else '#f5b7b1'),
        font=('Segoe UI', 10, 'bold'),
        activebackground=ok_active,
        activeforeground='white',
        bd=0,
        padx=15,
        pady=5,
        cursor='hand2',
        state=ok_initial_state,
    )
    ok_btn.pack(side=tk.RIGHT)
    return ok_btn


def _finish_setup(dlg, parent):
    """Общий финал сборки: Escape/крестик уже привязаны снаружи,
    уложить виджеты, минимальный размер, центр, ждать ответа."""
    dlg.update_idletasks()
    dlg.minsize(dlg.winfo_reqwidth(), dlg.winfo_reqheight())
    _center_on_parent(dlg, parent)
    dlg.wait_window()


def _build_dialog(parent, title, message, warning, ok_text,
                  ok_bg, ok_active):
    """Построить окно подтверждения ⚠ и дождаться ответа.

    warning — красная строка-предупреждение (str) или None.
    Возвращает True, если нажата ok-кнопка.
    """
    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.transient(parent)
    dlg.grab_set()
    dlg.resizable(False, False)
    dlg.configure(bg=BG)

    result = {'ok': False}

    body = tk.Frame(dlg, bg=BG, padx=18, pady=15)
    body.pack(fill=tk.BOTH, expand=True)

    tk.Label(
        body,
        text=message,
        justify=tk.LEFT,
        anchor=tk.W,
        wraplength=460,
        bg=BG,
        fg=FG,
        font=('Segoe UI', 10),
    ).pack(fill=tk.X)

    if warning:
        tk.Label(
            body,
            text=warning,
            justify=tk.LEFT,
            anchor=tk.W,
            wraplength=460,
            bg=BG,
            fg=BTN_DANGER,
            font=('Segoe UI', 10, 'bold'),
        ).pack(fill=tk.X, pady=(10, 0))

    def _on_ok():
        result['ok'] = True
        dlg.destroy()

    def _on_cancel():
        dlg.destroy()

    _make_buttons(dlg, ok_text, ok_bg, ok_active, _on_ok, _on_cancel)

    dlg.bind('<Escape>', lambda e: _on_cancel())
    dlg.protocol('WM_DELETE_WINDOW', _on_cancel)

    _finish_setup(dlg, parent)
    return result['ok']


def _build_dangerous_dialog(parent, title, message, word, warning):
    """Построить окно ⛔ с полем ввода слова и дождаться ответа.

    Кнопка-слово неактивна, пока в поле не набрано точное слово
    (строго, с учётом регистра). Enter в поле работает только при
    совпадении. Возвращает True, если слово подтверждено.
    """
    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.transient(parent)
    dlg.grab_set()
    dlg.resizable(False, False)
    dlg.configure(bg=BG)

    result = {'ok': False}

    body = tk.Frame(dlg, bg=BG, padx=18, pady=15)
    body.pack(fill=tk.BOTH, expand=True)

    tk.Label(
        body,
        text=message,
        justify=tk.LEFT,
        anchor=tk.W,
        wraplength=460,
        bg=BG,
        fg=FG,
        font=('Segoe UI', 10),
    ).pack(fill=tk.X)

    if warning:
        tk.Label(
            body,
            text=warning,
            justify=tk.LEFT,
            anchor=tk.W,
            wraplength=460,
            bg=BG,
            fg=BTN_DANGER,
            font=('Segoe UI', 10, 'bold'),
        ).pack(fill=tk.X, pady=(10, 0))

    tk.Label(
        body,
        text=f'Для подтверждения введите слово: {word}',
        justify=tk.LEFT,
        anchor=tk.W,
        wraplength=460,
        bg=BG,
        fg=FG,
        font=('Segoe UI', 10, 'bold'),
    ).pack(fill=tk.X, pady=(12, 4))

    entry_var = tk.StringVar()

    def _matched():
        # Строгая сверка: регистр важен, пробелы по краям игнорируем —
        # случайный ENTER с хвостом-пробелом не должен ломать UX,
        # но 'force' вместо 'FORCE' не пройдёт.
        return entry_var.get().strip() == word

    def _on_ok():
        if not _matched():
            return
        result['ok'] = True
        dlg.destroy()

    def _on_cancel():
        dlg.destroy()

    entry = tk.Entry(
        body,
        textvariable=entry_var,
        width=24,
        font=('Consolas', 11),
        bg='white',
        fg=FG,
        relief=tk.SOLID,
        bd=1,
    )
    entry.pack(fill=tk.X, ipady=4)

    ok_btn = _make_buttons(
        dlg, word, BTN_DANGER, BTN_DANGER_ACTIVE,
        _on_ok, _on_cancel,
        ok_initial_state=tk.DISABLED,
        disabled_bg=BTN_DANGER_DISABLED,
        disabled_fg=BTN_DANGER_DISABLED_FG,
    )

    def _on_var_change(*_args):
        if _matched():
            ok_btn.config(state=tk.NORMAL, bg=BTN_DANGER)
        else:
            ok_btn.config(state=tk.DISABLED, bg=BTN_DANGER_DISABLED)

    entry_var.trace_add('write', _on_var_change)

    # Enter в поле = подтверждение, но только при совпадении слова.
    entry.bind('<Return>', lambda e: _on_ok())

    dlg.bind('<Escape>', lambda e: _on_cancel())
    dlg.protocol('WM_DELETE_WINDOW', _on_cancel)

    # Фокус сразу в поле: набирать можно без клика мышью.
    dlg.after(50, entry.focus_set)

    _finish_setup(dlg, parent)
    return result['ok']


def confirm_changing(parent, title, message, warning=None):
    """Окно для ⚠-команд: «Выполнить» / «Отмена».

    Возвращает True при «Выполнить», иначе False.
    """
    return _build_dialog(
        parent=parent,
        title=title,
        message=message,
        warning=warning,
        ok_text='Выполнить',
        ok_bg=BTN_OK,
        ok_active=BTN_OK_ACTIVE,
    )


def confirm_dangerous(parent, title, message, word, warning=None):
    """Окно для ⛔-команд: поле ввода со словом + красная кнопка-word.

    word — слово-подтверждение (регистр сохраняется, например 'FORCE').
    Оно показывается в подсказке (можно скопировать) и сравнивается
    с содержимым поля строго. Возвращает True при подтверждении словом,
    иначе False.
    """
    return _build_dangerous_dialog(
        parent=parent,
        title=title,
        message=message,
        word=word,
        warning=warning,
    )
