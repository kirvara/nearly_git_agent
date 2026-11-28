"""Прокрутка вывода консоли.

Перенос из ui/console_tab.py (1:1). Работает с gui.console_output.
"""

import tkinter as tk


def scroll_to_top(gui):
    """Прокрутить вывод в начало."""
    gui.console_output.see('1.0')
    gui.console_output.yview_moveto(0)


def scroll_to_bottom(gui):
    """Прокрутить вывод в конец."""
    gui.console_output.see(tk.END)
    gui.console_output.yview_moveto(1.0)