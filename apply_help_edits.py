# -*- coding: utf-8 -*-
"""Пакетная правка справки NGA: замена «проброса» и пометки о нереализованных командах.

Запуск из корня репозитория:
    python apply_help_edits.py

Можно указать другой корень:
    python apply_help_edits.py C:\путь\к\проекту

Скрипт читает файлы в utf-8, сохраняет переводы строк и работает
идемпотентно: повторный запуск ничего не задвоит. Если якорная
строка не найдена — правка пропускается с пометкой в отчёте,
файл не трогается.
"""

import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
CMDS = ROOT / "docs" / "help" / "commands"

# --- Точечные замены: (путь, старый текст, новый текст) ---
REPLACEMENTS = [
    # Хинт команды git в реестре
    (
        ROOT / "core" / "console" / "commands.py",
        "hint='проброс read-only git',",
        "hint='вызвать настоящий git (только чтение)',",
    ),
    # git-лог.md — 4 замены
    (
        CMDS / "git-log.md",
        "- Через проброс `git log` доступен настоящий git с полным форматом\n"
        "  и любыми аргументами на чтение.",
        "- Вызов `git log` выполняется настоящим git — полный формат\n"
        "  и любые его аргументы на чтение.",
    ),
    (
        CMDS / "git-log.md",
        "| проброс `git log <флаги>` | настоящий git: полный формат, "
        "любые аргументы на чтение — например, `--oneline` | "
        "когда нужен полный формат или фильтрация, которых нет у агента |",
        "| `git log <флаги>` — вызов настоящего git | полный формат "
        "настоящего git и любые его аргументы на чтение — например, "
        "`--oneline` | когда нужен полный формат или фильтрация, "
        "которых нет у агента |",
    ),
    (
        CMDS / "git-log.md",
        "Если нужен однострочный формат настоящего git — через проброс:",
        "Если нужен однострочный формат настоящего git:",
    ),
    (
        CMDS / "git-log.md",
        "Проброс выполняет настоящий git, поэтому принимает все его флаги;\n"
        "речь только про чтение — ничего не меняющие аргументы.",
        "Команду выполняет настоящий git, поэтому принимает все его флаги;\n"
        "речь только про чтение — ничего не меняющие аргументы.",
    ),
    (
        CMDS / "git-log.md",
        "- Проброс `git log` показывает коммиты в формате настоящего git —\n"
        "  он подробнее и длиннее агентского.",
        "- Вызов `git log` показывает коммиты в формате настоящего git —\n"
        "  он подробнее и длиннее агентского.\n"
        "- Настоящий git из консоли доступен только на чтение: агент\n"
        "  передаёт ему не меняющие ничего команды (`git log`, `git diff`,\n"
        "  `git status`, `git show`), а изменяющие подкоманды недоступны.",
    ),
    # git-диф.md — 3 замены
    (
        CMDS / "git-diff.md",
        "- Через проброс `git diff` доступен настоящий git с его аргументами:\n"
        "  сводка, сравнение с любым коммитом и прочее.",
        "- Вызов `git diff` выполняется настоящим git с его аргументами:\n"
        "  сводка, сравнение с любым коммитом и прочее.",
    ),
    (
        CMDS / "git-diff.md",
        "- **Проброс подробнее.** `git diff --stat` даёт сводку по файлам,\n"
        "  `git diff HEAD` — разницу с последним коммитом в полном формате\n"
        "  настоящего git.",
        "- **Вызов настоящего git подробнее.** `git diff --stat` даёт\n"
        "  сводку по файлам, `git diff HEAD` — разницу с последним\n"
        "  коммитом в полном формате настоящего git.",
    ),
    (
        CMDS / "git-diff.md",
        "Сводка вместо построчного диффа — через проброс:",
        "Сводка вместо построчного диффа:",
    ),
    # git-статус.md — 2 замены
    (
        CMDS / "git-status.md",
        "- Через проброс `git status` доступен полный стандартный вывод\n"
        "  настоящего git.",
        "- Вызов `git status` выполняется настоящим git — полный\n"
        "  стандартный вывод.",
    ),
    (
        CMDS / "git-status.md",
        "- **Проброс даёт полный формат.** `git status` настоящего git\n"
        "  подробнее; `git status --porcelain` выводит машиночитаемый\n"
        "  формат — им пользуется сама программа перед\n"
        "  [git checkout](commands/git-checkout.md).",
        "- **Вызов настоящего git даёт полный формат.** `git status`\n"
        "  настоящего git подробнее; `git status --porcelain` выводит\n"
        "  машиночитаемый формат — им пользуется сама программа перед\n"
        "  [git checkout](commands/git-checkout.md).",
    ),
]

# --- Вставка пометки после первого абзаца страницы ---
WARNING_PUSH = (
    "> **Внимание:** команда пока не реализована в агенте — страница\n"
    "> оставлена для справочной полноты. Отправка коммитов появится\n"
    "> с обновлениями."
)
WARNING_FORCE = (
    "> **Внимание:** команда пока не реализована в агенте — включая\n"
    "> описанное слово подтверждения. Страница оставлена для\n"
    "> справочной полноты."
)
WARNING_MERGE = (
    "> **Внимание:** команда пока не реализована в агенте — страница\n"
    "> оставлена для справочной полноты. Слияние появится\n"
    "> с обновлениями."
)
WARNING_SWITCH = (
    "> **Внимание:** команда пока не реализована в агенте — страница\n"
    "> оставлена для справочной полноты. Переключение веток появится\n"
    "> с обновлениями."
)
WARNING_BRANCH = (
    "> **Внимание:** создание и удаление веток в агенте пока\n"
    "> не реализованы — страница описывает команду в расчёте на будущую\n"
    "> поддержку. Посмотреть список веток уже можно: `git branch`\n"
    "> выполняется настоящим git — он доступен только на чтение."
)

INSERTS = [
    (CMDS / "git-push.md", WARNING_PUSH),
    (CMDS / "git-push-force.md", WARNING_FORCE),
    (CMDS / "git-merge.md", WARNING_MERGE),
    (CMDS / "git-switch.md", WARNING_SWITCH),
    (CMDS / "git-branch.md", WARNING_BRANCH),
]

APPENDIX = (
    "\n\nВызовы настоящего git (`git ...`) из консоли — только на чтение:\n"
    "посмотреть историю, статус, разницу, отдельный коммит можно;\n"
    "отправить, слить, переключить ветку — нет.\n"
)


def insert_after_first_paragraph(text, block):
    """Вставить block после первого абзаца страницы.

    Заголовок пропускаем вместе с пустыми строками за ним,
    абзац считаем от первой строки текста до следующей пустой.
    """
    lines = text.split("\n")
    head = next((i for i, ln in enumerate(lines) if ln.startswith("# ")), None)
    if head is None:
        return None
    i = head + 1
    while i < len(lines) and lines[i].strip() == "":
        i += 1  # пустые строки сразу после заголовка пропускаем
    if i >= len(lines):
        return None
    for j in range(i, len(lines)):
        if lines[j].strip() == "":
            lines[j + 1:j + 1] = [block, ""]
            return "\n".join(lines)
    # файл без завершающей пустой строки: абзац — последний блок
    lines.extend(["", block])
    return "\n".join(lines)


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


report = []

# Замены
for path, old, new in REPLACEMENTS:
    rel = path.relative_to(ROOT)
    if not path.exists():
        report.append(f"НЕТ ФАЙЛА  {rel}")
        continue
    text = read(path)
    if new in text:
        report.append(f"УЖЕ ЕСТЬ   {rel}")
        continue
    if old not in text:
        report.append(f"НЕ НАЙДЕНО {rel}  — якорь не совпал, правьте вручную")
        continue
    write(path, text.replace(old, new, 1))
    report.append(f"ЗАМЕНЕНО   {rel}")

# Вставки
for path, block in INSERTS:
    rel = path.relative_to(ROOT)
    if not path.exists():
        report.append(f"НЕТ ФАЙЛА  {rel}")
        continue
    text = read(path)
    if "пока не реализована" in text or "не реализованы" in text:
        report.append(f"УЖЕ ЕСТЬ   {rel}")
        continue
    new_text = insert_after_first_paragraph(text, block)
    if new_text is None:
        report.append(f"НЕ НАЙДЕНО {rel}  — не найден первый абзац, правьте вручную")
        continue
    write(path, new_text)
    report.append(f"ВСТАВЛЕНО  {rel}")

# console_safe.md
safe = CMDS.parent / "console_safe.md"
rel = safe.relative_to(ROOT)
if not safe.exists():
    report.append(f"НЕТ ФАЙЛА  {rel}")
else:
    text = read(safe)
    if "только на чтение" in text:
        report.append(f"УЖЕ ЕСТЬ   {rel}")
    else:
        write(safe, text.rstrip("\n") + APPENDIX)
        report.append(f"ДОБАВЛЕНО  {rel}")

print("=" * 60)
print("Отчёт:")
for line in report:
    print("  " + line)
not_found = sum(1 for r in report if r.startswith("НЕ НАЙДЕНО"))
missing = sum(1 for r in report if r.startswith("НЕТ ФАЙЛА"))
print("=" * 60)
if not_found or missing:
    print(f"Требует ручного внимания: {not_found + missing} шт. — сверитесь с отчётом.")
else:
    print("Все правки применены, ручного внимания не требуется.")
