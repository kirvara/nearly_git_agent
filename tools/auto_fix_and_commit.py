# -*- coding: utf-8 -*-
"""Автофикс ruff + коммиты по областям.

Запускает ruff --fix с заданными правилами, прогоняет тесты,
затем делает коммиты по областям (core/, ui/, tests/, main.py).
Если тесты падают — откатывает изменения.
"""

import os
import subprocess
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Правила для автофикса
RULES = ",".join([
    "UP035", "UP006", "UP045",   # typing.List -> list
    "SIM102", "SIM103", "SIM117",  # упрощение if/with
    "UP032",                     # f-string вместо format
    "RUF100",                    # неиспользуемые noqa
    "PIE810",                    # endswith с tuple
    "ISC004",                    # implicit string concat
    "PLR1730",                   # if -> max/min
    "UP012",                     # лишний encoding в encode
    "UP037",                     # кавычки в type annotation
])

COMMIT_MSG = "style: автофикс ruff ({rules})"

# Области для коммитов (порядок важен)
AREAS = [
    ("core", "core/"),
    ("ui", "ui/"),
    ("tests", "tests/"),
    ("main", "main.py"),
]


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    """Запустить команду, вернуть результат."""
    print(f"$ {' '.join(cmd)}")
    return subprocess.run(
        cmd,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        check=check,
    )


def main():
    os.chdir(PROJECT_ROOT)

    # 1. Проверить, что дерево чистое (игнорируем untracked, они не мешают)
    res = run(["git", "status", "--porcelain"], check=False)
    dirty = [line for line in res.stdout.splitlines() if not line.startswith("??")]
    if dirty:
        print("ОШИБКА: дерево не чистое. Сначала закоммить или спрячь изменения.")
        print("\n".join(dirty))
        return 1

    # 2. Запустить ruff --fix
    print()
    print("=== ruff --fix ===")
    res = run(["ruff", "check", "--fix", "--select", RULES, "."], check=False)
    print(res.stdout)
    if res.stderr:
        print(res.stderr, file=sys.stderr)

    # 3. Проверить, что что-то изменилось
    res = run(["git", "status", "--porcelain"], check=False)
    if not res.stdout.strip():
        print("Нечего коммитить (ruff не изменил файлы).")
        return 0

    # 4. Прогнать тесты
    print()
    print("=== Тесты ===")
    res = run([sys.executable, "tests/run_tests.py"], check=False)
    print(res.stdout)
    if res.returncode != 0:
        print("ТЕСТЫ УПАЛИ. Откатываю изменения.")
        run(["git", "checkout", "--", "."], check=False)
        return 1
    print("Тесты OK.")

    # 5. Коммиты по областям
    print()
    print("=== Коммиты ===")
    for area_name, area_path in AREAS:
        res = run(["git", "status", "--porcelain", "--", area_path], check=False)
        if not res.stdout.strip():
            print(f"  {area_name}: нет изменений")
            continue
        run(["git", "add", area_path])
        msg = COMMIT_MSG.format(rules=RULES)
        res = run(["git", "commit", "-m", msg, "--", area_path], check=False)
        if res.returncode == 0:
            print(f"  {area_name}: OK")
        else:
            print(f"  {area_name}: ОШИБКА")
            print(res.stdout)
            print(res.stderr, file=sys.stderr)

    print()
    print("Готово.")
    return 0


if __name__ == '__main__':
    sys.exit(main())