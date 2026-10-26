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


def _format_git_dynamic_hint():
    """Подсказка для `git <подкоманда>` с динамическим списком.

    Разрешённые (SAFE, enabled) — как есть.
    Изменяющие/опасные (CHANGING/DANGEROUS, пока disabled) — в скобках
    «пока не поддерживается: ...».
    """
    allowed = git_jobs.list_allowed()
    registry = git_jobs.build_registry()

    future_changing = sorted(
        name for name, e in registry.items()
        if e.level == git_jobs.CHANGING and not e.enabled
    )
    future_dangerous = sorted(
        name for name, e in registry.items()
        if e.level == git_jobs.DANGEROUS and not e.enabled
    )

    parts = ['проброс read-only git ({})'.format(', '.join(allowed))]
    if future_changing:
        parts.append(
            'пока не поддерживается: {}'.format(', '.join(future_changing))
        )
    if future_dangerous:
        parts.append(
            'опасные (пока не поддерживается): {}'.format(
                ', '.join(future_dangerous)
            )
        )
    return '; '.join(parts)


def _format_command_line(cmd):
    """Одна строка помощи: `  ⚠ имя (алиасы) — hint (пометки)`."""
    prefix = _level_prefix(cmd.level)
    name = _format_name_with_aliases(cmd)

    if cmd.dynamic_git:
        hint = _format_git_dynamic_hint()
    else:
        hint = cmd.hint

    marks = []
    if cmd.background:
        marks.append('фоновый запуск')
    if cmd.ui_only:
        marks.append('в Консоли')

    suffix = ''
    if marks:
        suffix = ' ({})'.format(', '.join(marks))

    return '  {}{}  — {}{}'.format(prefix, name, hint, suffix)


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
            lines.append(_format_command_line(cmd))
        lines.append('')

    # Убираем финальную пустую строку, чтобы не было «хвоста».
    if lines and lines[-1] == '':
        lines.pop()

    return '\n'.join(lines)