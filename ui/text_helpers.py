# -*- coding: utf-8 -*-
"""Утилиты для tk.Text — контекстное меню, копирование, вставка, выделение.

Общие для всех вкладок GUI. Используется так:

    from ui.text_helpers import attach_context_menu, attach_copy_select_bindings
    attach_context_menu(output_widget, root,
                        clear_callback=lambda: my_clear_fn(),
                        readonly_check=lambda: not widget_is_editable)
    attach_copy_select_bindings(output_widget, root)
"""

import tkinter as tk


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
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    text_widget.bind('<Button-3>', show)
    # Заметное выделение в тёмной теме
    text_widget.configure(
        selectbackground='#3498db',
        selectforeground='#ffffff'
    )
    # Возвращаем menu, чтобы tkinter не удалил его сборщиком мусора
    text_widget._context_menu = menu


def attach_copy_select_bindings(text_widget, root):
    """Повесить Ctrl+C, Ctrl+V и Ctrl+A на tk.Text."""
    text_widget.bind('<Control-c>', lambda e: _copy_selection(text_widget, root))
    text_widget.bind('<Control-v>', lambda e: _paste(text_widget, root))
    text_widget.bind('<Control-a>', lambda e: _select_all(text_widget))