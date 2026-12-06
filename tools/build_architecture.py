#!/usr/bin/env python3
"""Сборка канона ARCHITECTURE.md из частей (arch/) по маркерам include.

Канон содержит пары маркеров:

    <!-- include: arch/<имя>.md begin -->
    <содержимое части>
    <!-- include: arch/<имя>.md end -->

Часть в arch/ — источник правды. Скрипт подставляет её содержимое
между маркерами. Править канон между маркерами нельзя: правка
затирается следующей сборкой. Правится часть, затем сборка.

Запуск из корня проекта:
    python tools/build_architecture.py           # собрать и записать
    python tools/build_architecture.py --check   # только сверка
"""

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CANON = ROOT / "ARCHITECTURE.md"

MARKER_RE = re.compile(
    r"<!--\s*include:\s*(?P<rel>\S+)\s+begin\s*-->"
    r"(?P<body>.*?)"
    r"<!--\s*include:\s*(?P=rel)\s+end\s*-->",
    re.DOTALL,
)


def read_canon():
    """Читает канон с сохранением переводов строк (без перевода CRLF)."""
    return CANON.read_bytes().decode("utf-8")


def marker_paths(text):
    """Список путей частей, на которые указывают маркеры канона."""
    return [m.group("rel") for m in MARKER_RE.finditer(text)]


def _eol(text):
    """Преобладающий перевод строк текста: CRLF или LF."""
    return "\r\n" if "\r\n" in text else "\n"


def build_text(text):
    """Собирает текст канона: подставляет части между маркерами."""

    def repl(match):
        rel = match.group("rel")
        part = ROOT / rel
        if not part.is_file():
            raise FileNotFoundError(f"нет файла части: {rel}")
        eol = _eol(text)
        content = part.read_text(encoding="utf-8")
        content = content.rstrip("\r\n").replace("\r\n", eol).replace("\r", eol).replace("\n", eol)
        if not content:
            return match.group(0)  # пустая часть — канон не трогаем
        return (
            f"<!-- include: {rel} begin -->"
            f"{eol}{content}{eol}"
            f"<!-- include: {rel} end -->"
        )

    return MARKER_RE.sub(repl, text)


def main():
    """Точка входа: сборка или сверка канона (--check)."""
    parser = argparse.ArgumentParser(description="Сборка канона из частей arch/")
    parser.add_argument("--check", action="store_true", help="только сверка, без записи")
    args = parser.parse_args()
    try:
        canon = read_canon()
        built = build_text(canon)
    except FileNotFoundError as exc:
        print(f"Ошибка: {exc}")
        return 2
    if built == canon:
        print("Канон свеж.")
        return 0
    if args.check:
        print("Канон не свеж: запусти python tools/build_architecture.py")
        return 1
    with CANON.open("w", encoding="utf-8", newline="") as f:
        f.write(built)
    print("Канон пересобран.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
