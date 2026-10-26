# core/console/help.py

"""Формирование текста команды «помощь» из реестра команд.

Источник правды — core.console.commands (реестр) и core.console.git_jobs
(список git-подкоманд). Рукописного текста здесь нет: любые изменения
списка команд автоматически отражаются в помощи.

Формат:
    Доступные команды:

    <Секция>
      <префикс> <имя> [(алиасы)]  — <hint>
      ...

Префиксы уровней:
    SAFE       — без префикса
    CHANGING   — ⚠
    DANGEROUS  — ⛔

Пометки:
    background — «(фоновый запуск)»
    ui_only    — «(в Консоли)»
    dynamic_git — «git <подкоманда>» с перечислением из git_jobs
                  (разрешённые, с подтверждением, будущие — отдельными
                  строками с отступом)
"""

from core.console import commands as cmd_registry
from core.console import git_jobs


def _level_prefix(level):
    """Префикс по уровню опасности."""
    if level == git_jobs.CHANGING:
        return '⚠ '
    if level == git_jobs.DANGEROUS:
        return '⛔ '
    return ''


def _format_name_with_aliases(cmd):
    """Имя с алиасами в скобках: `git-статус (git-status)`."""
    if not cmd.aliases:
        return cmd.name
    return '{} ({})'.format(cmd.name, ', '.join(cmd.aliases))


def _dynamic_git_name(cmd):
    """Имя для dynamic_git: `git <подкоманда>`."""
    if cmd.dynamic_git:
        return '{} <подкоманда>'.format(cmd.name)
    return _format_name_with_aliases(cmd)


def _git_dynamic_lines():
    """Строки с отступом для `git <подкоманда>`.

    Возвращает список строк (без базовой строки команды):
        Разрешено: ...                       (SAFE enabled)
        С подтверждением: ...                (CHANGING enabled)
        С подтверждением словом: ...         (DANGEROUS enabled)
        Пока не поддерживается: ...          (CHANGING disabled)
        Опасные (пока не поддерживается): ... (DANGEROUS disabled)
    Пустые группы опускаются.
    """
    allowed = git_jobs.list_allowed()
    registry = git_jobs.build_registry()

    enabled_changing = sorted(
        name for name, e in registry.items()
        if e.level == git_jobs.CHANGING and e.enabled
    )
    enabled_dangerous = sorted(
        name for name, e in registry.items()
        if e.level == git_jobs.DANGEROUS and e.enabled
    )
    future_changing = sorted(
        name for name, e in registry.items()
        if e.level == git_jobs.CHANGING and not e.enabled
    )
    future_dangerous = sorted(
        name for name, e in registry.items()
        if e.level == git_jobs.DANGEROUS and not e.enabled
    )

    lines = []
    if allowed:
        lines.append('    Разрешено: {}'.format(', '.join(allowed)))
    if enabled_changing:
        lines.append(
            '    С подтверждением: {}'.format(', '.join(enabled_changing))
        )
    if enabled_dangerous:
        lines.append(
            '    С подтверждением словом: {}'.format(
                ', '.join(enabled_dangerous)
            )
        )
    if future_changing:
        lines.append(
            '    Пока не поддерживается: {}'.format(', '.join(future_changing))
        )
    if future_dangerous:
        lines.append(
            '    Опасные (пока не поддерживается): {}'.format(
                ', '.join(future_dangerous)
            )
        )
    return lines


def _format_command_lines(cmd):
    """Строки помощи для одной команды.

    Обычная команда — одна строка.
    dynamic_git — базовая строка + подстроки с отступом.
    """
    prefix = _level_prefix(cmd.level)
    name = _dynamic_git_name(cmd)

    marks = []
    if cmd.background:
        marks.append('фоновый запуск')
    if cmd.ui_only:
        marks.append('в Консоли')

    suffix = ''
    if marks:
        suffix = ' ({})'.format(', '.join(marks))

    if cmd.dynamic_git:
        base_hint = 'проброс read-only git'
        base = '  {}{}  — {}{}'.format(prefix, name, base_hint, suffix)
        return [base] + _git_dynamic_lines()

    return ['  {}{}  — {}{}'.format(prefix, name, cmd.hint, suffix)]


def build_help_text(registry=None):
    """Собрать текст «помощь» из реестра команд.

    registry — dict имя/алиас -> Command (по умолчанию build_commands()).
    Возвращает строку, готовую к выводу в Консоль.
    """
    if registry is None:
        registry = cmd_registry.build_commands()

    lines = ['Доступные команды:', '']

    for section, items in cmd_registry.get_by_section(registry):
        if not items:
            continue
        lines.append(section)
        for cmd in items:
            lines.extend(_format_command_lines(cmd))
        lines.append('')

    # Убираем финальную пустую строку, чтобы не было «хвоста».
    if lines and lines[-1] == '':
        lines.pop()

    return '\n'.join(lines)