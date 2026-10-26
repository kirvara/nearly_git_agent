"""Контекстные меню и буфер обмена консоли.

Перенос из ui/console_tab.py (1:1):
- show_input_menu / show_output_menu;
- paste_to_input / copy_from_input / cut_from_input / select_all_input;
- copy_from_output / select_all_output;
- clear_output.

Обращение к буферу — через gui.root (Tk).
"""

import tkinter as tk


def show_input_menu(gui, event):
    """Контекстное меню поля ввода."""
    menu = tk.Menu(gui.root, tearoff=0)
    menu.add_command(label='Вырезать', command=lambda: cut_from_input(gui))
    menu.add_command(label='Копировать', command=lambda: copy_from_input(gui))
    menu.add_command(label='Вставить', command=lambda: paste_to_input(gui))
    menu.add_separator()
    menu.add_command(label='Выделить всё', command=lambda: select_all_input(gui))
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()


def show_output_menu(gui, event):
    """Контекстное меню вывода."""
    menu = tk.Menu(gui.root, tearoff=0)
    menu.add_command(label='Копировать', command=lambda: copy_from_output(gui))
    menu.add_command(label='Выделить всё', command=lambda: select_all_output(gui))
    menu.add_separator()
    menu.add_command(
        label='Найти в выводе',
        command=lambda: _show_find(gui),
    )
    menu.add_separator()
    menu.add_command(label='В начало', command=lambda: _scroll_top(gui))
    menu.add_command(label='В конец', command=lambda: _scroll_bottom(gui))
    menu.add_separator()
    menu.add_command(label='Очистить вывод', command=lambda: clear_output(gui))
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()


def _show_find(gui):
    """Отложенный вызов find.show_find_panel (избегаем циклического импорта)."""
    from ui.console_ui import find
    return find.show_find_panel(gui)


def _scroll_top(gui):
    """Отложенный вызов scroll.scroll_to_top."""
    from ui.console_ui import scroll
    return scroll.scroll_to_top(gui)


def _scroll_bottom(gui):
    """Отложенный вызов scroll.scroll_to_bottom."""
    from ui.console_ui import scroll
    return scroll.scroll_to_bottom(gui)


def paste_to_input(gui):
    """Вставить текст из буфера в поле ввода."""
    try:
        text = gui.root.clipboard_get()
        gui.console_input.insert(tk.INSERT, text)
    except tk.TclError:
        pass
    return 'break'


def copy_from_input(gui):
    """Скопировать выделение из поля ввода в буфер."""
    try:
        if gui.console_input.selection_present():
            text = gui.console_input.selection_get()
            gui.root.clipboard_clear()
            gui.root.clipboard_append(text)
    except tk.TclError:
        pass
    return 'break'


def cut_from_input(gui):
    """Вырезать выделение из поля ввода в буфер."""
    try:
        if gui.console_input.selection_present():
            text = gui.console_input.selection_get()
            gui.root.clipboard_clear()
            gui.root.clipboard_append(text)
            gui.console_input.delete(tk.SEL_FIRST, tk.SEL_LAST)
    except tk.TclError:
        pass
    return 'break'


def select_all_input(gui):
    """Выделить всё в поле ввода."""
    gui.console_input.select_range(0, tk.END)
    gui.console_input.icursor(tk.END)
    return 'break'


def copy_from_output(gui):
    """Скопировать выделение из вывода в буфер."""
    try:
        if gui.console_output.tag_ranges(tk.SEL):
            text = gui.console_output.get(tk.SEL_FIRST, tk.SEL_LAST)
            gui.root.clipboard_clear()
            gui.root.clipboard_append(text)
    except tk.TclError:
        pass
    return 'break'


def select_all_output(gui):
    """Выделить весь вывод."""
    gui.console_output.tag_add(tk.SEL, '1.0', tk.END)
    gui.console_output.mark_set(tk.INSERT, '1.0')
    gui.console_output.see(tk.INSERT)
    return 'break'


def clear_output(gui):
    """Очистить вывод (с временным раздизейбливанием Text)."""
    gui.console_output.config(state=tk.NORMAL)
    gui.console_output.delete('1.0', tk.END)
    gui.console_output.config(state=tk.DISABLED)