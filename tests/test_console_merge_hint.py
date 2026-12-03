"""Тесты подсказки родительской ветки для git merge."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from ui.console_ui.execute import _merge_origin_hint


def _run(args, path):
    subprocess.run(args, cwd=path, check=True, capture_output=True)


def _commit(path, message):
    (path / 'file.txt').write_text(message, encoding='utf-8')
    _run(['git', 'add', '.'], path)
    _run(['git', 'commit', '-m', message], path)


def _new_repo(path, default='master'):
    path.mkdir(parents=True)
    _run(['git', 'init', '-b', default, str(path)], path)
    _run(['git', 'config', 'user.name', 'Test User'], path)
    _run(['git', 'config', 'user.email', 'test@example.com'], path)
    _commit(path, 'init')
    return path


class TestMergeOriginHint(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _new_repo(Path(self._tmp.name) / 'repo')

    def tearDown(self):
        self._tmp.cleanup()

    def test_hint_names_parent(self):
        # feat ответвилась от master: подсказка называет master.
        _run(['git', 'switch', '-c', 'feat'], self.repo)
        _commit(self.repo, 'feat work')
        hint = _merge_origin_hint(cwd=str(self.repo))
        self.assertIsNotNone(hint)
        self.assertIn('git merge master', hint)

    def test_no_hint_on_base_branch(self):
        # Текущая — master, feat ушла в сторону: подсказки нет.
        _run(['git', 'branch', 'feat'], self.repo)
        _run(['git', 'switch', 'feat'], self.repo)
        _commit(self.repo, 'feat work')
        _run(['git', 'switch', 'master'], self.repo)
        _commit(self.repo, 'master work')
        self.assertIsNone(_merge_origin_hint(cwd=str(self.repo)))

    def test_no_hint_outside_repo(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertIsNone(_merge_origin_hint(cwd=empty))


if __name__ == '__main__':
    unittest.main()
