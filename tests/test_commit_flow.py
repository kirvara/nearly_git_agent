"""Тесты оркестратора коммита: порядок шагов и прерывания."""

import unittest

from core.commit_flow import (
    CommitFlow,
    REASON_NO_CHANGES,
    REASON_NO_FILES_SELECTED,
    REASON_PRECONDITIONS,
    REASON_SYNTAX_FAILED,
    REASON_TESTS_FAILED,
    REASON_USER_CANCELLED,
)


class TestCommitFlow(unittest.TestCase):
    """Порядок шагов потока коммита (фейковые колбэки-счётчики)."""

    def setUp(self):
        self.calls = []

    # --- фабрика потока ---

    def make_flow(self, *, changes=('a.py',), barrier='sync_ok',
                  files='ALL', syntax_ok=True, choose_files_on=True):
        """Собрать CommitFlow с фейковыми колбэками.

        barrier: 'sync_ok' — done(True) синхронно (свежий штамп),
                 'sync_fail' — done(False) синхронно,
                 'async_ok' — done(True) позже (фоновый прогон).
        files:   'ALL' — choose_files не передаётся (диалог выключен),
                 'ok' — выбран один файл, 'none' — отмена (None),
                 'empty' — пустой выбор ([]).
        """
        flow = CommitFlow(
            check_preconditions=lambda: self.calls.append('pre') or None,
            collect_changes=lambda: self.calls.append('collect') or list(changes),
            start_test_barrier=self.make_barrier(barrier),
            run_syntax_barrier=lambda ch, fs: self.calls.append('syntax')
                or syntax_ok,
            make_commit=lambda fs: self.calls.append('commit')
                or self.calls.append('commit_files=' + repr(fs)),
            on_abort=lambda r: self.calls.append('abort:' + r),
            choose_files=(self.make_dialog(files)
                          if choose_files_on else None),
        )
        return flow

    def make_barrier(self, barrier):
        def start(done):
            self.calls.append('barrier_start')
            if barrier == 'sync_ok':
                self.calls.append('barrier_ok')
                done(True)
            elif barrier == 'sync_fail':
                self.calls.append('barrier_fail')
                done(False)
            else:  # async_ok
                self._pending_done = done
        return start

    def make_dialog(self, files):
        def choose(changes):
            self.calls.append('dialog')
            if files == 'ok':
                return ['a.py']
            if files == 'none':
                return None
            if files == 'ALL':
                return list(changes)  # выбор «всё»
            return []  # 'empty'
        return choose

    def finish_async(self):
        self._pending_done(True)

    # --- порядок и прерывания ---

    def test_empty_changes_skips_barrier(self):
        """Пустая рабочая копия — отбор брака ДО тестового барьера."""
        flow = self.make_flow(changes=[])
        flow.start()
        self.assertEqual(self.calls, [
            'pre', 'collect', 'abort:' + REASON_NO_CHANGES,
        ])

    def test_preconditions_fail_skips_everything(self):
        def check_preconditions():
            self.calls.append('pre')
            return REASON_PRECONDITIONS  # git-состояние не в порядке

        flow = self.make_flow()
        flow._check_preconditions = check_preconditions
        flow.start()
        self.assertEqual(self.calls, [
            'pre', 'abort:' + REASON_PRECONDITIONS,
        ])

    def test_sync_barrier_ok_commits(self):
        """Свежий штамп: done(True) синхронно — поток идёт до конца."""
        flow = self.make_flow()
        flow.start()
        self.assertEqual(self.calls, [
            'pre', 'collect', 'barrier_start', 'barrier_ok',
            'dialog', 'syntax', 'commit', "commit_files=['a.py']",
        ])

    def test_sync_barrier_fail_aborts(self):
        flow = self.make_flow(barrier='sync_fail')
        flow.start()
        self.assertEqual(self.calls, [
            'pre', 'collect', 'barrier_start', 'barrier_fail',
            'abort:' + REASON_TESTS_FAILED,
        ])

    def test_async_barrier_ok_commits(self):
        """Фоновый прогон: продолжение приходит позже."""
        flow = self.make_flow(barrier='async_ok')
        flow.start()
        self.assertEqual(self.calls, [
            'pre', 'collect', 'barrier_start',
        ])
        self.finish_async()
        self.assertEqual(self.calls[-4:],
                         ['dialog', 'syntax', 'commit',
                          "commit_files=['a.py']"])

    def test_dialog_cancelled(self):
        flow = self.make_flow(files='none')
        flow.start()
        self.assertEqual(self.calls, [
            'pre', 'collect', 'barrier_start', 'barrier_ok',
            'dialog', 'abort:' + REASON_USER_CANCELLED,
        ])

    def test_dialog_empty_selection(self):
        flow = self.make_flow(files='empty')
        flow.start()
        self.assertEqual(self.calls, [
            'pre', 'collect', 'barrier_start', 'barrier_ok',
            'dialog', 'abort:' + REASON_NO_FILES_SELECTED,
        ])

    def test_syntax_fail_aborts(self):
        flow = self.make_flow(syntax_ok=False)
        flow.start()
        self.assertEqual(self.calls, [
            'pre', 'collect', 'barrier_start', 'barrier_ok',
            'dialog', 'syntax', 'abort:' + REASON_SYNTAX_FAILED,
        ])

    def test_dialog_disabled_commits_all(self):
        """Диалог выключен: files=None (git add -A), барьер по всем."""
        flow = self.make_flow(choose_files_on=False)
        flow.start()
        self.assertEqual(self.calls, [
            'pre', 'collect', 'barrier_start', 'barrier_ok',
            'syntax', 'commit', 'commit_files=None',
        ])

    def test_no_after_commit(self):
        """После коммита поток закрыт: повторные вызовы игнорируются."""
        flow = self.make_flow()
        flow.start()
        self.calls.clear()
        flow.start()
        self.assertEqual(self.calls, [])


if __name__ == '__main__':
    unittest.main()
