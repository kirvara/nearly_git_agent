#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cleanup_vault_frontmatter.py — чистка дублей front-matter в vault/.

14 ноября в каждый .md Хранилища была вставлена новая шапка (front-matter),
а старая осталась в теле файла вторым блоком. Скрипт находит такие
дублирующие блоки и удаляет их.

Блок считается дублирующей шапкой, если:
- он ограничен строками '---' (первые 3+ символа дефисов);
- ВСЕ его непустые строки — поля шапки: id/title/category/source/status/type
  (допустимы кавычки и пробелы вокруг);
- он стоит ПОСЛЕ первой (настоящей) шапки файла;
- он НЕ находится внутри ограждения кода ``` / ~~~ — примеры YAML
  в документации (обёрнутые в ```yaml) не трогаются никогда.

Первый front-matter файла не трогается никогда. Всё остальное содержимое
(текст, таблицы, '---' как разделители) не изменяется.

Использование:
    python cleanup_vault_frontmatter.py --vault <путь к папке vault>          # репетиция
    python cleanup_vault_frontmatter.py --vault <путь к папке vault> --apply  # применить
"""

import argparse
import os
import re
import sys

_KNOWN_KEYS = {'id', 'title', 'category', 'source', 'status', 'type'}
_KEY_RE = re.compile(r'^\s*(\w+)\s*:\s*(.*?)\s*$')
_HR_RE = re.compile(r'^-{3,}\s*$')
_FENCE_RE = re.compile(r'^(```|~~~)')


def _is_known_key(line):
    m = _KEY_RE.match(line)
    return bool(m and m.group(1).lower() in _KNOWN_KEYS)


def _is_hr(line):
    return bool(_HR_RE.match(line))


def _fence_mask(lines):
    """True для строк внутри ``` / ~~~ ограждений (включая сами ограждения)."""
    mask = []
    inside = False
    opener = None
    for ln in lines:
        s = ln.strip()
        if inside:
            mask.append(True)
            if s.startswith(opener):
                inside = False
        else:
            m = _FENCE_RE.match(s)
            if m:
                inside = True
                opener = m.group(1)[:3]
                mask.append(True)
            else:
                mask.append(False)
    return mask


def find_duplicate_fm(text):
    """Вернуть (новый_текст, [удалённые блоки]) или (text, []) если чистить нечего."""
    lines = text.splitlines(keepends=True)
    n = len(lines)
    if n == 0 or not _is_hr(lines[0].strip()):
        return text, []          # нет шапки — нечего чистить
    mask = _fence_mask(lines)
    i = 1
    while i < n and not _is_hr(lines[i].strip()) and not mask[i]:
        i += 1
    if i >= n:
        return text, []          # незакрытая шапка — не рискуем
    body_start = i + 1           # всё после первой шапки

    removed = []
    j = body_start
    while j < n:
        if _is_hr(lines[j].strip()) and not mask[j]:
            k = j + 1
            while k < n and not _is_hr(lines[k].strip()) and not mask[k]:
                k += 1
            if k < n and not mask[k]:  # блок закрыт вне ограждения
                inner = [lines[m].strip() for m in range(j + 1, k)]
                inner = [s for s in inner if s]
                if inner and all(_is_known_key(s) for s in inner):
                    removed.append(''.join(lines[j:k + 1]))
                    del_start = j
                    if del_start > body_start and lines[del_start - 1].strip() == '':
                        del_start -= 1
                    del lines[del_start:k + 1]
                    n = len(lines)
                    mask = _fence_mask(lines)
                    j = del_start
                    continue
            j = k
        else:
            j += 1

    return ''.join(lines), removed


def process_file(path, apply):
    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()
    new_text, removed = find_duplicate_fm(text)
    if not removed:
        return 0
    if apply:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(new_text)
    rel = os.path.basename(path)
    for block in removed:
        first_id = ''
        for ln in block.splitlines():
            m = _KEY_RE.match(ln)
            if m and m.group(1).lower() == 'id':
                first_id = m.group(2).strip()
                break
        mode = 'УДАЛЁН' if apply else 'будет удалён'
        print('  %s: блок с id=%r — %s' % (rel, first_id, mode))
    return len(removed)


def main():
    ap = argparse.ArgumentParser(description='Чистка дублей front-matter в vault/.')
    ap.add_argument('--vault', required=True, help='путь к папке vault')
    ap.add_argument('--apply', action='store_true',
                    help='реально записать изменения (по умолчанию — репетиция)')
    args = ap.parse_args()

    if not os.path.isdir(args.vault):
        print('Папка не найдена: %s' % args.vault)
        sys.exit(1)

    if not args.apply:
        print('=== РЕПЕТИЦИЯ (файлы не изменяются) ===')
    else:
        print('=== ПРИМЕНЕНИЕ ===')

    total = 0
    files = 0
    for root, _dirs, names in os.walk(args.vault):
        for name in sorted(names):
            if not name.lower().endswith('.md'):
                continue
            path = os.path.join(root, name)
            cnt = process_file(path, args.apply)
            if cnt:
                files += 1
                total += cnt

    print('')
    print('Итог: файлов затронуто %d, блоков удалено/найдено %d.' % (files, total))
    if not args.apply and total:
        print('Для применения запусти снова с --apply.')


if __name__ == '__main__':
    main()
