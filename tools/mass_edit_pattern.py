# -*- coding: utf-8 -*-
"""Шаблон скрипта массовых правок в текстовых файлах проекта.

Как пользоваться:
1. Заполните список EDITS ниже (см. форматы правок и комментарии).
2. Запустите из корня репозитория:  python tools/mass_edit.py
3. Прочитайте отчёт. Каждый статус означает:
   ЗАМЕНЕНО / ВСТАВЛЕНО / ДОБАВЛЕНО — правка применена;
   УЖЕ ЕСТЬ   — правка уже стоит в файле (повторный запуск безопасен);
   НЕ НАЙДЕНО — якорь не совпал, файл не тронут (править вручную);
   НЕТ ФАЙЛА  — путь указан неверно.

Принципы безопасности:
- правка применяется только если якорь найден ровно один раз;
- правки идемпотентны: уже внесённая правка при повторном
  прогоне даст «УЖЕ ЕСТЬ», а не дубль;
- файл, где не найдено ни одного якоря, не изменяется вовсе;
- перед применением правка выводится в отчёт — всегда можно
  проверить глазами до коммита.

Режимы правок:
  replace  — заменить all occurrences строки old на new;
  insert_after — вставить new сразу после строки с якорем old
                 (уровень: line — той же строкой, block — блоком);
  append   — дописать new в конец файла;
  prepend  — вставить new в начало файла.
"""

import os
import sys

# Корень репозитория — папка на уровень выше tools/.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ------------------------------------------------------------------
# СПИСОК ПРАВОК — сюда вносить новые правки
#
# Форматы:
#   ("replace", путь, старый_текст, новый_текст)
#   ("insert_after", путь, якорь, вставка, "block"|"line")
#   ("append", путь, текст)
#   ("prepend", путь, текст)
#
# Пути — от корня репозитория, через os.path.join или "/".
# Старый/новый текст пишите тройными кавычками с реальными
# переносами строк: якорь должен совпасть дословно, включая
# отступы. Лучше копировать фрагмент из самого файла.
#
# Пример (раскомментируйте и правьте под себя):
# EDITS = [
#     ("replace",
#      "docs/help/commands/git-log.md",
#      "Вызов `git log` выполняется настоящим git",
#      "Вызов `git log` выполняется настоящим git (как и раньше)"),
#     ("insert_after",
#      "docs/help/console_safe.md",
#      "## Вызовы настоящего git",
#      "\nНовая строка после заголовка.\n",
#      "block"),
#     ("append",
#      "docs/help/changelog.md",
#      "\n## Новая секция\n\nТекст.\n"),
# ]
#
# Пустой список — скрипт напечатает напоминание и ничего не сделает.
EDITS = []

# ------------------------------------------------------------------


def full_path(rel):
    """Путь от корня репозитория к файлу."""
    return os.path.join(ROOT, *rel.replace("\\", "/").split("/"))


def apply_edit(rel, mode, old, new, insert_level="line"):
    """Применить одну правку. Возвращает строку-статус."""
    path = full_path(rel)
    if not os.path.isfile(path):
        return "НЕТ ФАЙЛА", None

    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()

    if mode == "replace":
        if not old:
            return "ОШИБКА: пустой якорь", None
        count = text.count(old)
        if count == 0:
            if new in text:
                return "УЖЕ ЕСТЬ", None
            return "НЕ НАЙДЕНО", None
        if count > 1:
            return "НЕ ОДНОЗНАЧНО: якорь встречается %d раз" % count, None
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace(old, new, 1))
        return "ЗАМЕНЕНО", None

    if mode == "insert_after":
        if not old:
            return "ОШИБКА: пустой якорь", None
        if new in text:
            return "УЖЕ ЕСТЬ", None
        count = text.count(old)
        if count == 0:
            return "НЕ НАЙДЕНО", None
        if count > 1:
            return "НЕ ОДНОЗНАЧНО: якорь встречается %d раз" % count, None
        idx = text.index(old)
        if insert_level == "line":
            end = text.find("\n", idx)
            if end == -1:
                end = len(text)
            else:
                end += 1  # включая перевод строки
        else:  # block: до конца якоря
            end = idx + len(old)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text[:end] + new + text[end:])
        return "ВСТАВЛЕНО", None

    if mode == "append":
        if new in text:
            return "УЖЕ ЕСТЬ", None
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.rstrip("\n") + "\n" + new)
        return "ДОБАВЛЕНО", None

    if mode == "prepend":
        if new in text:
            return "УЖЕ ЕСТЬ", None
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(new + text)
        return "ДОБАВЛЕНО", None

    return "ОШИБКА: неизвестный режим %r" % mode, None


def main():
    """Прогнать все правки и напечатать отчёт."""
    if not EDITS:
        print("Список EDITS пуст. Заполните его правками")
        print("в начале файла и запустите снова.")
        return 0

    print("=" * 60)
    print("Отчёт:")
    ok, skipped, failed = 0, 0, 0
    for edit in EDITS:
        mode, rel = edit[0], edit[1]
        old = edit[2] if len(edit) > 2 else ""
        new = edit[3] if len(edit) > 3 else ""
        level = edit[4] if len(edit) > 4 else "line"
        status, _ = apply_edit(rel, mode, old, new, level)
        print("  %-10s  %s" % (status, rel))
        if status in ("ЗАМЕНЕНО", "ВСТАВЛЕНО", "ДОБАВЛЕНО"):
            ok += 1
        elif status == "УЖЕ ЕСТЬ":
            skipped += 1
        else:
            failed += 1
    print("=" * 60)
    print("Применено: %d, уже было: %d, требуют внимания: %d"
          % (ok, skipped, failed))
    if failed:
        print("Проверьте позиции со статусами НЕ НАЙДЕНО /")
        print("НЕ ОДНОЗНАЧНО / ОШИБКА вручную.")
        return 1
    print("Все правки применены, ручного внимания не требуется.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
