# -*- coding: utf-8 -*-
"""Анимированный индикатор «Выполняется...» для tk.Label.

Использование:

    from ui.spinner import start_spinner, stop_spinner
    start_spinner(label_widget, 'Выполняется', color='#f39c12')
    ...
    stop_spinner(label_widget, text='OK', color='#2ecc71')

Анимация — бегущие точки: «Выполняется», «Выполняется.», «Выполняется..», «Выполняется...».
Состояние хранится на самом виджете, повторный start_spinner перезапускает анимацию.
"""


# Шаги анимации: 0, 1, 2, 3 точки
_DOTS = ('', '.', '..', '...')
_INTERVAL_MS = 400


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

    if color is not None:
        try:
            label.config(fg=color)
        except Exception:
            pass

    def tick():
        try:
            idx = label._spinner_idx
            label.config(text=base_text + _DOTS[idx])
            label._spinner_idx = (idx + 1) % len(_DOTS)
            label._spinner_after_id = label.after(_INTERVAL_MS, tick)
        except Exception:
            # виджет удалён — прекращаем
            label._spinner_after_id = None

    tick()


def stop_spinner(label, text=None, color=None):
    """Остановить анимацию и опционально установить финальный текст/цвет."""
    after_id = getattr(label, '_spinner_after_id', None)
    if after_id is not None:
        try:
            label.after_cancel(after_id)
        except Exception:
            pass
        label._spinner_after_id = None

    if text is not None:
        try:
            label.config(text=text)
        except Exception:
            pass
    if color is not None:
        try:
            label.config(fg=color)
        except Exception:
            pass