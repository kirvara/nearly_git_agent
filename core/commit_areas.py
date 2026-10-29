# -*- coding: utf-8 -*-
"""Список областей для коммита (CC-формат).

Используется вкладкой «Git» — выпадающий список для поля «Область».

Приоритет источников:
    1. settings['commit_areas'] — если ключ есть и это список строк.
    2. DEFAULT_AREAS — дефолтный набор.

Пустой список или не-список в настройках трактуется как «не задано»
и приводит к DEFAULT_AREAS. Не-строки в списке отфильтровываются.

Никакого git log / subprocess — только настройки. Если понадобится
автодополнение из истории коммитов, это отдельная задача.

Валидация scope: is_valid_scope — только [a-z0-9_-], пустая строка
тоже валидна (scope необязателен).
"""

import re


# ---------------------------------------------------------------------------
# Дефолтный список областей
# ---------------------------------------------------------------------------

DEFAULT_AREAS = (
    'ui', 'core', 'tests', 'test',
    'docs', 'editor', 'files', 'git',
    'gui', 'agent', 'ollama', 'ai',
    'settings', 'main', 'build', 'deps', 'bat',
)


# Разрешённые символы в scope: строчная латиница, цифры, подчёркивание, дефис.
# Пустая строка валидна (scope необязателен).
_SCOPE_RE = re.compile(r'^[a-z0-9_-]*$')


# ---------------------------------------------------------------------------
# Публичные функции
# ---------------------------------------------------------------------------

def get_areas(settings):
    """Вернуть список областей для коммита.

    Аргумент:
        settings — dict с настройками (обычно gui.settings_data).
                   Может быть None — тогда используется DEFAULT_AREAS.

    Возвращает:
        list[str] — список областей. Никогда не пустой.
    """
    if not isinstance(settings, dict):
        return list(DEFAULT_AREAS)

    raw = settings.get('commit_areas')

    if not isinstance(raw, list):
        return list(DEFAULT_AREAS)

    # Фильтруем не-строки и пустые строки.
    cleaned = [s for s in raw if isinstance(s, str) and s.strip()]
    cleaned = [s.strip() for s in cleaned]

    if not cleaned:
        return list(DEFAULT_AREAS)

    return cleaned


def is_valid_scope(value):
    """Проверить, допустимо ли значение scope.

    Разрешены только:
    - строчные английские буквы a-z,
    - цифры 0-9,
    - подчёркивание _,
    - дефис -.

    Пустая строка валидна — scope необязателен.

    Аргумент:
        value — строка (или None — трактуется как пустая).

    Возвращает:
        bool — True, если значение допустимо.
    """
    if value is None:
        return True
    if not isinstance(value, str):
        return False
    return bool(_SCOPE_RE.match(value))

def remember_scope(settings, scope):
    """Добавить scope в историю областей, если его там ещё нет.

    Условия добавления:
    - scope валиден (is_valid_scope),
    - scope не пустой,
    - scope ещё нет в get_areas(settings).

    Если settings — не dict, функция ничего не делает (возвращает False).

    Аргументы:
        settings — dict настроек (обычно gui.settings_data).
        scope    — строка с областью (может быть с пробелами по краям).

    Возвращает:
        True — scope был добавлен в settings['commit_areas'];
        False — не добавлен (невалиден, пуст, уже есть или settings не dict).

    НЕ сохраняет settings на диск — это забота вызывающей стороны (ui/).
    """
    if not isinstance(settings, dict):
        return False
    if not isinstance(scope, str):
        return False
    cleaned = scope.strip()
    if not cleaned:
        return False
    if not is_valid_scope(cleaned):
        return False

    current = get_areas(settings)
    if cleaned in current:
        return False

    new_list = list(current)
    new_list.append(cleaned)
    new_list.sort()
    settings['commit_areas'] = new_list
    return True