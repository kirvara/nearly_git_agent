"""Одноразовая чистка BOM по проекту (BUG-003, шаг 7).

Режимы:
    python tools/strip_bom.py          — показать, что будет изменено (сухой прогон);
    python tools/strip_bom.py --apply  — переписать файлы.

Переписывает только файлы, где реально есть BOM-байты EF BB BF.
Чистит .py, .json, .yaml, .yml, .md, .txt — всё, кроме служебного.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXCLUDE_DIRS = {'.git', '__pycache__', '.venv', 'venv', '.idea', '.vscode'}
EXCLUDE_FILES = {'nga.lock', 'settings.json', '.nga_versions.json'}
TARGET_EXT = {'.py', '.json', '.yaml', '.yml', '.md', '.txt'}

BOM = b'\xef\xbb\xbf'


def iter_targets():
    for path in ROOT.rglob('*'):
        if not path.is_file():
            continue
        if any(part in EXCLUDE_DIRS for part in path.parts):
            continue
        if path.name in EXCLUDE_FILES:
            continue
        if path.suffix.lower() not in TARGET_EXT:
            continue
        yield path


def main():
    apply = '--apply' in sys.argv
    fixed, clean, unreadable = [], [], []

    for path in iter_targets():
        try:
            raw = path.read_bytes()
        except OSError as e:
            unreadable.append((path, e))
            continue
        if not raw.startswith(BOM):
            clean.append(path)
            continue
        fixed.append(path)
        if apply:
            path.write_bytes(raw[len(BOM):])

    mode = 'ПЕРЕПИСАНО' if apply else 'СУХОЙ ПРОГОН (файлы не изменялись)'
    print(f'Режим: {mode}')
    print(f'С BOM (под чистку): {len(fixed)}')
    for p in fixed:
        print(f'  {p.relative_to(ROOT)}')
    if unreadable:
        print(f'Не прочитано: {len(unreadable)}')
        for p, e in unreadable:
            print(f'  {p}: {e}')
    if not apply:
        print('\nЗапусти с --apply, чтобы переписать.')


if __name__ == '__main__':
    main()