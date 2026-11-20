# -*- coding: utf-8 -*-
"""Горизонтальный скроллинг для поля редактирования NGA.

Компонент без изменения логики ядра: подключается к готовому tk.Text
одним вызовом attach_horizontal_scroll().

Возможности:
- горизонтальная полоса прокрутки (ЛКМ + протаскивание работает штатно);
- кнопки БыстроНалево / БыстроНаправо:
    БыстроНалево  — показывает первый столбец текущей строки (cursor line);
    БыстроНаправо — показывает последний символ строки + 2 символа запаса;
- колесо мыши над полосой прокрутки двигает по горизонтали;
- Shift + колесо мыши над текстом — тоже горизонтальный скролл.

ВАЖНО: поле Text должно быть создано с wrap="none" (или wrap="char"),
иначе виджет сам переносит строки и полоса останется неактивной.
"""

import tkinter as tk

# Запас справа за последний символ строки (читаемость при редактировании)
EXTRA_CHARS = 2

# Шаг прокрутки за один щелчок колеса (в "units" ширины символа)
WHEEL_STEP = 3


def _line_of(text: tk.Text) -> str:
    """Номер строки, в которой стоит курсор."""
    return text.index("insert").split(".")[0]


def jump_left(text: tk.Text):
    """БыстроНалево: показать первый столбец текущей строки.

    see() прокручивает минимально — вид garantiroванно сдвигается
    влево ровно настолько, чтобы столбец 0 стал виден.
    """
    row = _line_of(text)
    text.see(f"{row}.0")


def jump_right(text: tk.Text):
    """БыстроНаправо: показать последний символ строки + EXTRA_CHARS запаса."""
    row = _line_of(text)
    end_col = int(text.index(f"{row}.end").split(".")[1])
    text.see(f"{row}.{end_col + EXTRA_CHARS}")


def _make_wheel_handler(text: tk.Text):
    """Обработчик колеса мыши: горизонтальный скролл.

    Windows/macOS дают event.delta (кратно 120), Linux X11 — Button-4/5.
    """
    def handler(event):
        delta = getattr(event, "delta", 0)
        if delta:
            step = -1 if delta > 0 else 1
        elif getattr(event, "num", None) == 4:
            step = -1
        elif getattr(event, "num", None) == 5:
            step = 1
        else:
            return
        text.xview_scroll(step * WHEEL_STEP, "units")
    return handler


def attach_horizontal_scroll(text: tk.Text, parent: tk.Widget) -> tk.Frame:
    """Создать полосу прокрутки с кнопками и привязать к полю text.

    parent — контейнер, в котором лежит text (тот же, где pack/grid text).
    Возвращает контейнер с полосой (на случай, если его надо стилизовать).
    """
    bar = tk.Frame(parent)

    btn_left = tk.Button(
        bar, text="◀◀", width=3, takefocus=0,
        command=lambda: jump_left(text),
    )
    scrollbar = tk.Scrollbar(bar, orient="horizontal", command=text.xview)
    btn_right = tk.Button(
        bar, text="▶▶", width=3, takefocus=0,
        command=lambda: jump_right(text),
    )

    # Полоса сообщает полю своё положение
    text.config(xscrollcommand=scrollbar.set)

    btn_left.pack(side="left", fill="y")
    scrollbar.pack(side="left", fill="x", expand=True)
    btn_right.pack(side="left", fill="y")

    # Полоса снизу, прямо под полем редактирования
    bar.pack(side="bottom", fill="x", before=text)

    # Колесо мыши: над полосой и кнопками — горизонтальный скролл
    wheel = _make_wheel_handler(text)
    for widget in (bar, scrollbar, btn_left, btn_right):
        widget.bind("<MouseWheel>", wheel)
        widget.bind("<Button-4>", wheel)
        widget.bind("<Button-5>", wheel)

    # Shift + колесо над самим текстом — тоже горизонтальный скролл
    text.bind("<Shift-MouseWheel>", wheel)
    text.bind("<Shift-Button-4>", wheel)
    text.bind("<Shift-Button-5>", wheel)

    return bar


# Демо-режим: модуль можно запустить отдельно и проверить компонент,
# не трогая Редактор NGA: python ui/h_scroll.py
if __name__ == "__main__":
    root = tk.Tk()
    root.title("Демо: горизонтальный скролл NGA")
    demo = tk.Text(root, wrap="none", width=90, height=12)
    demo.pack(fill="both", expand=True)
    attach_horizontal_scroll(demo, root)
    demo.insert("1.0", "x" * 300 + "\nВторая строка " + "y" * 200)
    root.mainloop()
