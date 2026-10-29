# -*- coding: utf-8 -*-
"""Умное версионирование файлов и программы (NGA v2).

Формат версии файла: X.Y.Z (три разряда).
Разряд зависит от объёма изменений файла:
  - 0%                 -> версия не меняется;
  - 0% < change < 25%  -> Z + 1;
  - 25% .. 74%         -> Y + 1, Z = 0;
  - >= 75%             -> X + 1, Y = 0, Z = 0.

Старший разряд не уменьшается; при инкременте старшего младшие
сбрасываются. Версия монотонно растёт по значимости изменений.

Процент изменений — доля изменённых строк (difflib.SequenceMatcher),
как в прежней NearlyGit.

Модуль не зависит от tkinter, git и БД. «Предыдущее содержимое»
передаётся снаружи (в NGA — из git, в тестах — строкой).
"""

from difflib import SequenceMatcher


# Пороги объёма изменений (доля 0.0 .. 1.0).
THRESHOLD_Y = 0.25   # 25% — повышает Y (и сбрасывает Z)
THRESHOLD_X = 0.75   # 75% — повышает X (и сбрасывает Y, Z)


def calculate_change_percent(old_content, new_content):
    """Доля изменений между двумя текстами (0.0 .. 1.0) по строкам.

    Использует difflib.SequenceMatcher (1 - similarity).
    Пустые/отсутствующие тексты: оба пусты -> 0.0; один пуст -> 1.0.
    """
    if not old_content and not new_content:
        return 0.0
    if not old_content or not new_content:
        return 1.0

    old_lines = old_content.splitlines()
    new_lines = new_content.splitlines()

    if not old_lines and not new_lines:
        return 0.0
    if not old_lines or not new_lines:
        return 1.0

    matcher = SequenceMatcher(None, old_lines, new_lines)
    return 1.0 - matcher.ratio()


def parse_version(version):
    """'X.Y.Z' -> (X, Y, Z). Битое/пустое -> (0, 0, 0)."""
    if not version:
        return 0, 0, 0
    parts = version.split('.')
    if len(parts) != 3:
        return 0, 0, 0
    try:
        return int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError:
        return 0, 0, 0


def format_version(x, y, z):
    """(X, Y, Z) -> 'X.Y.Z'."""
    return f'{x}.{y}.{z}'


def compute_new_version(current_version, change_percent):
    """Новая версия файла по проценту изменений.

    current_version — 'X.Y.Z' (или '' / None -> 0.0.0).
    change_percent  — доля 0.0 .. 1.0.

    Правила:
      0%                 -> версия не меняется;
      0% < change < 25%  -> Z + 1;
      25% .. 74%         -> Y + 1, Z = 0;
      >= 75%             -> X + 1, Y = 0, Z = 0.
    """
    x, y, z = parse_version(current_version)

    if change_percent <= 0.0:
        return format_version(x, y, z)

    if change_percent >= THRESHOLD_X:
        x += 1
        y = 0
        z = 0
    elif change_percent >= THRESHOLD_Y:
        y += 1
        z = 0
    else:
        z += 1

    return format_version(x, y, z)