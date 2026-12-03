"""Тесты git_branch_origin и get_branch_origin: родительские ветки."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from core.git_ops import get_branch_origin, git_branch_origin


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


def _init_divergent_repo(path):
    """Репозиторий: init-коммит в master, feature от него и расхождение."""
    _run(['git', 'init', '-b', 'master', str(path)], path)
    (path / 'base.txt').write_text('base', encoding='utf-8')
    _run(['git', 'add', '.'], path)
    _run(['git', 'commit', '-m', 'init'], path)
    _run(['git', 'branch', 'feature'], path)
    # Расходятся: в master и в feature по собственному коммиту.
    (path / 'master.txt').write_text('m', encoding='utf-8')
    _run(['git', 'add', '.'], path)
    _run(['git', 'commit', '-m', 'master work'], path)
    _run(['git', 'switch', 'feature'], path)
    (path / 'feature.txt').write_text('f', encoding='utf-8')
    _run(['git', 'add', '.'], path)
    _run(['git', 'commit', '-m', 'feature work'], path)
    _run(['git', 'switch', 'master'], path)
    return path


class TestGitBranchOrigin(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _init_divergent_repo(Path(self._tmp.name))
        out = subprocess.run(
            ['git', 'rev-list', '--max-parents=0', 'HEAD'],
            cwd=self.repo, check=True, capture_output=True, text=True,
        )
        self.root_hash = out.stdout.strip()

    def tearDown(self):
        self._tmp.cleanup()

    def test_origin_of_diverged_branch(self):
        _run(['git', 'switch', 'feature'], self.repo)
        origin = git_branch_origin(cwd=str(self.repo))
        self.assertEqual(origin, {'base': 'master', 'hash': self.root_hash})

    def test_on_base_branch_returns_none(self):
        # Текущая — master, других кандидатов в списке нет.
        self.assertIsNone(git_branch_origin(cwd=str(self.repo)))

    def test_custom_candidates(self):
        origin = git_branch_origin(
            candidates=('feature',), cwd=str(self.repo)
        )
        self.assertEqual(origin, {'base': 'feature', 'hash': self.root_hash})

    def test_non_repo_returns_none(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertIsNone(git_branch_origin(cwd=empty))


class TestGetBranchOrigin(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _new_repo(Path(self._tmp.name) / 'repo')

    def tearDown(self):
        self._tmp.cleanup()

    def test_branch_from_master(self):
        # Ветка без расхождения: родитель — та, от которой ответвились.
        _run(['git', 'branch', 'feat/a'], self.repo)
        _run(['git', 'switch', 'feat/a'], self.repo)
        _commit(self.repo, 'a work')
        self.assertEqual(
            get_branch_origin('feat/a', cwd=str(self.repo)), 'master'
        )

    def test_parent_chain(self):
        # Цепочка master -> feat/parent -> feat/child:
        # родитель child — именно parent, а не master.
        _run(['git', 'switch', '-c', 'feat/parent'], self.repo)
        _commit(self.repo, 'parent work')
        _run(['git', 'switch', '-c', 'feat/child'], self.repo)
        _commit(self.repo, 'child work')
        self.assertEqual(
            get_branch_origin('feat/child', cwd=str(self.repo)),
            'feat/parent',
        )
    def test_base_branch_gets_fallback(self):
        # Текущая — master, feat ушёл в сторону: feat не предок,
        # поэтому родитель не определяется и срабатывает fallback.
        _run(['git', 'branch', 'feat'], self.repo)
        _run(['git', 'switch', 'feat'], self.repo)
        _commit(self.repo, 'feat work')
        _run(['git', 'switch', 'master'], self.repo)
        _commit(self.repo, 'master work')
        self.assertEqual(
            get_branch_origin('master', cwd=str(self.repo)), 'master'
        )


    def test_fallback_when_no_candidates(self):
        # Единственная ветка main: кандидатов нет — срабатывает fallback.
        other = _new_repo(Path(self._tmp.name) / 'main_only', default='main')
        self.assertEqual(get_branch_origin('main', cwd=str(other)), 'master')

    def test_unknown_branch_returns_none(self):
        self.assertIsNone(
            get_branch_origin('no-such-branch', cwd=str(self.repo))
        )


if __name__ == '__main__':
    unittest.main()