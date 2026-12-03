"""Тесты get_commits_in_branch: коммиты ветки и разбор по CC."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from core.git_ops import get_commits_in_branch, parse_commit_subject


def _run(args, path):
    subprocess.run(args, cwd=path, check=True, capture_output=True)


def _commit_file(path, name, content, message):
    (path / name).write_text(content, encoding='utf-8')
    _run(['git', 'add', '.'], path)
    _run(['git', 'commit', '-m', message], path)


def _new_repo(path):
    path.mkdir(parents=True)
    _run(['git', 'init', '-b', 'master', str(path)], path)
    _run(['git', 'config', 'user.name', 'Test User'], path)
    _run(['git', 'config', 'user.email', 'test@example.com'], path)
    _commit_file(path, 'init.txt', 'init', 'feat(core): начальная точка')
    return path


class TestParseCommitSubject(unittest.TestCase):
    def test_full_form(self):
        self.assertEqual(
            parse_commit_subject('feat(core): добавить фичу'),
            ('feat', 'core'),
        )

    def test_without_scope(self):
        self.assertEqual(parse_commit_subject('fix: мелочь'), ('fix', None))

    def test_unknown_type_is_none(self):
        self.assertEqual(
            parse_commit_subject('unknown(x): что-то'), (None, None)
        )

    def test_plain_message_is_none(self):
        self.assertEqual(parse_commit_subject('просто текст'), (None, None))

    def test_empty_is_none(self):
        self.assertEqual(parse_commit_subject(''), (None, None))


class TestGetCommitsInBranch(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _new_repo(Path(self._tmp.name) / 'repo')

    def tearDown(self):
        self._tmp.cleanup()

    def test_lists_only_branch_commits(self):
        _run(['git', 'switch', '-c', 'feat'], self.repo)
        _commit_file(self.repo, 'a.txt', '1', 'feat(git): первое')
        _commit_file(self.repo, 'b.txt', '2', 'правка без префикса')
        commits = get_commits_in_branch('feat', cwd=str(self.repo))
        subjects = [c['subject'] for c in commits]
        self.assertEqual(
            subjects, ['правка без префикса', 'feat(git): первое']
        )

    def test_type_scope_parsing(self):
        _run(['git', 'switch', '-c', 'feat'], self.repo)
        _commit_file(self.repo, 'a.txt', '1', 'feat(git): первое')
        _commit_file(self.repo, 'b.txt', '2', 'правка без префикса')
        commits = get_commits_in_branch('feat', cwd=str(self.repo))
        by_subject = {c['subject']: c for c in commits}
        self.assertEqual(by_subject['feat(git): первое']['type'], 'feat')
        self.assertEqual(by_subject['feat(git): первое']['scope'], 'git')
        self.assertIsNone(by_subject['правка без префикса']['type'])
        self.assertIsNone(by_subject['правка без префикса']['scope'])

    def test_missing_branch_is_empty(self):
        self.assertEqual(
            get_commits_in_branch('no-such', cwd=str(self.repo)), []
        )

    def test_master_has_no_extra_commits(self):
        self.assertEqual(
            get_commits_in_branch('master', cwd=str(self.repo)), []
        )


if __name__ == '__main__':
    unittest.main()
