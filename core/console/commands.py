"""Реестр команд консоли: имя, обработчик, уровень опасности.

Единый источник правды для:
- генерации текста «помощь» (help.py);
- подтверждений перед изменяющими командами (ui/console/background.py);
- диспетчеризации ввода (ui/console/execute.py).

Модуль не зависит от Tk и не исполняет команды — только описывает их.
Уровни опасности берутся из git_jobs (SAFE/CHANGING/DANGEROUS).

Поля Command:
    name                 — каноническое имя (для lookup и помощи)
    aliases              — список альтернативных имён (lookup регистронезависим)
    level                — SAFE / CHANGING / DANGEROUS (из git_jobs)
    section              — раздел в помощи (см. SECTIONS)
    hint                 — короткое описание для помощи
    needs_confirm        — нужно подтверждение messagebox
    needs_double_confirm — нужно двойное подтверждение (⛔)
    background           — выполняется фоново (jobs.run_process)
    ui_only              — команда уровня UI (например, очистить)
    dynamic_git          — `git <подкоманда>`: список берётся из git_jobs
    enabled              — доступна ли команда сейчас
"""

from core.console import git_jobs

SAFE = git_jobs.SAFE
CHANGING = git_jobs.CHANGING
DANGEROUS = git_jobs.DANGEROUS

# Порядок секций в тексте помощи.
SECTIONS = [
    'Безопасные (только чтение, не меняют проект)',
    'Изменяющие (с предупреждением, можно отменить)',
    'Необратимые (отменить нельзя)',
    'Прочее',
]


class Command:
    """Описание команды консоли."""

    def __init__(self, name, level, section, hint, aliases=None,
                 needs_confirm=False, needs_double_confirm=False,
                 background=False, ui_only=False, dynamic_git=False,
                 enabled=True):
        """Создать описание команды."""
        self.name = name
        self.level = level
        self.section = section
        self.hint = hint
        self.aliases = list(aliases) if aliases else []
        self.needs_confirm = needs_confirm
        self.needs_double_confirm = needs_double_confirm
        self.background = background
        self.ui_only = ui_only
        self.dynamic_git = dynamic_git
        self.enabled = enabled


def build_commands():
    """Собрать реестр команд: dict имя/алиас -> Command.

    Канонические имена и алиасы — отдельные ключи, ссылаются
    на один и тот же объект Command.
    """
    entries = [
        # --- Безопасные ---
        Command(
            name='помощь',
            level=SAFE,
            section=SECTIONS[0],
            hint='этот список',
        ),
        Command(
            name='покажи',
            level=SAFE,
            section=SECTIONS[0],
            hint='прочитать файл',
        ),
        Command(
            name='git-статус',
            level=SAFE,
            section=SECTIONS[0],
            hint='что изменено в рабочей копии',
            aliases=['git-status'],
        ),
        Command(
            name='git-диф',
            level=SAFE,
            section=SECTIONS[0],
            hint='текущие изменения',
            aliases=['git-diff'],
        ),
        Command(
            name='git-лог',
            level=SAFE,
            section=SECTIONS[0],
            hint='последние N коммитов (по умолчанию 10)',
            aliases=['git-log'],
        ),
        Command(
            name='git',
            level=SAFE,
            section=SECTIONS[0],
            hint='вызвать настоящий git (только чтение)',
            dynamic_git=True,
        ),
        Command(
            name='предложи-коммит',
            level=SAFE,
            section=SECTIONS[0],
            hint='предложение CC-сообщения (Ollama)',
        ),
        Command(
            name='тесты',
            level=SAFE,
            section=SECTIONS[0],
            hint='прогнать тесты',
            background=True,
        ),
        # --- Изменяющие ---
        Command(
            name='открой',
            level=CHANGING,
            section=SECTIONS[1],
            hint='открыть в Блокноте (создаст пустой, если нет); '
                 'барьер синтаксиса не действует',
            needs_confirm=True,
        ),

        # --- Необратимые ---
        Command(
            name='измени',
            level=DANGEROUS,
            section=SECTIONS[2],
            hint='перезаписать файл через Ollama',
            needs_confirm=True,
        ),
        Command(
            name='запусти',
            level=DANGEROUS,
            section=SECTIONS[2],
            hint='выполнить любую shell-команду',
            needs_confirm=True,
        ),
        Command(
            name='коммит',
            level=DANGEROUS,
            section=SECTIONS[2],
            hint='создать коммит со всеми изменениями',
            needs_confirm=True,
        ),
        Command(
            name='обнови-коммит',
            level=DANGEROUS,
            section=SECTIONS[2],
            hint='изменить сообщение последнего коммита',
            needs_confirm=True,
        ),

        # --- Прочее ---
        Command(
            name='очистить',
            level=SAFE,
            section=SECTIONS[3],
            hint='очистить вывод Консоли',
            ui_only=True,
        ),
        Command(
            name='выход',
            level=SAFE,
            section=SECTIONS[3],
            hint='выйти из агента',
        ),
    ]

    registry = {}
    for entry in entries:
        registry[entry.name.lower()] = entry
        for alias in entry.aliases:
            registry[alias.lower()] = entry
    return registry


def get(name, registry=None):
    """Найти команду по имени/алиасу. Возвращает Command или None."""
    if registry is None:
        registry = build_commands()
    return registry.get(name.strip().lower())


def get_by_section(registry=None):
    """Сгруппировать команды по секциям, сохраняя порядок SECTIONS.

    Возвращает список (section, [Command, ...]). Внутри секции —
    канонические имена по алфавиту (кириллица — по кодовым точкам).
    """
    if registry is None:
        registry = build_commands()

    # Канонические (не алиасы): ключ == name.lower().
    canonical = {
        name: cmd for name, cmd in registry.items()
        if name == cmd.name.lower()
    }

    result = []
    for section in SECTIONS:
        items = [cmd for cmd in canonical.values() if cmd.section == section]
        items.sort(key=lambda c: c.name)
        result.append((section, items))
    return result