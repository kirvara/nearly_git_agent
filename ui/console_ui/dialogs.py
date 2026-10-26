"""Диалоги подтверждения для изменяющих/опасных команд консоли.

Два своих окна (tk.Toplevel), без messagebox.askyesno:
- confirm_changing — для ⚠ (push/pull/checkout/stash): развёрнутый
  текст + кнопки «Выполнить» / «Отмена».
- confirm_dangerous — для ⛔ (push --force/restore/reset --hard):
  развёрнутый текст + красная кнопка-слово (FORCE/RESTORE/RESET) /
  «Отмена».

Обучающая сторона: в тексте — что именно произойдёт, чего ждать,
что откатить нельзя. Escape и закрытие крестиком = Отмена.

Модуль — чистый UI, без бизнес-логики и без вызова команд.
"""

import tkinter as tk


BG = '#ecf0f1'
FG = '#2c3e50'
BTN_OK = '#27ae60'
BTN_OK_ACTIVE = '#229954'
BTN_DANGER = '#e74c3c'
BTN_DANGER_ACTIVE = '#c0392b'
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
    if x < 0:
        x = 0
    if y < 0:
        y = 0

    # Явно задаём и размер, и позицию.
    dlg.geometry('{}x{}+{}+{}'.format(w, h, x, y))


def _build_dialog(parent, title, message, warning, ok_text,
                  ok_bg, ok_active):
    """Построить окно подтверждения и дождаться ответа.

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

    # pady в конструкторе Frame — только одно число; кортеж — в pack().
    buttons = tk.Frame(dlg, bg=BG, padx=18, pady=15)
    buttons.pack(fill=tk.X)

    def _on_ok():
        result['ok'] = True
        dlg.destroy()

    def _on_cancel():
        dlg.destroy()

    # Кнопка «Отмена» — слева, «Выполнить/word» — справа (как в Windows).
    tk.Button(
        buttons,
        text='Отмена',
        command=_on_cancel,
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

    tk.Button(
        buttons,
        text=ok_text,
        command=_on_ok,
        bg=ok_bg,
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        activebackground=ok_active,
        activeforeground='white',
        bd=0,
        padx=15,
        pady=5,
        cursor='hand2',
    ).pack(side=tk.RIGHT)

    dlg.bind('<Escape>', lambda e: _on_cancel())
    dlg.protocol('WM_DELETE_WINDOW', _on_cancel)

    # Даём Tk уложить виджеты, фиксируем минимальный размер и центрируем.
    dlg.update_idletasks()
    dlg.minsize(dlg.winfo_reqwidth(), dlg.winfo_reqheight())
    _center_on_parent(dlg, parent)

    dlg.wait_window()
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
    """Окно для ⛔-команд: красная кнопка-word (FORCE/RESTORE/RESET) / «Отмена».

    word — слово на кнопке (регистр сохраняется, например 'FORCE').
    Возвращает True при нажатии word-кнопки, иначе False.
    """
    return _build_dialog(
        parent=parent,
        title=title,
        message=message,
        warning=warning,
        ok_text=word,
        ok_bg=BTN_DANGER,
        ok_active=BTN_DANGER_ACTIVE,
    )