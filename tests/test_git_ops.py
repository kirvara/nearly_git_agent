"""
Тесты для модуля core.git_ops.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.git_ops import (
    amend_commit_message,
    changed_files_between,
    detect_scope,
    get_last_commit_message,
    git_commit,
    has_commits,
    touches_program_sources,
)


class TestGitOps(unittest.TestCase):
    """Тесты git-операций."""

    def setUp(self):
        """Создать временный git-репозиторий."""
        self.temp_dir = tempfile.mkdtemp(prefix='nga_git_test_')
        # Инициализировать git
        subprocess.run(
            ['git', 'init'],
            cwd=self.temp_dir,
            capture_output=True
        )
        subprocess.run(
            ['git', 'config', 'user.name', 'test'],
            cwd=self.temp_dir,
            capture_output=True
        )
        subprocess.run(
            ['git', 'config', 'user.email', 'test@test'],
            cwd=self.temp_dir,
            capture_output=True
        )

    def tearDown(self):
        """Удалить временный репозиторий."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _make_commit(self, message='test commit', content='test'):
        """Создать коммит в тестовом репозитории."""
        # Создать файл (содержимое можно варьировать между коммитами)
        test_file = os.path.join(self.temp_dir, 'test.txt')
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write(content)
        # git add
        subprocess.run(['git', 'add', 'test.txt'], cwd=self.temp_dir, capture_output=True)
        # git commit
        subprocess.run(
            ['git', 'commit', '-m', message],
            cwd=self.temp_dir,
            capture_output=True
        )

    def test_has_commits_empty_repo(self):
        """Пустой репозиторий — коммитов нет."""
        self.assertFalse(has_commits(cwd=self.temp_dir))

    def test_has_commits_with_commit(self):
        """После коммита has_commits возвращает True."""
        self._make_commit()
        self.assertTrue(has_commits(cwd=self.temp_dir))

    def test_get_last_commit_message_empty(self):
        """Пустой репозиторий — сообщение None."""
        self.assertIsNone(get_last_commit_message(cwd=self.temp_dir))

    def test_get_last_commit_message_exists(self):
        """После коммита сообщение возвращается."""
        self._make_commit('feat: test message')
        msg = get_last_commit_message(cwd=self.temp_dir)
        self.assertIsNotNone(msg)
        self.assertIn('test message', msg)

    def test_amend_commit_message(self):
        """Изменение сообщения последнего коммита."""
        self._make_commit('old message')
        result = amend_commit_message('new message', cwd=self.temp_dir)
        self.assertTrue(result['success'])
        msg = get_last_commit_message(cwd=self.temp_dir)
        self.assertIn('new message', msg)
        self.assertNotIn('old message', msg)

    def test_amend_empty_repo(self):
        """Amend в пустом репозитории возвращает ошибку."""
        result = amend_commit_message('new message', cwd=self.temp_dir)
        self.assertFalse(result['success'])
        self.assertIn('Нет коммитов', result['stderr'])

    def test_git_commit_creates_commit(self):
        """git_commit создаёт коммит с заголовком."""
        # Создать файл и добавить его (git add -A внутри git_commit)
        test_file = os.path.join(self.temp_dir, 'new.txt')
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write('data')

        result = git_commit('feat: new commit', cwd=self.temp_dir)
        self.assertTrue(result['success'])
        msg = get_last_commit_message(cwd=self.temp_dir)
        self.assertIn('feat: new commit', msg)

    def test_git_commit_with_body(self):
        """git_commit с телом — тело сохраняется."""
        test_file = os.path.join(self.temp_dir, 'new.txt')
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write('data')

        result = git_commit('feat: with body', body='Развёрнутое описание.', cwd=self.temp_dir)
        self.assertTrue(result['success'])
        msg = get_last_commit_message(cwd=self.temp_dir)
        self.assertIn('feat: with body', msg)
        self.assertIn('Развёрнутое описание', msg)

    def test_git_commit_empty_repo_nothing_to_commit(self):
        """git_commit без изменений — ошибка (нечего коммитить)."""
        # В пустом репозитории без изменений git_commit не создаст коммит
        result = git_commit('feat: empty', cwd=self.temp_dir)
        self.assertFalse(result['success'])

    def test_git_commit_selected_files(self):
        """git_commit с files — коммитит только указанные файлы."""
        # Создаём два файла
        file1 = os.path.join(self.temp_dir, 'one.txt')
        file2 = os.path.join(self.temp_dir, 'two.txt')
        with open(file1, 'w', encoding='utf-8') as f:
            f.write('one')
        with open(file2, 'w', encoding='utf-8') as f:
            f.write('two')

        # Коммитим только первый
        result = git_commit('feat: only one', files=['one.txt'], cwd=self.temp_dir)
        self.assertTrue(result['success'])

        # Проверяем, что закоммичен только one.txt
        proc = subprocess.run(
            ['git', 'show', '--name-only', '--pretty=format:'],
            cwd=self.temp_dir, capture_output=True, text=True, encoding='utf-8'
        )
        committed_files = [line for line in proc.stdout.splitlines() if line.strip()]
        self.assertIn('one.txt', committed_files)
        self.assertNotIn('two.txt', committed_files)

        # two.txt остался незакоммиченным
        proc2 = subprocess.run(
            ['git', 'status', '--porcelain'],
            cwd=self.temp_dir, capture_output=True, text=True, encoding='utf-8'
        )
        self.assertIn('two.txt', proc2.stdout)

    def test_git_commit_empty_files_list(self):
        """git_commit с пустым списком files — ошибка."""
        result = git_commit('feat: empty', files=[], cwd=self.temp_dir)
        self.assertFalse(result['success'])
        self.assertIn('пуст', result['stderr'].lower())

    def test_git_commit_multiple_files(self):
        """git_commit с несколькими файлами — все попадают в коммит."""
        for name in ('a.txt', 'b.txt', 'c.txt'):
            path = os.path.join(self.temp_dir, name)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(name)

        result = git_commit('feat: three', files=['a.txt', 'b.txt', 'c.txt'], cwd=self.temp_dir)
        self.assertTrue(result['success'])

        proc = subprocess.run(
            ['git', 'show', '--name-only', '--pretty=format:'],
            cwd=self.temp_dir, capture_output=True, text=True, encoding='utf-8'
        )
        for name in ('a.txt', 'b.txt', 'c.txt'):
            self.assertIn(name, proc.stdout)

    def test_git_commit_none_keeps_add_all(self):
        """git_commit без files (None) — работает как раньше (git add -A)."""
        file1 = os.path.join(self.temp_dir, 'x.txt')
        file2 = os.path.join(self.temp_dir, 'y.txt')
        with open(file1, 'w', encoding='utf-8') as f:
            f.write('x')
        with open(file2, 'w', encoding='utf-8') as f:
            f.write('y')

        result = git_commit('feat: both', cwd=self.temp_dir)
        self.assertTrue(result['success'])

        proc = subprocess.run(
            ['git', 'show', '--name-only', '--pretty=format:'],
            cwd=self.temp_dir, capture_output=True, text=True, encoding='utf-8'
        )
        self.assertIn('x.txt', proc.stdout)
        self.assertIn('y.txt', proc.stdout)

    def test_detect_scope_ui(self):
        """detect_scope: изменение в ui/ → 'gui'."""
        ui_dir = os.path.join(self.temp_dir, 'ui')
        os.makedirs(ui_dir, exist_ok=True)
        with open(os.path.join(ui_dir, 'gui.py'), 'w', encoding='utf-8') as f:
            f.write('x')

        scope = detect_scope(cwd=self.temp_dir)
        self.assertEqual(scope, 'gui')

    def test_detect_scope_git_ops_package(self):
        """detect_scope: изменение в core/git_ops/ → 'git'.

        core/ делаем частично отслеживаемой (коммит-заглушка): если
        каталог целиком неотслеживаемый, git status сворачивает его
        в одну строку `?? core/` — и правило core/git_ops/ не видит
        вложенный путь.
        """
        core_dir = os.path.join(self.temp_dir, 'core')
        os.makedirs(core_dir, exist_ok=True)
        with open(os.path.join(core_dir, 'placeholder.txt'), 'w',
                  encoding='utf-8') as f:
            f.write('x')
        subprocess.run(
            ['git', 'add', 'core/placeholder.txt'],
            cwd=self.temp_dir, capture_output=True
        )
        subprocess.run(
            ['git', 'commit', '-m', 'core placeholder'],
            cwd=self.temp_dir, capture_output=True
        )

        ops_dir = os.path.join(self.temp_dir, 'core', 'git_ops')
        os.makedirs(ops_dir, exist_ok=True)
        with open(os.path.join(ops_dir, 'x.py'), 'w', encoding='utf-8') as f:
            f.write('x')

        scope = detect_scope(cwd=self.temp_dir)
        self.assertEqual(scope, 'git')

    def test_detect_scope_tests(self):
        """detect_scope: изменение в tests/ → 'tests'."""
        tests_dir = os.path.join(self.temp_dir, 'tests')
        os.makedirs(tests_dir, exist_ok=True)
        with open(os.path.join(tests_dir, 'test_x.py'), 'w', encoding='utf-8') as f:
            f.write('x')

        scope = detect_scope(cwd=self.temp_dir)
        self.assertEqual(scope, 'tests')

    def test_detect_scope_bat(self):
        """detect_scope: изменение *.bat → 'bat'."""
        with open(os.path.join(self.temp_dir, 'run.bat'), 'w', encoding='utf-8') as f:
            f.write('echo')

        scope = detect_scope(cwd=self.temp_dir)
        self.assertEqual(scope, 'bat')

    def test_detect_scope_empty(self):
        """detect_scope: нет изменений — пустая строка."""
        # Пустой репозиторий, ничего не менялось
        scope = detect_scope(cwd=self.temp_dir)
        self.assertEqual(scope, '')

    def test_changed_files_between(self):
        """Между двумя ревизиями возвращается список изменённых файлов."""
        # Содержимое между коммитами должно отличаться, иначе diff пуст
        self._make_commit('base')
        self._make_commit('second', content='changed')
        files = changed_files_between('HEAD~1', 'HEAD', cwd=self.temp_dir)
        self.assertIn('test.txt', files)

    def test_changed_files_between_same_rev(self):
        """Одинаковые ревизии — пустой список."""
        self._make_commit('base')
        self.assertEqual(
            changed_files_between('HEAD', 'HEAD', cwd=self.temp_dir), [])

    def test_changed_files_between_bad_rev(self):
        """Несуществующая ревизия — пустой список (тихая ошибка)."""
        self._make_commit('base')
        self.assertEqual(
            changed_files_between('no_such_rev', 'HEAD', cwd=self.temp_dir),
            [])

    def test_touches_program_sources(self):
        """ui/, core/, main.py — True; остальное — False."""
        self.assertTrue(touches_program_sources(['ui/gui.py']))
        self.assertTrue(touches_program_sources(['core/agent.py']))
        self.assertTrue(touches_program_sources(['main.py']))
        self.assertFalse(touches_program_sources(['docs/help/x.md']))
        self.assertFalse(touches_program_sources(['tests/test_x.py']))
        self.assertFalse(touches_program_sources([]))

    def test_touches_program_sources_not_prefix(self):
        """ui_extra/ — не исходник: префикс сравнивается с разделителем."""
        self.assertFalse(touches_program_sources(['ui_extra/file.py']))


if __name__ == '__main__':
    unittest.main()
