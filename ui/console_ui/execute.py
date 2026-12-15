# ui/console_ui/execute.py

"""Выполнение команд консоли: разбор, подтверждение, вызов ядра.

Единая точка диспетчеризации ввода из gui.console_input:
- помощь — из core.console.help (реестр команд, не рукописный текст);
- git <подкоманда> — через core.console.git_jobs.classify/build_argv:
  read-only (status/log/diff/...) — синхронно, как раньше в agent.cmd_git;
  background=True (fetch/push/pull/push --force) — фоново через
  background.run_job, с подтверждением (⚠/⛔) или без (fetch);
  needs_confirm=True, background=False (restore, checkout, stash, switch,
  merge) — через background.run_job синхронно (с диалогом, без спиннера);
- тесты — фоновый запуск через ui.console_ui.background.run_job;
- очистить — clipboard.clear_output;
- остальное — gui.agent.execute (команды агента).

Барьер тестов: опасные команды (merge, pull, restore, stash, push)
перед подтверждением и запуском проходят прогон тестов
(см. ui.git.test_barrier и _run_git_background).

Политика переключения веток: при незакоммиченных изменениях switch и
checkout блокируются без диалога подтверждения (строже, чем поведение
самого git). Слияние merge — с той же политикой: чистое дерево
обязательно. Служебные файлы NGA (nga.lock, settings.json и др.)
при проверке не считаются изменениями пользователя — см.
core.git_state.dirty_status (единый источник с диалогом веток).
Восстановление файлов — команда restore.

После merge и pull при неуспехе проверяются конфликты слияния
и выводится отчёт со списком файлов и подсказкой по разрешению
(через on_done у background.run_job).

Предупреждение о перезапуске: после merge, pull и switch, если
операция затронула файлы самой программы (ui/, core/, main.py),
в консоль выводится напоминание перезапустить NGA — работающее
приложение живёт по коду, загруженному при запуске.

Поведение вывода:
- console_clear_before_show для `покажи`;
- запись `> команда`;
- on_closing, если агент завершился.
"""

import sys
import tkinter as tk

from core import git_ops
from core.console import git_jobs
from core.console import help as help_mod
from core.git_state import dirty_status
from ui.console_ui import background, clipboard
from ui.git import test_barrier

# Обучающие тексты подтверждений для изменяющих git-команд.
_GIT_CONFIRM_MESSAGES = {
    'push': (
        'Локальные коммиты будут отправлены в удалённый репозиторий.\n\n'
        'Убедитесь, что вы в нужной ветке и отправляете только то, '
        'что нужно.'
    ),
    'pull': (
        'Будут забраны и слиты изменения из удалённого репозитория.\n\n'
        'Возможны merge-конфликты — их придётся разрешать вручную.'
    ),
    'checkout': (
        'Произойдёт переключение ветки или восстановление файлов.\n\n'
        'Убедитесь, что вы переключаетесь на нужную ветку.'
    ),
    'switch': (
        'Произойдёт переключение ветки.\n\n'
        'Убедитесь, что вы переключаетесь на нужную ветку.'
    ),
    'stash': (
        'Текущие незакоммиченные изменения будут спрятаны в стэш.\n\n'
        'Рабочая копия станет чистой. Вернуть изменения можно '
        'командой `git stash pop`.'
    ),
    'restore': (
        'Изменения в указанных файлах будут отменены.\n\n'
        'Несохранённые правки исчезнут. Отменить это нельзя — '
        'только переписать файлы заново или вернуть из резервной копии.'
    ),
    'merge': (
        'Ветка будет слита в текущую.\n\n'
        'Возможны merge-конфликты — их придётся разрешать вручную.'
    ),
    'push --force': (
        'Принудительная отправка перезапишет удалённую ветку.\n\n'
        'Другие пользователи потеряют свои коммиты.'
    ),
}

_GIT_CONFIRM_WARNINGS = {
    'restore': (
        'ВНИМАНИЕ: необратимая отмена изменений в файлах. '
        'Отменить нельзя.'
    ),
    'push --force': (
        'ВНИМАНИЕ: перезапись удалённой ветки. '
        'Отменить нельзя без reflog.'
    ),
}

# Подсказки для кодов конфликтных состояний (git status --porcelain).
_MERGE_CONFLICT_HINTS = {
    'DD': 'удалён у обоих',
    'AU': 'добавлен нами',
    'UA': 'добавлен у них',
    'UD': 'изменён нами, удалён у них',
    'DU': 'удалён нами, изменён у них',
    'AA': 'добавлен у обоих',
    'UU': 'изменён у обоих',
}


def _append(gui, text):
    """Дописать текст в console_output."""
    gui.console_output.config(state=tk.NORMAL)
    gui.console_output.insert(tk.END, text)
    gui.console_output.see(tk.END)
    gui.console_output.config(state=tk.DISABLED)


def _clear(gui):
    """Очистить вывод."""
    clipboard.clear_output(gui)


def _run_tests(gui, arg):
    """Фоновая команда `тесты`."""
    project_root = getattr(gui, 'project_root', None)
    if project_root is None:
        _append(gui, 'ОШИБКА: project_root не задан\n\n')
        return

    argv = [
        sys.executable, '-m', 'unittest',
        'discover', '-s', 'tests', '-t', '.',
    ]
    background.run_job(
        gui,
        argv=argv,
        cwd=project_root,
        title='Тесты',
    )

def _run_launch(gui, rest):
    """Фоновая команда `запусти <программа> [аргументы...]`.

    Раньше уходила в gui.agent.execute (синхронно, capture_output,
    таймаут 30 сек) и замораживала UI на всё время процесса.
    Теперь идёт через background.run_job: UI жив, вывод построчно,
    таймаута нет — длинные задания возможны.

    Разбор аргументов: пробелы разделяют, двойные кавычки склеивают
    токен (пути с пробелами). Обратные слэши Windows не экранируются.
    """
    argv = _split_argv(rest)
    if not argv:
        _append(gui, 'Использование: запусти <программа> [аргументы...]\n\n')
        return

    title = 'запусти ' + argv[0]

    def on_done(rc):
        if rc == -1:
            return  # ОШИБКА ЗАПУСКА уже напечатана строками процесса.

    background.run_job(
        gui,
        argv=argv,
        title=title,
        on_done=on_done,
    )


def _split_argv(text):
    """Разбить строку на argv: пробелы — разделители, кавычки — вместе.

    Простой разбор без shlex: shlex в posix-режиме съедает обратные
    слэши в путях Windows (C:\\Users), а без posix оставляет кавычки
    в токенах. Поддержан один случай: двойные кавычки вокруг токена.
    """
    tokens = []
    buf = []
    in_quotes = False
    for ch in text:
        if ch == '"':
            in_quotes = not in_quotes
            continue
        if ch in ' \t' and not in_quotes:
            if buf:
                tokens.append(''.join(buf))
                buf = []
            continue
        buf.append(ch)
    if buf:
        tokens.append(''.join(buf))
    return tokens


def _run_git_readonly(gui, git_args):
    """Синхронный read-only git (status/log/diff/...)."""
    result = git_ops.run_git_args(
        git_args, cwd=getattr(gui, 'project_root', None)
    )
    if result['success']:
        out = (result['stdout'] or '').strip()
        _append(gui, (out if out else '(пусто)') + '\n\n')
    else:
        _append(gui, 'Ошибка: ' + (result['stderr'] or '') + '\n\n')


def _report_merge_conflicts(gui, rc):
    """После merge/pull: при неуспехе вывести список конфликтов.

    Вызывается как on_done из run_job (UI-поток). rc == 0 — конфликта
    не было. Если слияние упало без конфликтов (например, грязное
    дерево прошло мимо проверок) — отчёт не выводится, stderr уже
    показан строками процесса.
    """
    if rc == 0:
        return
    result = git_ops.get_conflict_files(
        cwd=getattr(gui, 'project_root', None),
    )
    conflicts = result.get('conflicts', [])
    if not conflicts:
        return

    lines = ['КОНФЛИКТЫ СЛИЯНИЯ — разрешите вручную:\n']
    for item in conflicts:
        hint = _MERGE_CONFLICT_HINTS.get(item['code'], item['code'])
        lines.append(f"  {item['path']}  ({hint})\n")
    lines.append(
        '\nОткройте файлы в Редакторе, разрешите маркеры '
        '<<<<<<< / ======= / >>>>>>>,\n'
        'затем завершите слияние командой `коммит <сообщение>` '
        '(добавит файлы и создаст merge-коммит).\n\n'
    )
    _append(gui, ''.join(lines))


def _run_git_background(gui, cmd, git_args):
    """Барьер тестов, затем подтверждение и запуск git-команды.

    Для команд из списка барьера (merge, pull, restore, stash, push)
    при включённой настройке `tests_before_dangerous` команда идёт
    только после успешного прогона тестов или валидного кэша
    (снимок дерева совпал). Провал тестов отменяет команду: отчёт —
    во вкладке Git, сообщение — в консоль. Отдельного обхода нет:
    выполнить команду без тестов можно, только сняв настройку
    барьера в настройках (с диалогом подтверждения).

    Прогон стоит ДО диалога ⚠/⛔: пользователь не подтверждает
    команду, которая всё равно не выполнится.
    """
    if cmd.barrier:

        def proceed():
            _start_git_job(gui, cmd, git_args)

        def blocked():
            _append(
                gui,
                f'Команда `git {cmd.name}` не выполнена: '
                'тесты не пройдены. Отчёт — во вкладке Git.\n\n',
            )

        test_barrier.ensure_tests(
            gui,
            enabled=bool(
                gui.settings_data.get('tests_before_dangerous', True)
            ),
            command_name=cmd.name,
            on_ready=proceed,
            on_blocked=blocked,
            fail_message=f'ТЕСТЫ УПАЛИ. Команда `git {cmd.name}` отменена.',
        )
        return

    _start_git_job(gui, cmd, git_args)


def _start_git_job(gui, cmd, git_args):
    """Запуск git-команды: подтверждение (если нужно) и выполнение.

    Сюда попадаем только ПОСЛЕ барьера тестов (см. _run_git_background)
    или если команда вне барьера (fetch, switch, checkout).

    Фоновый git (fetch/push/pull/push --force) с подтверждением.
    Также используется для restore, checkout, stash, switch и merge
    (background=False, но needs_confirm=True): диалог ⚠/⛔, затем
    синхронный запуск через jobs.run_process.

    Проверка незакоммиченных изменений для switch/checkout/merge
    выполняется раньше, в _run_git: при грязной рабочей копии сюда
    попадать не должны.
    """
    title = f'git {cmd.name}'

    confirm = None
    confirm_word = None
    if cmd.needs_confirm:
        if cmd.confirm_word:
            confirm_word = cmd.confirm_word
        else:
            confirm = cmd.name

    message = _GIT_CONFIRM_MESSAGES.get(cmd.name)
    warning = _GIT_CONFIRM_WARNINGS.get(cmd.name)

    cwd = getattr(gui, 'project_root', None)

    # Предупреждение о перезапуске: merge/pull/switch могут менять
    # файлы самой программы. Фиксируем HEAD до операции; после —
    # сравниваем и при затронутых исходниках предупреждаем.
    on_done = None
    if cmd.name in ('merge', 'pull', 'switch'):
        old_head = git_ops.git_head_hash(cwd=cwd)

        def on_done(rc):
            """Вызывается из run_job по завершении merge/pull/switch."""
            _report_merge_conflicts(gui, rc)
            if rc != 0:
                return
            new_head = git_ops.git_head_hash(cwd=cwd)
            if not old_head or not new_head or new_head == old_head:
                return
            files = git_ops.changed_files_between(old_head, new_head, cwd=cwd)
            if git_ops.touches_program_sources(files):
                _append(gui, (
                    'Изменены файлы самой программы '
                    '(ui/, core/, main.py).\n'
                    'Перезапустите NGA, чтобы изменения вступили в силу.\n\n'
                ))

    background.run_job(
        gui,
        argv=git_args,
        cwd=cwd,
        title=title,
        confirm=confirm,
        confirm_word=confirm_word,
        confirm_title=title,
        confirm_message=message,
        confirm_warning=warning,
        on_done=on_done,
    )

def _merge_origin_hint(cwd):
    """Подсказка родительской ветки для `git merge` без аргумента.

    Определяет, от какой ветки ответвилась текущая, и возвращает
    текст подсказки. None — если текущую ветку или родителя
    определить не удалось либо родитель совпадает с текущей.
    """
    current = git_ops.git_current_branch(cwd=cwd)
    if not current:
        return None
    origin = git_ops.get_branch_origin(current, cwd=cwd)
    if not origin or origin == current:
        return None
    return (
        'Подсказка: ветка ответвилась от `{origin}` — '
        'слить можно командой `git merge {origin}`.\n\n'
    ).format(origin=origin)


def _run_git_merge(gui, cmd, argv):
    """Команда merge: предпроверки, предпросмотр, подтверждение.

    Строже, чем сам git: при незакоммиченных изменениях слияние
    блокируется без диалога (как switch/checkout).
    """
    cwd = getattr(gui, 'project_root', None)
    rest = argv[2:] if len(argv) > 2 else []
    if len(rest) != 1:
        _append(gui, 'Использование: git merge <ветка>\n\n')
        hint = _merge_origin_hint(cwd)
        if hint:
            _append(gui, hint)
        return
    target = rest[0]

    # 1. Чистое рабочее дерево (служебные файлы NGA не в счёт).
    # dirty_status возвращает None при ошибке git status —
    # fail closed: без проверки дерево чистым не считается.
    dirty = dirty_status(cwd=cwd)
    if dirty is None:
        _append(gui, 'ОШИБКА: не удалось получить git status.\n\n')
        return
    if dirty:
        _append(gui, (
            'ОТКАЗАНО: есть незакоммиченные изменения — '
            'слияние заблокировано.\n\n'
            f'{dirty}\n\n'
            'Сначала закоммитьте изменения (`коммит <текст>`) '
            'или спрячьте их (`git stash`).\n\n'
        ))
        return

    # 2. Целевая ветка существует?
    if not git_ops.branch_exists(target, cwd=cwd):
        branches_res = git_ops.get_local_branches(cwd=cwd)
        names = ', '.join(branches_res.get('branches', [])) or '(нет)'
        _append(gui, (
            f'ОШИБКА: ветка `{target}` не найдена.\n\n'
            f'Локальные ветки: {names}\n\n'
        ))
        return

    # 3. Уже слита?
    if git_ops.is_already_merged(target, cwd=cwd):
        _append(gui, (
            f'Ветка `{target}` уже входит в текущую — '
            'сливать нечего.\n\n'
        ))
        return

    # 4. Предпросмотр: текущая ветка и затронутые файлы.
    cur_name = git_ops.git_current_branch(cwd=cwd) or '?'
    files_res = git_ops.get_merge_files(target, cwd=cwd)
    files = files_res.get('files', [])
    shown = ', '.join(files[:10])
    if len(files) > 10:
        shown += f' … и ещё {len(files) - 10}'
    if not files:
        shown = '(файлы определить не удалось)'
    _append(gui, (
        f'Слияние `{target}` в `{cur_name}`.\n'
        f'Файлов затронуто: {len(files)}\n'
        f'{shown}\n\n'
    ))

    # 5. Подтверждение и запуск (--no-edit добавляем сами).
    _run_git_background(
        gui, cmd, ['git', 'merge', '--no-edit', target],
    )


def _run_git_graph(gui):
    """Команда `git граф`: ASCII-граф коммитов всех веток.

    Read-only: структура строится через get_commit_graph,
    рендер — чистая render_graph_ascii (без git).
    """
    cwd = getattr(gui, 'project_root', None)
    graph = git_ops.get_commit_graph(cwd=cwd)
    if not graph['commits']:
        _append(gui, (
            'Граф пуст: коммитов нет '
            '(репозиторий пуст или недоступен).\n\n'
        ))
        return

    branches = graph.get('branches') or []
    current = graph.get('current')
    header = 'Ветки: ' + (', '.join(branches) or '(нет)')
    if current:
        header = f'Текущая ветка: {current}. ' + header
    _append(gui, header + '\n\n')
    _append(gui, git_ops.render_graph_ascii(graph) + '\n\n')


def _run_git(gui, argument):
    """Разобрать `git <подкоманда> [аргументы]` и выполнить."""
    if not argument:
        _append(gui, 'Использование: git <подкоманда> [аргументы]\n\n')
        return

    parts = argument.split(maxsplit=1)
    subcmd = parts[0].lower()
    rest = parts[1].split() if len(parts) > 1 else []

    # Визуализация: `git граф` — ASCII-граф ветвления (read-only).
    if subcmd in ('граф', 'graph'):
        _run_git_graph(gui)
        return

    cmd = git_jobs.classify(subcmd, rest)

    # Валидация через build_argv (whitelist, remote -v).
    ok, argv_or_msg = git_jobs.build_argv(subcmd, rest)
    if not ok:
        _append(gui, argv_or_msg + '\n\n')
        return

    # Политика проекта: при незакоммиченных изменениях переключение
    # ветки (switch/checkout) заблокировано без диалога подтверждения —
    # строже, чем поведение самого git. Служебные файлы NGA не в счёт
    # (dirty_status). Восстановление файлов — restore.
    if cmd is not None and cmd.name in ('switch', 'checkout'):
        dirty = dirty_status(cwd=getattr(gui, 'project_root', None))
        if dirty is None:
            _append(gui, 'ОШИБКА: не удалось получить git status.\n\n')
            return
        if dirty:
            _append(gui, (
                'ОТКАЗАНО: есть незакоммиченные изменения — '
                'переключение ветки заблокировано.\n\n'
                f'{dirty}\n\n'
                'Сначала закоммитьте изменения (`коммит <текст>`) '
                'или спрячьте их (`git stash`).\n\n'
            ))
            return

    # merge: предпроверки и предпросмотр перед подтверждением.
    if cmd is not None and cmd.name == 'merge':
        _run_git_merge(gui, cmd, argv_or_msg)
        return

    # Любая команда с подтверждением (⚠/⛔) идёт через run_job —
    # даже если синхронная (restore, checkout, stash, switch).
    # Без подтверждения не выполняется.
    if cmd is not None and (cmd.background or cmd.needs_confirm):
        _run_git_background(gui, cmd, argv_or_msg)
        return

    # Сюда попадают только read-only (needs_confirm=False, background=False)
    # и неизвестные подкоманды (cmd is None) — их отсекает build_argv.
    git_args = argv_or_msg[1:]
    _run_git_readonly(gui, git_args)


def _run_help(gui):
    """Вывести помощь из реестра (не рукописный текст)."""
    text = help_mod.build_help_text()
    _append(gui, text + '\n\n')


def execute_console_command(gui):
    """Выполнить команду в консоли (из gui.console_input)."""
    command = gui.console_input.get().strip()
    if not command:
        return

    gui.console_input.delete(0, tk.END)

    parts = command.split(maxsplit=1)
    cmd_name = parts[0].lower()
    cmd_arg = parts[1] if len(parts) > 1 else ''

    # UI-only команды.
    if cmd_name == 'очистить':
        _clear(gui)
        return

    # Помощь — из реестра.
    if cmd_name == 'помощь':
        _append(gui, f'> {command}\n')
        _run_help(gui)
        return

    # Тесты — фоново.
    if cmd_name == 'тесты':
        _append(gui, f'> {command}\n')
        _run_tests(gui, cmd_arg)
        return

    # git <подкоманда> — через git_jobs.
    if cmd_name == 'git':
        _append(gui, f'> {command}\n')
        _run_git(gui, cmd_arg)
        return

    # запусти — фоново (не через агента: тот выполняет синхронно).
    if cmd_name == 'запусти':
        _append(gui, f'> {command}\n')
        _run_launch(gui, cmd_arg)
        return

    # Остальное — как раньше, через агента.
    is_show = (cmd_name == 'покажи')
    clear_before_show = bool(
        gui.settings_data.get('console_clear_before_show', True)
    )

    if is_show and clear_before_show:
        _clear(gui)

    if not is_show or not clear_before_show:
        _append(gui, f'> {command}\n')

    try:
        result = gui.agent.execute(command)
        _append(gui, f'{result}\n\n')
    except Exception as e:
        _append(gui, f'ОШИБКА: {e}\n\n')

    if is_show:
        gui.console_output.mark_set(tk.INSERT, '1.0')
        gui.console_output.see('1.0')
        gui.console_output.yview_moveto(0)

    if not gui.agent.running:
        gui.on_closing()