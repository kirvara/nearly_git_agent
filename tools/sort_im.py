# tools/sort_im.py
"""Sort imported IM files into project folders by title keywords."""

import os
import re
import shutil
import sys

# Корень: import/im
BASE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "import", "im"
)

# Правила: (папка, regex на title, регистронезависимо)
# Порядок важен: более специфичные — выше.
RULES = [
    ("_unsorted",              r"^\s*$"),
    ("NearlyGitAgent",         r"nearly[_ ]?git|nearlygit|NG\b"),
    ("InstructionManager",     r"instruction[_ ]?manager|менеджер\s+инструкц|мененджер\s+инструкц|IM\b|IM-|основной\s+файл|обновлённая\s+архитектура|сборка\s+менеджеринструкций|инструктор\s+с\s+запоминанием"),
    ("BOMFileManager",         r"bom|bomfile|bommanager|file[_ ]?manager|mainpycode|полная\s+структура|оптимизированную\s+версию\s+для\s+сборки|bommanager_full|build\s+advanced"),
    ("Home_Gydromet",          r"gydromet|home[_ ]?gydromet|plot\s*widget|main\s*window|temp\s*plot|sprint|matplotlib|давлени|ветер|облачн|осадк|геокод|форматирование\s+оси|легенд|ширину\s+графика|guitemp|guiplot|передаче|отладкой|модификация\s+существующего\s+pressureplot"),
    ("BarterCalculator",       r"barter|бартер|barter_calc|barter_calculator|бартк|БК\b|БК\s"),
    ("Pathfinding",            r"pathfinding|константы\s+приложения|сетк|A\s+алгоритм|поиск\s+пути|карт[аы]\b|grid|pathfinder|геометрическ|управление\s+путями|ресурс|точки\s+маршрута|препятстви|главное\s+окно\s+приложения|точка\s+входа|фоновыми\s+изображениями|загрузка\s+и\s+управление"),
    ("kotvetu",                r"kotvetu|drupal"),
    ("LLM_Rules",              r"правила\s+для\s+ллм|команды\s+управления\s+llm|llm\b|конец\s+работы|экспресс-команды|оптимизированная\s+версия|правила\s+для\s+сессии|обновленные\s+правила|conventional\s+commits|краткая\s+версия|генерация\s+cc-коммитов"),
    ("Capsules",               r"контекстная\s+капсула|капсула|стратегия\s+на|фиксация|зафиксировано|сессия|сессии|план\s+на|план\s+фазы|задача\s+выполнена|бэклог|уточнение\s+к\s+плану"),
    ("Misc",                   r".*"),
]


def pick_folder(title):
    """Return target folder for title based on first matching rule."""
    for folder, pattern in RULES:
        if re.search(pattern, title, re.IGNORECASE):
            return folder
    return "Misc"


def main():
    if not os.path.isdir(BASE):
        print(f"ERROR: not found: {BASE}")
        sys.exit(1)

    # Только файлы в корне import/im
    files = [f for f in os.listdir(BASE) if os.path.isfile(os.path.join(BASE, f))]
    files.sort()

    if not files:
        print("Nothing to sort.")
        return

    moved = 0
    per_folder = {}
    for fname in files:
        # Извлекаем title из имени после {id}_
        m = re.match(r"^[^_]+_(.+)\.(md|txt)$", fname)
        title = m.group(1) if m else fname
        # Восстанавливаем пробелы из подчёркиваний (грубо, но для эвристики хватит)
        title_probe = title.replace("_", " ")

        folder = pick_folder(title_probe)
        target_dir = os.path.join(BASE, folder)
        os.makedirs(target_dir, exist_ok=True)

        src = os.path.join(BASE, fname)
        dst = os.path.join(target_dir, fname)

        # Защита от коллизий в целевой папке
        n = 1
        stem, ext = os.path.splitext(fname)
        while os.path.exists(dst):
            n += 1
            dst = os.path.join(target_dir, f"{stem}_{n}{ext}")

        shutil.move(src, dst)
        moved += 1
        per_folder[folder] = per_folder.get(folder, 0) + 1

    print(f"Moved: {moved}")
    print("Per folder:")
    for folder in sorted(per_folder):
        print(f"  {folder}: {per_folder[folder]}")


if __name__ == "__main__":
    main()