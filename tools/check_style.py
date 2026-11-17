# -*- coding: utf-8 -*-
"""Проверка проекта на стилистические ошибки и предупреждения.

Обходит все .py файлы (кроме исключений), запускает core.linter.run_linter
для каждого, собирает отчёт и сохраняет в style_report.md и style_report.json.

Запуск:
    python tools/check_style.py
    python tools/check_style.py --out-dir tools/reports
"""

import argparse
import json
import os
import sys
from datetime import datetime

# Корень проекта в sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.linter import get_summary, run_linter

# Папки, которые не проверяем
EXCLUDE_DIRS = {
    '.git',
    '.venv',
    'venv',
    '__pycache__',
    'archives',
    'vault',
    'tools',  # сами утилиты не проверяем (или можно убрать, если хочешь)
    'tests/fixtures',
}


def should_skip_dir(dirpath: str) -> bool:
    """Проверить, нужно ли пропустить папку."""
    rel = os.path.relpath(dirpath, PROJECT_ROOT).replace('\\', '/')
    for skip in EXCLUDE_DIRS:
        if rel == skip or rel.startswith(skip + '/'):
            return True
    return False


def collect_py_files() -> list[str]:
    """Собрать все .py файлы проекта (кроме исключений)."""
    result = []
    for dirpath, dirnames, filenames in os.walk(PROJECT_ROOT):
        # Пропускаем исключённые папки (и не спускаемся в них)
        dirnames[:] = [d for d in dirnames if not should_skip_dir(os.path.join(dirpath, d))]
        for fn in filenames:
            if fn.endswith('.py'):
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, PROJECT_ROOT).replace('\\', '/')
                result.append(rel)
    return sorted(result)


def build_report(files: list[str]) -> dict:
    """Пройти по файлам, собрать отчёт."""
    report = {
        'project': os.path.basename(PROJECT_ROOT),
        'root': PROJECT_ROOT,
        'date': datetime.now().strftime('%Y-%m-%dT%H:%M:%S'),
        'total_files': 0,
        'style_count': 0,
        'warning_count': 0,
        'error_count': 0,
        'files': [],
    }

    for rel in files:
        full = os.path.join(PROJECT_ROOT, rel)
        errors = run_linter(full)
        if not errors:
            continue

        summary = get_summary(errors)
        report['total_files'] += 1
        report['style_count'] += summary['style']
        report['warning_count'] += summary['warning']
        report['error_count'] += summary['error']
        report['files'].append({
            'path': rel,
            'issues': errors,
        })

    return report


def write_markdown(report: dict, path: str):
    """Записать отчёт в Markdown."""
    lines = []
    lines.append(f"# Отчёт по стилю ({report['date']})")
    lines.append("")
    lines.append(f"**Проект:** `{report['project']}`")
    lines.append(f"**Файлов с замечаниями:** {report['total_files']}")
    lines.append("")
    lines.append("| Категория | Количество |")
    lines.append("|-----------|------------|")
    lines.append(f"| Style     | {report['style_count']} |")
    lines.append(f"| Warning   | {report['warning_count']} |")
    lines.append(f"| Error     | {report['error_count']} |")
    lines.append("")
    lines.append("---")
    lines.append("")

    for file_info in report['files']:
        lines.append(f"## `{file_info['path']}`")
        lines.append("")
        for issue in file_info['issues']:
            line = issue.get('line', 0)
            code = issue.get('code', '')
            msg = issue.get('message', '')
            sev = issue.get('severity', 'style')
            lines.append(f"- [{sev}] Строка {line}: `{code}` — {msg}")
        lines.append("")

    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))


def write_json(report: dict, path: str):
    """Записать отчёт в JSON."""
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description='Проверка стиля кода (ruff).')
    parser.add_argument(
        '--out-dir', default=PROJECT_ROOT,
        help='Папка для отчётов (по умолчанию — корень проекта).',
    )
    args = parser.parse_args()

    if not os.path.isdir(args.out_dir):
        os.makedirs(args.out_dir, exist_ok=True)

    print('Сбор .py файлов...')
    files = collect_py_files()
    print(f'Найдено файлов: {len(files)}')

    print('Запуск линтера...')
    report = build_report(files)

    md_path = os.path.join(args.out_dir, 'style_report.md')
    json_path = os.path.join(args.out_dir, 'style_report.json')
    write_markdown(report, md_path)
    write_json(report, json_path)

    print()
    print('=== Итоги ===')
    print(f"  Файлов с замечаниями: {report['total_files']}")
    print(f"  Style:   {report['style_count']}")
    print(f"  Warning: {report['warning_count']}")
    print(f"  Error:   {report['error_count']}")
    print()
    print(f'Markdown: {md_path}')
    print(f'JSON:     {json_path}')


if __name__ == '__main__':
    main()