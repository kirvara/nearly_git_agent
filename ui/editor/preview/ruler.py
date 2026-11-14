# -*- coding: utf-8 -*-
"""Тонкая вертикальная линия на 80-м символе: Canvas-оверлей поверх Text."""

import tkinter as tk
from tkinter import font as tkfont

RULER_COLUMN = 80      # вернуть 80 после проверки (сейчас было 40)
RULER_COLOR = '#5a3f33'
RULER_WIDTH_PX = 1     # толщина линии в пикселях, можно 2

_MOUSE_SEQS = (
    '<Button-1>', '<ButtonRelease-1>', '<B1-Motion>',
    '<Double-Button-1>', '<Triple-Button-1>',
    '<Button-2>', '<ButtonRelease-2>', '<B2-Motion>',
    '<Button-3>', '<ButtonRelease-3>', '<B3-Motion>',
    '<Motion>', '<MouseWheel>',
)


class RulerMixin:
    """Рисует вертикальную линию на колонке RULER_COLUMN."""

    def _init_ruler(self):
        # Старый канвас линейки больше не нужен — линия теперь оверлей над Text
        if getattr(self, 'ruler_canvas', None) is not None:
            try:
                self.ruler_canvas.place_forget()
                self.ruler_canvas.pack_forget()
            except tk.TclError:
                pass

        self._ruler_overlay = tk.Canvas(
            self.text, width=RULER_WIDTH_PX, height=1,
            highlightthickness=0, bd=0, bg=RULER_COLOR)
        self._ruler_x = 0

        self.text.bind('<Configure>', self._update_ruler, add='+')
        for seq in _MOUSE_SEQS:
            self._ruler_overlay.bind(
                seq, lambda e, s=seq: self._forward_event(e, s))

        self._update_ruler()

    def _ruler_char_x(self):
        """X-координата колонки RULER_COLUMN внутри текстового виджета."""
        try:
            f = tkfont.Font(font=self.text.cget('font'))
            char_w = f.measure('0')          # моноширинный шрифт: ширина цифры
        except tk.TclError:
            char_w = 8
        try:
            first = int(self.text.index('@0,0').split('.')[0])
            info = self.text.dlineinfo(f'{first}.0')
        except tk.TclError:
            info = None
        if info:                             # x0 учитывает рамку и паддинг Text
            x0 = info[0]
        else:                                # виджет ещё не отрисован — грубая оценка
            try:
                x0 = int(float(self.text.cget('padx') or 0))
            except (TypeError, ValueError):
                x0 = 0
        return x0 + RULER_COLUMN * char_w

    def _update_ruler(self, event=None):
        overlay = getattr(self, '_ruler_overlay', None)
        if overlay is None:
            return
        x = self._ruler_char_x()
        self._ruler_x = x
        if x >= self.text.winfo_width():
            overlay.place_forget()
        else:
            overlay.place(in_=self.text, x=x, y=0, relheight=1,
                          anchor='nw', bordermode='ignore')

    def _forward_event(self, event, seq):
        """Клики по линии передаём тексту со сдвигом координат."""
        try:
            self.text.event_generate(seq, x=event.x + self._ruler_x, y=event.y)
        except tk.TclError:
            pass
