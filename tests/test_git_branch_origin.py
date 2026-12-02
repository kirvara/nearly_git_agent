"""Тесты git_branch_origin: точка ветвления на базовой ветке."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from core.git_ops import git_branch_origin


def _run(args, path):
    subprocess.run(args, cwd=path, check=True, capture_output=True)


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


if __name__ == '__main__':
    unittest.main()
