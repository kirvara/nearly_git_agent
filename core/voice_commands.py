# -*- coding: utf-8 -*-
"""Словарь и матчер голосовых команд NGA.

Чистая логика, без tkinter: текст от распознавателя речи ->
(cmd_id, needs_confirm) или None, если фраза не распознана.
Распознанное не совпавшее — уходит диктовкой в чат.

Пороги подобраны на симуляции: «сто» (0.857) отсекается,
«стопе» (0.889) и «готов» (0.909) — ловятся.
"""

import re
from difflib import SequenceMatcher

CUTOFF = 0.75        # общий порог схожести
CUTOFF_SHORT = 0.88  # для коротких фраз (<= 4 символов)

# (cmd_id, needs_confirm, варианты фраз)
COMMANDS = [
    ("cmd_tests_verbose", False, ["тесты с ошибками", "лови трейсбек"]),
    ("cmd_tests",         False, ["тесты"]),
    ("cmd_commit",        True,  ["делаем коммит"]),
    ("cmd_continue",      False, ["продолжаем", "дальше", "готово",
                                   "вперед", "go", "next",
                                   "тесты ок", "правка ок"]),
    ("cmd_stop",          True,  ["стоп", "пауза", "жди", "остановись", "прервать"]),
    ("cmd_repeat",        False, ["повтори", "еще раз", "не понял", "уточни",
                                   "объясни подробнее"]),
    ("cmd_nav_back",      False, ["вернись назад"]),
    ("cmd_nav_next",      False, ["следующий этап"]),
    ("cmd_nav_plan",      False, ["покажи план"]),
    ("cmd_nav_status",    False, ["статус"]),
]


def _normalize(text):
    """Нижний регистр, ё->е (Vosk пишет «е»), чистка пунктуации, сжатие пробелов."""
    t = (text or "").lower().replace("ё", "е")
    t = re.sub(r"[^\w\s]", " ", t, flags=re.UNICODE)
    return " ".join(t.split())


def match_command(text):
    """Возвращает (cmd_id, needs_confirm) или None.

    При нескольких совпадениях выше порога выбирается лучшее по ratio,
    при равенстве — более длинная фраза (чтобы «тесты ок» не схлопывался
    в «тесты»). Короткие фразы требуют повышенной схожести: защита от
    случайных «сто», «да», «пока».
    """
    t = _normalize(text)
    if not t:
        return None
    best = None  # ((ratio, длина фразы), cmd_id, needs_confirm)
    for cmd_id, needs_confirm, phrases in COMMANDS:
        for phrase in phrases:
            p = _normalize(phrase)
            cut = CUTOFF_SHORT if len(p) <= 4 else CUTOFF
            r = SequenceMatcher(None, t, p).ratio()
            if r < cut:
                continue
            key = (r, len(p))
            if best is None or key > best[0]:
                best = (key, cmd_id, needs_confirm)
    return None if best is None else (best[1], best[2])