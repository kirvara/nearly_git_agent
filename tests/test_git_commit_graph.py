"""Тесты get_commit_graph: структура графа коммитов."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from core.git_ops import get_commit_graph


def _run(args, path):
    subprocess.run(args, cwd=path, check=True, capture_output=True)


def _commit_file(path, name, content, message):
    (path / name).write_text(content, encoding='utf-8')
    _run(['git', 'add', '.'], path)
    _run(['git', 'commit', '-m', message], path)


def _new_repo(path, with_commit=True):
    path.mkdir(parents=True)
    _run(['git', 'init', '-b', 'master', str(path)], path)
    _run(['git', 'config', 'user.name', 'Test User'], path)
    _run(['git', 'config', 'user.email', 'test@example.com'], path)
    if with_commit:
        _commit_file(path, 'init.txt', 'init', 'feat(core): начальная точка')
    return path


class TestGetCommitGraph(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _new_repo(Path(self._tmp.name) / 'repo')

    def tearDown(self):
        self._tmp.cleanup()

    def test_single_commit(self):
        graph = get_commit_graph(cwd=str(self.repo))
        self.assertEqual(len(graph['commits']), 1)
        self.assertEqual(graph['commits'][0]['parents'], [])
        self.assertEqual(graph['current'], 'master')

    def test_parent_link(self):
        _commit_file(self.repo, 'a.txt', '1', 'feat(git): первое')
        _run(['git', 'switch', '-c', 'feat'], self.repo)
        _commit_file(self.repo, 'b.txt', '2', 'feat(git): на ветке')
        graph = get_commit_graph(cwd=str(self.repo))
        by_subject = {c['subject']: c for c in graph['commits']}
        self.assertEqual(
            by_subject['feat(git): на ветке']['parents'],
            [by_subject['feat(git): первое']['hash']],
        )

    def test_branch_labels_on_tips(self):
        _run(['git', 'switch', '-c', 'feat'], self.repo)
        _commit_file(self.repo, 'b.txt', '2', 'feat(git): на ветке')
        graph = get_commit_graph(cwd=str(self.repo))
        by_subject = {c['subject']: c for c in graph['commits']}
        self.assertEqual(
            by_subject['feat(git): на ветке']['branches'], ['feat']
        )
        self.assertEqual(
            by_subject['feat(core): начальная точка']['branches'],
            ['master'],
        )

    def test_current_marker_via_head(self):
        _commit_file(self.repo, 'a.txt', '1', 'feat(git): первое')
        graph = get_commit_graph(cwd=str(self.repo))
        by_subject = {c['subject']: c for c in graph['commits']}
        self.assertEqual(
            by_subject['feat(git): первое']['branches'], ['master']
        )
        self.assertEqual(graph['current'], 'master')

    def test_empty_repo(self):
        empty = _new_repo(Path(self._tmp.name) / 'empty', with_commit=False)
        graph = get_commit_graph(cwd=str(empty))
        self.assertEqual(graph['commits'], [])
        self.assertEqual(graph['branches'], [])

    def test_max_commits(self):
        _commit_file(self.repo, 'a.txt', '1', 'feat: первое')
        _commit_file(self.repo, 'b.txt', '2', 'feat: второе')
        _commit_file(self.repo, 'c.txt', '3', 'feat: третье')
        graph = get_commit_graph(cwd=str(self.repo), max_commits=2)
        self.assertEqual(len(graph['commits']), 2)

    def test_not_a_repo(self):
        with tempfile.TemporaryDirectory() as plain:
            graph = get_commit_graph(cwd=plain)
        self.assertEqual(graph, {
            'commits': [], 'current': None, 'branches': [],
        })


if __name__ == '__main__':
    unittest.main()
