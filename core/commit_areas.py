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
"""


# ---------------------------------------------------------------------------
# Дефолтный список областей
# ---------------------------------------------------------------------------

DEFAULT_AREAS = (
    'ui', 'core', 'tests', 'test',
    'docs', 'editor', 'files', 'git',
    'gui', 'agent', 'ollama', 'ai',
    'settings', 'main', 'build', 'deps', 'bat',
)


# ---------------------------------------------------------------------------
# Публичная функция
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