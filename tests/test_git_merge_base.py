"""Тесты git_merge_base: хэш общего предка двух веток."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from core.git_ops import git_merge_base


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


class TestGitMergeBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _init_divergent_repo(Path(self._tmp.name))
        # Хэш init-коммита — он и есть ожидаемый общий предок.
        out = subprocess.run(
            ['git', 'rev-list', '--max-parents=0', 'HEAD'],
            cwd=self.repo, check=True, capture_output=True, text=True,
        )
        self.root_hash = out.stdout.strip()

    def tearDown(self):
        self._tmp.cleanup()

    def test_common_ancestor_of_diverged_branches(self):
        result = git_merge_base('master', 'feature', cwd=str(self.repo))
        self.assertEqual(result, self.root_hash)

    def test_symmetric_result(self):
        a = git_merge_base('master', 'feature', cwd=str(self.repo))
        b = git_merge_base('feature', 'master', cwd=str(self.repo))
        self.assertEqual(a, b)

    def test_branch_with_itself(self):
        out = subprocess.run(
            ['git', 'rev-parse', 'master'],
            cwd=self.repo, check=True, capture_output=True, text=True,
        )
        expected = out.stdout.strip()
        self.assertEqual(
            git_merge_base('master', 'master', cwd=str(self.repo)),
            expected,
        )

    def test_unknown_branch_returns_none(self):
        self.assertIsNone(
            git_merge_base('master', 'no-such-branch', cwd=str(self.repo))
        )

    def test_branch_point_is_master_head(self):
        """Свежая ветка без расхождения: предок равен коммиту master."""
        # Новая ветка от текущего master, без собственных коммитов:
        # merge-base обязан совпасть с HEAD master.
        _run(['git', 'branch', 'fresh'], self.repo)
        out = subprocess.run(
            ['git', 'rev-parse', 'master'],
            cwd=self.repo, check=True, capture_output=True, text=True,
        )
        expected = out.stdout.strip()
        self.assertEqual(
            git_merge_base('master', 'fresh', cwd=str(self.repo)),
            expected,
        )


if __name__ == '__main__':
    unittest.main()
