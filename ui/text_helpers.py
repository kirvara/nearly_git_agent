"""Утилиты для tk.Text и tk.Entry — контекстное меню, копирование, вставка, выделение.

Общие для всех вкладок GUI. Используется так:

    from ui.text_helpers import (
        attach_context_menu, attach_copy_select_bindings,
        attach_entry_context_menu, attach_entry_copy_bindings,
        attach_combobox_context_menu,
    )

    # Для tk.Text:
    attach_context_menu(output_widget, root,
                        clear_callback=lambda: my_clear_fn(),
                        readonly_check=lambda: not widget_is_editable)
    attach_copy_select_bindings(output_widget, root)

    # Для tk.Entry:
    attach_entry_context_menu(entry_widget, root)
    attach_entry_copy_bindings(entry_widget, root)

    # Для ttk.Combobox:
    attach_combobox_context_menu(combo_widget, root)

Функции для tk.Text используют tag_ranges/mark_set (Text API).
Функции для tk.Entry используют selection/icursor (Entry API).
Функции для ttk.Combobox — аналогичный Entry API, но без «Вырезать».
Это разные виджеты, дублировать реализацию нельзя.

Внимание: порядок аргументов всех attach_* — (виджет, корень).
Перепутанный вызов не падает сразу: привязки тихо уходят не на тот
виджет и стреляют позже (случай help_window, исправлен 2026-11-27).
"""

import tkinter as tk


def _popup_menu(menu, event):
    """Показать контекстное меню с защитой от уничтоженного.

    Если меню уже уничтожено (окно-владелец закрыто), правый клик
    молча ничего не покажет — вместо TclError «invalid command name».
    """
    try:
        if not menu.winfo_exists():
            return
        menu.tk_popup(event.x_root, event.y_root)
    except tk.TclError:
        pass
    finally:
        try:
            menu.grab_release()
        except tk.TclError:
            pass


# ---------------------------------------------------------------------------
# tk.Text
# ---------------------------------------------------------------------------

def _copy_selection(text_widget, root):
    """Копировать выделенное из tk.Text в буфер обмена."""
    try:
        if text_widget.tag_ranges(tk.SEL):
            text = text_widget.get(tk.SEL_FIRST, tk.SEL_LAST)
            root.clipboard_clear()
            root.clipboard_append(text)
    except tk.TclError:
        pass
    return 'break'


def _paste(text_widget, root):
    """Вставить из буфера обмена в tk.Text."""
    try:
        text = root.clipboard_get()
    except tk.TclError:
        return 'break'
    try:
        text_widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
    except tk.TclError:
        pass
    text_widget.insert(tk.INSERT, text)
    return 'break'


def _select_all(text_widget):
    """Выделить весь текст в tk.Text."""
    text_widget.focus_set()
    text_widget.tag_add(tk.SEL, '1.0', tk.END)
    text_widget.mark_set(tk.INSERT, '1.0')
    text_widget.see(tk.INSERT)
    return 'break'


def attach_context_menu(text_widget, root, clear_callback=None,
                        readonly_check=None):
    """Повесить правое контекстное меню на tk.Text.

    Пункты: Копировать, Вставить, Выделить всё,
    [Очистить вывод — если передан clear_callback].

    readonly_check — callable, возвращающий True, если виджет в режиме
    только чтения. Если задан и вернул True — пункт «Вставить» не
    показывается.
    """
    menu = tk.Menu(root, tearoff=0)
    menu.add_command(
        label='Копировать',
        command=lambda: _copy_selection(text_widget, root)
    )
    menu.add_command(
        label='Вставить',
        command=lambda: _paste(text_widget, root)
    )
    menu.add_command(
        label='Выделить всё',
        command=lambda: _select_all(text_widget)
    )
    if clear_callback is not None:
        menu.add_separator()
        menu.add_command(label='Очистить вывод', command=clear_callback)

    def show(event):
        try:
            if readonly_check is not None:
                # Переключаем доступность «Вставить» под текущий режим
                state = tk.DISABLED if readonly_check() else tk.NORMAL
                menu.entryconfigure('Вставить', state=state)
        except tk.TclError:
            return
        _popup_menu(menu, event)

    text_widget.bind('<Button-3>', show)
    # Заметное выделение в тёмной теме
    text_widget.configure(
        selectbackground='#3498db',
        selectforeground='#ffffff'
    )
    # Возвращаем menu, чтобы tkinter не удалил его сборщиком мусора
    text_widget._context_menu = menu


# Коды физических клавиш (Windows), не зависят от раскладки.
_KEYCODE_C = 67
_KEYCODE_V = 86
_KEYCODE_X = 88
_KEYCODE_A = 65


def attach_copy_select_bindings(text_widget, root):
    """Повесить Ctrl+C, Ctrl+V и Ctrl+A на tk.Text.

    Привязка к <Control-KeyPress> с проверкой keycode — работает
    на любой раскладке (русской и английской).
    """
    def on_key(event):
        if not (event.state & 0x4):  # Ctrl не нажат
            return None
        if event.keycode == _KEYCODE_C:
            return _copy_selection(text_widget, root)
        if event.keycode == _KEYCODE_V:
            return _paste(text_widget, root)
        if event.keycode == _KEYCODE_A:
            return _select_all(text_widget)
        return None

    text_widget.bind('<Control-KeyPress>', on_key)


# ---------------------------------------------------------------------------
# tk.Entry
# ---------------------------------------------------------------------------

def _entry_copy(entry_widget, root):
    """Копировать выделенное из tk.Entry в буфер обмена."""
    try:
        if entry_widget.selection_present():
            text = entry_widget.selection_get()
            root.clipboard_clear()
            root.clipboard_append(text)
    except tk.TclError:
        pass
    return 'break'


def _entry_cut(entry_widget, root):
    """Вырезать выделенное из tk.Entry в буфер обмена."""
    try:
        if entry_widget.selection_present():
            text = entry_widget.selection_get()
            root.clipboard_clear()
            root.clipboard_append(text)
            entry_widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
    except tk.TclError:
        pass
    return 'break'


def _entry_paste(entry_widget, root):
    """Вставить из буфера обмена в tk.Entry."""
    try:
        text = root.clipboard_get()
    except tk.TclError:
        return 'break'
    try:
        entry_widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
    except tk.TclError:
        pass
    entry_widget.insert(tk.INSERT, text)
    return 'break'


def _entry_select_all(entry_widget):
    """Выделить весь текст в tk.Entry."""
    entry_widget.focus_set()
    entry_widget.select_range(0, tk.END)
    entry_widget.icursor(tk.END)
    return 'break'


def attach_entry_context_menu(entry_widget, root):
    """Повесить правое контекстное меню на tk.Entry.

    Пункты: Вырезать, Копировать, Вставить, Выделить всё.
    """
    menu = tk.Menu(root, tearoff=0)
    menu.add_command(
        label='Вырезать',
        command=lambda: _entry_cut(entry_widget, root)
    )
    menu.add_command(
        label='Копировать',
        command=lambda: _entry_copy(entry_widget, root)
    )
    menu.add_command(
        label='Вставить',
        command=lambda: _entry_paste(entry_widget, root)
    )
    menu.add_separator()
    menu.add_command(
        label='Выделить всё',
        command=lambda: _entry_select_all(entry_widget)
    )

    def show(event):
        _popup_menu(menu, event)

    entry_widget.bind('<Button-3>', show)
    # Возвращаем menu, чтобы tkinter не удалил его сборщиком мусора
    entry_widget._context_menu = menu


def attach_entry_copy_bindings(entry_widget, root):
    """Повесить Ctrl+C, Ctrl+V, Ctrl+X, Ctrl+A на tk.Entry.

    Привязка к <Control-KeyPress> с проверкой keycode — работает
    на любой раскладке (русской и английской).
    """
    def on_key(event):
        if not (event.state & 0x4):  # Ctrl не нажат
            return None
        if event.keycode == _KEYCODE_C:
            return _entry_copy(entry_widget, root)
        if event.keycode == _KEYCODE_V:
            return _entry_paste(entry_widget, root)
        if event.keycode == _KEYCODE_X:
            return _entry_cut(entry_widget, root)
        if event.keycode == _KEYCODE_A:
            return _entry_select_all(entry_widget)
        return None

    entry_widget.bind('<Control-KeyPress>', on_key)


# ---------------------------------------------------------------------------
# ttk.Combobox
# ---------------------------------------------------------------------------

def _combo_copy(combo, root):
    """Копировать выделенное из ttk.Combobox."""
    try:
        if combo.selection_present():
            text = combo.selection_get()
            root.clipboard_clear()
            root.clipboard_append(text)
    except tk.TclError:
        pass
    return 'break'


def _combo_paste(combo, root):
    """Вставить из буфера обмена в ttk.Combobox."""
    try:
        text = root.clipboard_get()
    except tk.TclError:
        return 'break'
    try:
        combo.delete(tk.SEL_FIRST, tk.SEL_LAST)
    except tk.TclError:
        pass
    combo.insert(tk.INSERT, text)
    return 'break'


def _combo_select_all(combo):
    """Выделить всё в ttk.Combobox."""
    combo.focus_set()
    combo.selection_range(0, tk.END)
    combo.icursor(tk.END)
    return 'break'


def attach_combobox_context_menu(combo, root):
    """Повесить правое контекстное меню на ttk.Combobox.

    Пункты: Копировать, Вставить, Выделить всё.
    """
    menu = tk.Menu(root, tearoff=0)
    menu.add_command(label='Копировать',
                     command=lambda: _combo_copy(combo, root))
    menu.add_command(label='Вставить',
                     command=lambda: _combo_paste(combo, root))
    menu.add_separator()
    menu.add_command(label='Выделить всё',
                     command=lambda: _combo_select_all(combo))

    def show(event):
        _popup_menu(menu, event)

    combo.bind('<Button-3>', show)
    combo._context_menu = menu
