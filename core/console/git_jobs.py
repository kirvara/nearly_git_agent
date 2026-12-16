# core/console/git_jobs.py

"""Git-команды для консоли: whitelist, уровни опасности, сборка argv.

Модуль не зависит от Tk. Классифицирует git-подкоманды по степени
опасности и собирает argv для запуска (через core.console.jobs или
напрямую через git_ops).

Уровни опасности:
    SAFE      — только чтение, без подтверждения (status, log, diff, fetch).
    CHANGING  — меняет рабочую копию/удалённый репозиторий, нужно
                подтверждение (push, pull, stash, switch, merge).
    DANGEROUS — необратимо/разрушительно, нужно подтверждение со словом
                (push --force, restore; reset --hard/clean -fd — шаг 12).

Поле background=True — команда выполняется фоново через
ui.console_ui.background.run_job (сетевые операции: fetch, push, pull,
push --force). Read-only (status, log, diff, ...) и локальные быстрые
изменяющие (restore, stash, switch, merge) — синхронно.

Поле barrier=True — команда идёт через барьер тестов
(ui.git.test_barrier.ensure_tests) перед подтверждением и запуском.

Реестр — единый источник правды для ui (помощь, подтверждения,
список барьера) и для фонового запуска push/pull/fetch через
core.console.jobs.

Статус на шаг 12.6 (слияние веток merge включено):
- SAFE:    status, log, diff, branch, show, blame, reflog, remote, fetch.
- CHANGING enabled=True:  push, pull, stash, switch, merge.
- CHANGING enabled=False: (нет). checkout удалён, заменён на switch
  (сообщение о замене — build_argv).
- DANGEROUS enabled=True:  push --force, restore.
- DANGEROUS enabled=False: reset --hard, clean -fd (шаг 12, бэклог).
"""

SAFE = 'safe'
CHANGING = 'changing'
DANGEROUS = 'dangerous'


class GitCommand:
    """Описание git-команды консоли: подкоманда, уровень, флаги."""

    def __init__(self, name, level, enabled, needs_confirm,
                 needs_double_confirm, hint, confirm_word=None,
                 background=False, barrier=False):
        """Создать описание git-команды."""
        self.name = name
        self.level = level
        self.enabled = enabled
        self.needs_confirm = needs_confirm
        self.needs_double_confirm = needs_double_confirm
        self.hint = hint
        self.confirm_word = confirm_word
        self.background = background
        self.barrier = barrier


# Read-only подкоманды + fetch (сетевой, но не меняет рабочую копию).
_READ_ONLY = {
    'status': 'что изменено в рабочей копии',
    'log': 'последние коммиты',
    'diff': 'текущие изменения',
    'branch': 'список веток',
    'show': 'показать объект/коммит',
    'blame': 'кто менял строки файла',
    'reflog': 'история перемещений HEAD',
    'remote': 'удалённые репозитории (только -v/--verbose)',
    'fetch': 'забрать изменения без слияния',
}

# Сетевые read-only: выполняются фоново.
_READ_ONLY_BACKGROUND = {'fetch'}

# Изменяющие подкоманды. На шаге 11 включены push/pull,
# на 12.4 — stash, на 12.5 — switch, на 12.6 — merge.
_CHANGING_PLANS = {
    'push': 'отправить коммиты в удалённый репозиторий',
    'pull': 'забрать и слить изменения из удалённого',
    'stash': 'спрятать/вернуть изменения',
    'switch': 'переключить ветку',
    'merge': 'слить ветку в текущую (с разбором конфликтов)',
}

_CHANGING_ENABLED = {'push', 'pull', 'stash', 'switch', 'merge'}
_CHANGING_BACKGROUND = {'push', 'pull'}

# Опасные варианты. На шаге 12.2 включён restore.
# reset --hard / clean -fd остаются disabled (бэклог).
_DANGEROUS_PLANS = {
    'push --force': 'принудительная отправка, перезапишет удалённую ветку',
    'restore': 'отменить изменения в файлах (необратимо)',
    'reset --hard': 'сброс рабочей копии и индекса (потеря изменений)',
    'clean -fd': 'удалить неотслеживаемые файлы и папки',
}

_DANGEROUS_ENABLED = {'push --force', 'restore'}
_DANGEROUS_BACKGROUND = {'push --force'}

# Слова для кнопок-подтверждений ⛔-команд.
_CONFIRM_WORDS = {
    'push --force': 'FORCE',
    'restore': 'RESTORE',
    'reset --hard': 'RESET',
    'clean -fd': 'CLEAN',
}

# Команды под барьером тестов «до» (план, раздел 3). push-варианты
# ловим по префиксу 'push' — покрывает и 'push', и 'push --force'.
_BARRIER_COMMANDS = frozenset({'merge', 'pull', 'restore', 'stash'})
_BARRIER_PREFIXES = ('push',)


def is_barrier_command(cmd_name):
    """Команда требует барьер тестов перед подтверждением и запуском."""
    name = str(cmd_name)
    return name in _BARRIER_COMMANDS or name.startswith(_BARRIER_PREFIXES)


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
            background=(name in _READ_ONLY_BACKGROUND),
        )

    for name, hint in _CHANGING_PLANS.items():
        registry[name] = GitCommand(
            name=name,
            level=CHANGING,
            enabled=(name in _CHANGING_ENABLED),
            needs_confirm=True,
            needs_double_confirm=False,
            hint=hint,
            background=(name in _CHANGING_BACKGROUND),
            barrier=is_barrier_command(name),
        )

    for name, hint in _DANGEROUS_PLANS.items():
        registry[name] = GitCommand(
            name=name,
            level=DANGEROUS,
            enabled=(name in _DANGEROUS_ENABLED),
            needs_confirm=True,
            needs_double_confirm=True,
            hint=hint,
            confirm_word=_CONFIRM_WORDS.get(name),
            background=(name in _DANGEROUS_BACKGROUND),
            barrier=is_barrier_command(name),
        )

    return registry


def is_allowed(subcmd, registry=None):
    """Проверить, включена ли подкоманда (enabled=True).

    Используется build_argv для решения «выполнять/отказать».
    Для help (read-only список) — list_allowed (SAFE only).
    """
    if registry is None:
        registry = build_registry()
    entry = registry.get(subcmd.lower())
    return entry is not None and entry.enabled


def list_allowed(registry=None):
    """Вернуть отсортированный список read-only (SAFE) подкоманд.

    Для help-строки `git <подкоманда>`: только SAFE+enabled.
    """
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


def classify(subcmd, rest_args, registry=None):
    """Определить запись GitCommand для подкоманды и аргументов.

    Особый случай: `push` + (--force | -f | --force-with-lease) →
    возвращает запись `push --force` (⛔, confirm_word='FORCE').

    Возвращает GitCommand или None (неизвестная подкоманда).
    """
    if registry is None:
        registry = build_registry()

    sub = subcmd.lower()

    if sub == 'push':
        force_flags = {'--force', '-f', '--force-with-lease'}
        if any(a in force_flags for a in rest_args):
            return registry.get('push --force')

    return registry.get(sub)


def build_argv(subcmd, rest_args, registry=None):
    """Собрать argv для `git <subcmd> <rest_args>`.

    Возвращает (ok: bool, argv_or_message).
    - Если подкоманда checkout — сообщение о замене на switch.
    - Если подкоманда не разрешена (disabled/неизвестна) — (False, текст).
    - Если remote с недопустимыми аргументами — (False, текст).
    - Иначе — (True, ['git', subcmd, ...rest]).

    Для изменяющих/опасных проверку подтверждения выполняет вызывающий
    код (ui.console_ui.execute) через classify() + background.run_job.
    build_argv только собирает argv и валидирует whitelist.
    """
    if registry is None:
        registry = build_registry()

    sub = subcmd.lower()

    if sub == 'checkout':
        return False, (
            'Команда `git checkout` заменена на `git switch` — '
            'используйте его.'
        )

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
