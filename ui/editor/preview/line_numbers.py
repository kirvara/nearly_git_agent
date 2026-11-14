# -*- coding: utf-8 -*-
"""Логика синхронизации и обновления номеров строк."""

import tkinter as tk


class LineNumberMixin:
    """Примесь для добавления функционала номеров строк в текстовый виджет."""

    def _on_scroll(self, *args):
        """Синхронизирует прокрутку текста и номеров строк."""
        self.scroll_y.set(*args)
        if hasattr(self, 'line_numbers'):
            self.line_numbers.yview_moveto(args[0])

    def _update_line_numbers(self, event=None):
        """Обновляет номера строк в зависимости от количества строк в тексте."""
        if not hasattr(self, 'line_numbers'):
            return
        
        self.line_numbers.config(state=tk.NORMAL)
        self.line_numbers.delete('1.0', tk.END)
        
        # Получаем количество строк в основном тексте
        lines = int(self.text.index('end-1c').split('.')[0])
        line_numbers_str = '\n'.join(str(i) for i in range(1, lines + 1))
        
        self.line_numbers.insert('1.0', line_numbers_str)
        self.line_numbers.config(state=tk.DISABLED)
        
        # Синхронизируем прокрутку
        self.line_numbers.yview_moveto(self.text.yview()[0])