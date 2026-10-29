 # -*- coding: utf-8 -*-
"""Поиск по тексту и вычисление координат для редактора.

Модуль не зависит от tkinter. Чистая логика.
"""


def find_all(text: str, query: str, nocase: bool = False) -> list[tuple[int, int]]:
    """Найти все вхождения query в text.

    Возвращает список кортежей (start_index, end_index) в символах.
    """
    if not query:
        return []

    if nocase:
        text_search = text.lower()
        query_search = query.lower()
    else:
        text_search = text
        query_search = query

    results = []
    start = 0
    while True:
        idx = text_search.find(query_search, start)
        if idx == -1:
            break
        results.append((idx, idx + len(query)))
        start = idx + 1  # Ищем пересекающиеся вхождения (например, 'аа' в 'ааа')

    return results


def get_line_col(text: str, char_index: int) -> tuple[int, int]:
    """Вычислить номер строки и колонки (с 1) для индекса символа.

    Возвращает (line, col).
    """
    # Отрезаем текст до индекса
    prefix = text[:char_index]
    line = prefix.count('\n') + 1
    # Находим позицию последнего перевода строки
    last_nl = prefix.rfind('\n')
    if last_nl == -1:
        col = char_index + 1
    else:
        col = char_index - last_nl

    return line, col