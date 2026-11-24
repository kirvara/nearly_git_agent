"""Каскадный поиск: уровень 1 — поиск по проекту, если в файле нет."""

import os

# Файлы-гиганты и служебные каталоги в поиск не попадают.
SKIP_DIRS = {'__pycache__', 'data', '.git', 'venv', '.venv', 'build'}
SKIP_FILES = {'trainer.db'}
MAX_FILE_SIZE = 1_000_000  # байт


def search_project(query, root, skip_path=None):
    """Найти вхождения query по файлам проекта (без учёта регистра).

    Возвращает список словарей: {path, line, text}.
    Текущий файл пропускается — он уже был проверен в редакторе.
    """
    matches = []
    query_lower = query.lower()

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name in SKIP_FILES:
                continue
            if not _is_text_file(name):
                continue
            full = os.path.join(dirpath, name)
            if skip_path and os.path.abspath(full) == os.path.abspath(
                    skip_path):
                continue
            try:
                if os.path.getsize(full) > MAX_FILE_SIZE:
                    continue
                with open(full, encoding='utf-8',
                          errors='ignore') as f:
                    text = f.read()
            except OSError:
                continue
            for line_no, line in enumerate(
                    text.splitlines(), start=1):
                if query_lower in line.lower():
                    matches.append({
                        'path': full,
                        'line': line_no,
                        'text': line.strip(),
                    })
    return matches


def _is_text_file(name):
    """Отбросить бинарные расширения."""
    text_exts = ('.py', '.md', '.txt', '.im', '.json', '.yaml',
                 '.yml', '.toml', '.bat', '.cfg')
    return name.lower().endswith(text_exts)
