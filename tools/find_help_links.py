"""Сканер справки NearlyGitAgent.

Проверяет ссылки в docs/help так же, как это делает окно справки:
цель разрешается от корня docs/help, независимо от того, в каком
подкаталоге лежит сама страница (см. HelpWindow._resolve), а имена
из PROJECT_DOCS ищутся дополнительно в корне проекта.

Находит:
- самоссылки — страница ведёт сама на себя;
- дубликаты — одна цель встречается на странице дважды и больше;
- битые ссылки — цели нет ни в docs/help, ни (для имён из PROJECT_DOCS)
  в корне проекта (включая выход за пределы каталога по "../");
- подозрительные метки — "git push" указывает не на git-push.md.

Ссылки после заголовка «Источник» не проверяются.
Ограничение: сканер просматривает только docs/help. Сами документы
корня (README.md, USER_GUIDE.md, ARCHITECTURE.md) не сканируются —
ссылки внутри них (в т. ч. на страницы справки) не проверяются.

Запуск из корня проекта: python tools\\find_help_links.py

Референс нормы (2026-11-27): самоссылки — 3 (поле «Синонимы» страниц
git-diff/git-log/git-status), дубликаты — 15 (сводная таблица + повтор
в разделах console_*.md). Значения ниже/выше — сигнал пересмотреть
решения в ARCHITECTURE.md, раздел «Система справки».
"""

import os
import posixpath
import re

LINK_RE = re.compile(
    r"\[([^\]]+)\]"
    r"\(([^)#\s]+)"
    r"(?:#[^\s)]*)?\)"
)

GIT_WORD_RE = re.compile(r"[a-z\-]+")

GIT_WORDS = {
    "status", "log", "diff", "show", "branch", "checkout", "switch",
    "merge", "rebase", "stash", "restore", "reset", "fetch", "remote",
    "blame", "reflog", "commit", "push",
}

# Документы уровня проекта, подключённые к справке. Имена — в нижнем
# регистре. Список должен совпадать с _PROJECT_DOCS в help_window.py.
PROJECT_DOCS = ("readme.md", "user_guide.md", "architecture.md")


def collect_md_files(docs_dir):
    """Все .md в docs/help рекурсивно, пути в posix-виде."""
    rel_paths = []
    for root, dirs, files in os.walk(docs_dir):
        for f in files:
            if f.endswith(".md"):
                rel = os.path.relpath(os.path.join(root, f), docs_dir)
                rel_paths.append(rel.replace(os.sep, "/"))
    return sorted(rel_paths)


def resolve(target):
    """Цель от корня docs/help — как в HelpWindow._resolve."""
    return posixpath.normpath(target.replace("\\", "/"))


def expected_stem(label):
    """Ожидаемое имя файла из метки: "git push" -> "git-push"."""
    words = [
        w.lower() for w in GIT_WORD_RE.findall(label)
        if w.lower() in GIT_WORDS
    ]
    if not words:
        return None
    return "git-" + "-".join(words)


def _target_exists(target, docs_dir, project_root):
    """Существует ли цель ссылки.

    target — путь после resolve(), в оригинальном регистре. Сначала
    ищем в docs/help; для имён из PROJECT_DOCS (сравнение без учёта
    регистра) — дополнительно в корне проекта. Выход за пределы
    каталога по "../" не совпадёт с PROJECT_DOCS и будет битым.
    """
    if target.lower() in PROJECT_DOCS:
        return os.path.isfile(
            os.path.join(project_root, target.replace("/", os.sep)))
    rel = target.replace("/", os.sep)
    return os.path.isfile(os.path.join(docs_dir, rel))


def scan(docs_dir):
    files = collect_md_files(docs_dir)
    known = {f.lower() for f in files}
    project_root = os.path.dirname(os.path.dirname(docs_dir))
    self_refs, dup_refs, broken, susp, split = [], [], [], [], []
    for fname in files:
        path = os.path.join(docs_dir, fname.replace("/", os.sep))
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
        seen = {}
        for i, line in enumerate(lines, 1):
            if line.lstrip().startswith("#") and "Источник" in line:
                break
            for label, target in LINK_RE.findall(line):
                full = resolve(target).lower()
                resolved = resolve(target)
                if full == fname.lower():
                    self_refs.append((fname, label, target, i))
                if not _target_exists(resolved, docs_dir, project_root):
                    broken.append((fname, label, target, i))
                seen.setdefault(full, []).append(i)
                exp = expected_stem(label)
                if exp:
                    stem = posixpath.splitext(
                        posixpath.basename(full))[0]
                    if exp not in stem:
                        susp.append((fname, label, target, i, exp))
            if re.search(r"\[[^\]]*$", line) \
                    or re.search(r"^\s*\)", line):
                split.append((fname, i, line.rstrip()))
        for name, rows in seen.items():
            if len(rows) > 1:
                dup_refs.append((fname, name, rows))
    return self_refs, dup_refs, broken, susp, split


def main():
    docs_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "docs", "help",
    )
    if not os.path.isdir(docs_dir):
        print("Каталог не найден: " + docs_dir)
        return 1
    self_refs, dup_refs, broken, susp, split = scan(docs_dir)
    print("Самоссылки (%d):" % len(self_refs))
    for page, label, target, line in self_refs:
        print("  %s, строка %d: [%s](%s)" % (page, line, label, target))
    if not self_refs:
        print("  нет")
    print("Дубликаты (%d):" % len(dup_refs))
    for page, name, rows in dup_refs:
        print("  %s: %s -> строки %s" % (page, name, rows))
    if not dup_refs:
        print("  нет")
    print("Битые ссылки (%d):" % len(broken))
    for page, label, target, line in broken:
        print("  %s, строка %d: [%s](%s)" % (page, line, label, target))
    if not broken:
        print("  нет")
    print("Подозрительные метки (%d):" % len(susp))
    for page, label, target, line, exp in susp:
        print("  %s, строка %d: [%s](%s), ожидалось %s.md"
              % (page, line, label, target, exp))
    if not susp:
        print("  нет")
    print("Разорванные ссылки (%d):" % len(split))
    for page, line, text in split:
        print("  %s, строка %d: %s" % (page, line, text))
    if not split:
        print("  нет")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
