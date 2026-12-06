"""Оркестрация потока создания коммита.

Решает, что и в каком порядке происходит при создании коммита.
UI решает, как это показать: диалоги, вывод, спиннеры — через колбэки.

Порядок шагов — принцип «дешёвое отсекает раньше дорогого»:

1. Предусловия: состояние репозитория (операция в процессе, конфликты,
   detached HEAD). Отключаемо настройкой git_status_check.
2. Сбор изменений: пусто — abort(REASON_NO_CHANGES) без прогона тестов.
   (Раньше пустая рабочая копия стоила полного прогона — см. task,
   «поднять проверку has_changes выше барьера тестов».)
3. Тестовый барьер: свежий успешный штамп — продолжение сразу;
   иначе фоновый прогон. Штамп пишет сам раннер
   (core.verify.tests_runner), оркестратор запись не дублирует.
4. Диалог выбора файлов (если включён confirm_before_commit):
   None — отмена пользователя, [] — «не выбрано ни одного файла».
   Выбранные файлы — подмножество собранных изменений.
5. Синтакс-барьер: только файлы, выбранные для коммита; при выключенном
   диалоге — все собранные изменения.
6. Коммит (фоновый поток на стороне UI; результат показывает UI).

Оркестратор ничего не знает о Tkinter: все взаимодействия — колбэки.
Возобновляемость: тестовый барьер может вызвать done(ok) как синхронно
(свежий штамп), так и позже (фоновый прогон) — поток переживает оба.
Повторный start() при активном или завершённом потоке игнорируется.
"""

from collections.abc import Callable

# Причины прерывания потока; тексты сообщений рисует UI.
REASON_PRECONDITIONS = 'preconditions'      # git-состояние не в порядке
REASON_NO_CHANGES = 'no_changes'            # нечего коммитить
REASON_TESTS_FAILED = 'tests_failed'        # барьер тестов не пропустил
REASON_USER_CANCELLED = 'user_cancelled'    # отмена в диалоге выбора файлов
REASON_NO_FILES_SELECTED = 'no_files_selected'  # пустой выбор файлов
REASON_SYNTAX_FAILED = 'syntax_failed'      # синтакс-барьер не пропустил


class CommitFlow:
    """Конечный автомат коммита: предусловия → изменения → барьер
    тестов → диалог → синтакс → коммит.

    Все шаги передаются колбэками. Синхронные возвращают результат,
    тестовый барьер — асинхронный: получает done(ok) и зовёт его
    сразу (свежий штамп) или позже (фоновый прогон).
    """

    def __init__(
        self,
        *,
        check_preconditions: Callable[[], str | None],
        collect_changes: Callable[[], list[str]],
        start_test_barrier: Callable[[Callable[[bool], None]], None],
        run_syntax_barrier: Callable[[list[str], list[str] | None], bool],
        make_commit: Callable[[list[str] | None], None],
        on_abort: Callable[[str], None],
        choose_files: Callable[[list[str]], list[str] | None] | None = None,
    ):
        self._check_preconditions = check_preconditions
        self._collect_changes = collect_changes
        self._start_test_barrier = start_test_barrier
        self._run_syntax_barrier = run_syntax_barrier
        self._make_commit = make_commit
        self._on_abort = on_abort
        self._choose_files = choose_files
        self._changes: list[str] | None = None
        self._done = False

    def start(self) -> None:
        """Запустить поток. Повторный вызов игнорируется."""
        if self._done:
            return

        reason = self._check_preconditions()
        if reason:
            self._abort(reason)
            return

        self._changes = self._collect_changes()
        if not self._changes:
            self._abort(REASON_NO_CHANGES)
            return

        self._start_test_barrier(self._on_tests_done)

    def _on_tests_done(self, ok: bool) -> None:
        """Продолжение после тестового барьера (синхронное или из воркера)."""
        if self._done:
            return

        if not ok:
            self._abort(REASON_TESTS_FAILED)
            return

        files: list[str] | None = None
        if self._choose_files is not None:
            files = self._choose_files(self._changes)
            if files is None:
                self._abort(REASON_USER_CANCELLED)
                return
            if not files:
                self._abort(REASON_NO_FILES_SELECTED)
                return

        if not self._run_syntax_barrier(self._changes, files):
            self._abort(REASON_SYNTAX_FAILED)
            return

        self._done = True
        self._make_commit(files)

    def _abort(self, reason: str) -> None:
        if self._done:
            return
        self._done = True
        self._on_abort(reason)
