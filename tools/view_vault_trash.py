#!/usr/bin/env python3
"""view_vault_trash.py — просмотр корзины Хранилища (только чтение).

Показывает содержимое .nga/vault_trash.json: какие файлы помечены
на удаление. Ничего не записывает и не изменяет — безопасен.

Временный «вход в Корзину» до появления диалога в NGA.

Использование:
    python tools/view_vault_trash.py            # поиск от текущей папки
    python tools/view_vault_trash.py <путь>     # поиск от указанной папки
"""

import json
import os
import sys

CANDIDATES = (
    '.nga/vault_trash.json',
    '.nga\\vault_trash.json',
)


def find_trash_file(start):
    """Искать .nga/vault_trash.json вверх по дереву от start."""
    cur = os.path.abspath(start)
    while True:
        for cand in CANDIDATES:
            path = os.path.join(cur, cand)
            if os.path.isfile(path):
                return path
        parent = os.path.dirname(cur)
        if parent == cur:
            return None
        cur = parent


def print_records(data):
    if isinstance(data, dict) and isinstance(data.get('items'), list):
        records = data['items']
    elif isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        records = [dict(v, name=v.get('name', k)) if isinstance(v, dict)
                   else {'name': k} for k, v in data.items()]
    else:
        print('Неожиданный формат: %s' % type(data).__name__)
        return
    if not records:
        print('Корзина пуста.')
        return
    print('Записей: %d' % len(records))
    print('')
    for i, rec in enumerate(records, 1):
        if isinstance(rec, dict):
            name = rec.get('name') or rec.get('title') or rec.get('id') or '?'
            path = rec.get('path') or rec.get('original_path') or ''
            rid = rec.get('id') or ''
            date = rec.get('trashed_at') or rec.get('deleted_at') or \
                rec.get('date') or rec.get('timestamp') or ''
            parts = ['%2d. %s' % (i, name)]
            if path:
                parts.append('    путь: %s' % path)
            if rid:
                parts.append('    id:   %s' % rid)
            if date:
                parts.append('    дата: %s' % date)
            print('\n'.join(parts))
            print('')
        else:
            print('%2d. %r' % (i, rec))
            print('')


def main():
    start = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    path = find_trash_file(start)
    if path is None:
        print('Не нашёл .nga/vault_trash.json от %s' % os.path.abspath(start))
        print('Проверь, что запускаешь из корня проекта (или рядом с .nga).')
        sys.exit(1)
    print('Файл корзины: %s\n' % path)
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print('Файл есть, но JSON повреждён: %s' % e)
        sys.exit(1)
    print_records(data)


if __name__ == '__main__':
    main()
