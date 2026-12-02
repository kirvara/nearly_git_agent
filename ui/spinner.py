"""Анимированный индикатор «Выполняется...» для tk.Label.

Использование:

    from ui.spinner import start_spinner, stop_spinner
    start_spinner(label_widget, 'Выполняется', color='#f39c12')
    ...
    stop_spinner(label_widget, text='OK', color='#2ecc71')

Анимация — бегущие точки: «Выполняется», «Выполняется.»,
«Выполняется..», «Выполняется...».
Состояние хранится на самом виджете, повторный start_spinner
перезапускает анимацию.

Чтобы соседние элементы не дёргались от смены кадров, на время
анимации лейблу задаётся постоянная ширина. Она подбирается по
фактической пиксельной ширине самого длинного кадра: шрифт
пропорциональный, и простое число символов не гарантирует, что
кадр влезет целиком. При остановке ширина возвращается в
авторежим — финальный текст показывается полностью.
"""

import math
import tkinter as tk
import tkinter.font as tkfont

# Шаги анимации: 0, 1, 2, 3 точки
_DOTS = ('', '.', '..', '...')
_INTERVAL_MS = 400


def _freeze_width(label, base_text):
    """Зафиксировать ширину лейбла под самый длинный кадр анимации.

    Ширина tk.Label задаётся в символах и пересчитывается в пиксели
    по внутренним метрикам шрифта. Подбор идёт калибровкой: меряем
    запрошенную ширину виджета при автоширине и при пробной
    фиксации, откуда получаем пиксельный вес одного «символа».
    """
    longest = base_text + _DOTS[-1]
    try:
        fnt = tkfont.Font(font=label.cget('font'))
        text_px = fnt.measure(longest)
        saved_text = label.cget('text')

        label.config(text=longest, width=0)
        label.update_idletasks()
        auto_px = label.winfo_reqwidth()

        probe = len(longest) + 2
        label.config(width=probe)
        label.update_idletasks()
        probe_px = label.winfo_reqwidth()

        label.config(text=saved_text)
    except tk.TclError:
        return

    # reqwidth = отступы + text_px (при width=0) либо
    # reqwidth = отступы + probe * вес_символа (при width=probe)
    unit = (probe_px - auto_px + text_px) / probe
    if unit <= 0:
        # Калибровка не удалась — хотя бы постоянная ширина на глаз.
        try:
            label.config(width=len(longest) + 2, anchor='w')
        except tk.TclError:
            pass
        return

    # ceil(text_px / unit) плюс один символ запаса: последний кадр
    # не обрезается даже с округлением метрик.
    chars = math.ceil(text_px / unit) + 1
    try:
        label.config(width=chars, anchor='w')
    except tk.TclError:
        pass


def start_spinner(label, base_text='Выполняется', color=None):
    """Запустить анимацию точек на tk.Label.

    Параметры:
    - label: виджет tk.Label
    - base_text: базовый текст без точек
    - color: цвет текста (если None — не трогаем существующий)
    """
    # Остановить предыдущую анимацию, если была
    stop_spinner(label)

    # Сохраняем базовый текст и текущий индекс на виджете
    label._spinner_base = base_text
    label._spinner_idx = 0

    # Постоянная ширина: рамка лейбла не меняется от кадра к кадру,
    # соседние элементы (кнопки, поле ввода) не сдвигаются.
    _freeze_width(label, base_text)

    if color is not None:
        try:
            label.config(fg=color)
        except tk.TclError:
            pass

    def tick():
        try:
            idx = label._spinner_idx
            label.config(text=base_text + _DOTS[idx])
            label._spinner_idx = (idx + 1) % len(_DOTS)
            label._spinner_after_id = label.after(_INTERVAL_MS, tick)
        except tk.TclError:
            # виджет удалён — прекращаем анимацию
            label._spinner_after_id = None

    tick()


def stop_spinner(label, text=None, color=None):
    """Остановить анимацию и опционально установить финальный текст/цвет."""
    after_id = getattr(label, '_spinner_after_id', None)
    if after_id is not None:
        try:
            label.after_cancel(after_id)
        except tk.TclError:
            pass
        label._spinner_after_id = None

    try:
        if text is not None:
            label.config(text=text)
        # Возврат ширины в авторежим при любом останове: финальный
        # текст любой длины виден целиком, анимационная рамка снята.
        label.config(width=0)
    except tk.TclError:
        pass

    if color is not None:
        try:
            label.config(fg=color)
        except tk.TclError:
            pass
