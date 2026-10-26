"""Git-команды для консоли: whitelist, уровни опасности, сборка argv.

Модуль не зависит от Tk. Классифицирует git-подкоманды по степени
опасности и собирает argv для запуска (через core.console.jobs или
напрямую через git_ops).

Уровни опасности:
    SAFE      — только чтение, без подтверждения (status, log, diff...).
    CHANGING  — меняет рабочую копию/удалённый репозиторий, нужно
                подтверждение (push, pull, fetch, restore, checkout, stash).
    DANGEROUS — необратимо/разрушительно, нужно ДВОЙНОЕ подтверждение
                (push --force, reset --hard, clean -fd).

Реестр — единый источник правды для ui (помощь, подтверждения) и для
будущих шагов (фоновый запуск push/pull через core.console.jobs).

ВАЖНО: до шага 11 изменяющие команды помечены enabled=False и НЕ
исполняются — поведение консоли сохраняется (read-only + отказ для
push и т.п.). Флаг enabled переключим, когда будет фоновый мост.
"""

SAFE = 'safe'
CHANGING = 'changing'
DANGEROUS = 'dangerous'


class GitCommand:
    """Описание git-команды консоли: подкоманда, уровень, флаги."""

    def __init__(self, name, level, enabled, needs_confirm,
                 needs_double_confirm, hint):
        """Создать описание git-команды."""
        self.name = name
        self.level = level
        self.enabled = enabled
        self.needs_confirm = needs_confirm
        self.needs_double_confirm = needs_double_confirm
        self.hint = hint


# Read-only подкоманды, разрешённые сейчас (перенесено 1:1 из agent.cmd_git).
_READ_ONLY = {
    'status': 'что изменено в рабочей копии',
    'log': 'последние коммиты',
    'diff': 'текущие изменения',
    'branch': 'список веток',
    'show': 'показать объект/коммит',
    'blame': 'кто менял строки файла',
    'reflog': 'история перемещений HEAD',
    'remote': 'удалённые репозитории (только -v/--verbose)',
}

# Изменяющие подкоманды — заготовки на шаг 11/12. Пока enabled=False.
_CHANGING_PLANS = {
    'push': 'отправить коммиты в удалённый репозиторий',
    'pull': 'забрать и слить изменения из удалённого',
    'fetch': 'забрать изменения без слияния',
    'restore': 'отменить изменения в файлах (необратимо)',
    'checkout': 'переключить ветку/файлы',
    'stash': 'спрятать/вернуть изменения',
}

# Опасные варианты — требуют двойного подтверждения (на шаг 11/12).
_DANGEROUS_PLANS = {
    'push --force': 'принудительная отправка, перезапишет удалённую ветку',
    'reset --hard': 'сброс рабочей копии и индекса (потеря изменений)',
    'clean -fd': 'удалить неотслеживаемые файлы и папки',
}


def build_registry():
    """Собрать реестр git-команд: dict имя -> GitCommand."""
    registry = {}

    for name, hint in _READ_ONLY.items():
        registry[name] = GitCommand(
            name=name,
            level=SAFE,
            enabled=True,
            needs_confirm=False,
            needs_double_confirm=False,
            hint=hint,
        )

    for name, hint in _CHANGING_PLANS.items():
        registry[name] = GitCommand(
            name=name,
            level=CHANGING,
            enabled=False,
            needs_confirm=True,
            needs_double_confirm=False,
            hint=hint,
        )

    for name, hint in _DANGEROUS_PLANS.items():
        registry[name] = GitCommand(
            name=name,
            level=DANGEROUS,
            enabled=False,
            needs_confirm=True,
            needs_double_confirm=True,
            hint=hint,
        )

    return registry


def is_allowed(subcmd, registry=None):
    """Проверить, разрешена ли подкоманда (уровень SAFE, enabled=True)."""
    if registry is None:
        registry = build_registry()
    entry = registry.get(subcmd.lower())
    return entry is not None and entry.enabled


def list_allowed(registry=None):
    """Вернуть отсортированный список разрешённых (SAFE) подкоманд."""
    if registry is None:
        registry = build_registry()
    return sorted(
        name for name, e in registry.items() if e.enabled and e.level == SAFE
    )


def validate_remote_args(args):
    """Проверить аргументы `git remote`: разрешено только -v/--verbose.

    Возвращает (ok: bool, message: str).
    """
    if not args:
        return False, 'Разрешено только `git remote -v` (просмотр).'
    tail = ' '.join(args).strip()
    if tail not in ('-v', '--verbose'):
        return False, 'Разрешено только `git remote -v` (просмотр).'
    return True, ''


def build_argv(subcmd, rest_args, registry=None):
    """Собрать argv для `git <subcmd> <rest_args>`.

    Возвращает (ok: bool, argv_or_message).
    - Если подкоманда не разрешена — (False, текст отказа).
    - Если remote с недопустимыми аргументами — (False, текст отказа).
    - Иначе — (True, ['git', subcmd, ...rest]).
    """
    if registry is None:
        registry = build_registry()

    sub = subcmd.lower()
    if not is_allowed(sub, registry):
        allowed = list_allowed(registry)
        return False, (
            'Команда `git {sub}` пока не поддерживается в Консоли '
            '(во избежание случайных изменений).\n'
            'Доступны: {names}.'
        ).format(sub=sub, names=', '.join(allowed))

    if sub == 'remote':
        ok, msg = validate_remote_args(rest_args)
        if not ok:
            return False, msg

    argv = ['git', sub]
    argv.extend(rest_args)
    return True, argv