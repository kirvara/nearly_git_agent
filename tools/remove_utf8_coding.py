"""Удалить лишние комментарии кодировки (# -*- coding: utf-8 -*-) из .py.

Python 3 по умолчанию использует UTF-8, поэтому такие комментарии
не нужны (ruff: UP009).
"""

import os
import re

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EXCLUDE_DIRS = {'.git', '.venv', 'venv', '__pycache__', 'archives', 'vault'}

# Паттерны для первой строки (регистр не важен).
CODING_PATTERNS = [
    re.compile(r'^#\s*-\*-\s*coding:\s*utf-?8\s*-\*-\s*$', re.IGNORECASE),
    re.compile(r'^#\s*coding:\s*utf-?8\s*$', re.IGNORECASE),
]


def should_skip_dir(dirpath: str) -> bool:
    rel = os.path.relpath(dirpath, PROJECT_ROOT).replace('\\', '/')
    for skip in EXCLUDE_DIRS:
        if rel == skip or rel.startswith(skip + '/'):
            return True
    return False


def strip_coding_comment(path: str) -> bool:
    """Удалить первую строку, если это комментарий кодировки.

    Возвращает True, если файл изменён.
    """
    try:
        with open(path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except (OSError, UnicodeDecodeError):
        return False

    if not lines:
        return False

    first = lines[0]
    is_coding = any(p.match(first.rstrip('\r\n')) for p in CODING_PATTERNS)
    if not is_coding:
        return False

    # Удаляем первую строку. Если после неё пустая — тоже убираем (необязательно).
    new_lines = lines[1:]
    if new_lines and new_lines[0].strip() == '':
        # Оставляем пустую строку (для читаемости), но можно убрать.
        pass

    try:
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.writelines(new_lines)
    except OSError:
        return False

    return True


def main():
    changed = 0
    total = 0
    for dirpath, dirnames, filenames in os.walk(PROJECT_ROOT):
        dirnames[:] = [d for d in dirnames if not should_skip_dir(os.path.join(dirpath, d))]
        for fn in filenames:
            if not fn.endswith('.py'):
                continue
            total += 1
            full = os.path.join(dirpath, fn)
            if strip_coding_comment(full):
                changed += 1
                rel = os.path.relpath(full, PROJECT_ROOT).replace('\\', '/')
                print(f'  очищен: {rel}')

    print()
    print(f'Всего .py файлов: {total}')
    print(f'Очищено (удалён coding-комментарий): {changed}')


if __name__ == '__main__':
    main()
