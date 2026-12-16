# tests/test_console_commands.py

"""Тесты реестра команд консоли (core/console/commands.py)."""

import unittest

from core.console import commands, git_jobs
from core.console import help as help_mod

CANONICAL_NAMES = [
    'помощь',
    'покажи',
    'git-статус',
    'git-диф',
    'git-лог',
    'git',
    'предложи-коммит',
    'тесты',
    'открой',
    'измени',
    'запусти',
    'коммит',
    'обнови-коммит',
    'очистить',
    'выход',
]


class BuildCommandsTests(unittest.TestCase):
    """Проверки build_commands."""

    def test_all_canonical_present(self):
        """Все канонические имена в реестре."""
        reg = commands.build_commands()
        for name in CANONICAL_NAMES:
            self.assertIn(name.lower(), reg, name)

    def test_aliases_point_to_same_object(self):
        """Алиасы ссылаются на тот же объект, что каноническое имя."""
        reg = commands.build_commands()
        pairs = [
            ('git-status', 'git-статус'),
            ('git-log', 'git-лог'),
            ('git-diff', 'git-диф'),
        ]
        for alias, canonical in pairs:
            self.assertIn(alias, reg)
            self.assertIs(reg[alias], reg[canonical])

    def test_background_flag_tests(self):
        """`тесты` — background=True."""
        reg = commands.build_commands()
        self.assertTrue(reg['тесты'].background)

    def test_ui_only_flag_clear(self):
        """`очистить` — ui_only=True."""
        reg = commands.build_commands()
        self.assertTrue(reg['очистить'].ui_only)

    def test_dynamic_git_flag(self):
        """`git` — dynamic_git=True."""
        reg = commands.build_commands()
        self.assertTrue(reg['git'].dynamic_git)

    def test_dangerous_commands_require_confirm(self):
        """Необратимые: DANGEROUS + needs_confirm."""
        reg = commands.build_commands()
        for name in ['измени', 'запусти', 'коммит', 'обнови-коммит']:
            entry = reg[name]
            self.assertEqual(entry.level, commands.DANGEROUS, name)
            self.assertTrue(entry.needs_confirm, name)

    def test_changing_command_require_confirm(self):
        """`открой` — CHANGING + needs_confirm."""
        reg = commands.build_commands()
        entry = reg['открой']
        self.assertEqual(entry.level, commands.CHANGING)
        self.assertTrue(entry.needs_confirm)

    def test_safe_commands_no_confirm(self):
        """Безопасные не требуют подтверждения."""
        reg = commands.build_commands()
        for name in ['помощь', 'покажи', 'git-статус', 'тесты']:
            entry = reg[name]
            self.assertEqual(entry.level, commands.SAFE, name)
            self.assertFalse(entry.needs_confirm, name)


class GetTests(unittest.TestCase):
    """Проверки get."""

    def test_get_canonical(self):
        """Поиск по каноническому имени."""
        cmd = commands.get('помощь')
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'помощь')

    def test_get_alias(self):
        """Поиск по алиасу возвращает канонический объект."""
        cmd = commands.get('git-status')
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.name, 'git-статус')

    def test_get_case_insensitive(self):
        """Регистр не важен."""
        self.assertIsNotNone(commands.get('ПОМОЩЬ'))
        self.assertIsNotNone(commands.get('Git-Status'))

    def test_get_unknown(self):
        """Неизвестная команда -> None."""
        self.assertIsNone(commands.get('merge'))
        self.assertIsNone(commands.get(''))


class GetBySectionTests(unittest.TestCase):
    """Проверки группировки по секциям."""

    def test_sections_order(self):
        """Секции идут в порядке SECTIONS."""
        grouped = commands.get_by_section()
        names = [section for section, _ in grouped]
        self.assertEqual(names, commands.SECTIONS)

    def test_no_aliases_duplicated(self):
        """В секциях только канонические имена (алиасы не дублируются)."""
        grouped = commands.get_by_section()
        all_names = []
        for _, items in grouped:
            all_names.extend(cmd.name for cmd in items)
        for alias in ['git-status', 'git-log', 'git-diff']:
            self.assertNotIn(alias, all_names)

    def test_within_section_sorted(self):
        """Внутри секции — по имени (по кодовым точкам)."""
        grouped = commands.get_by_section()
        for _, items in grouped:
            names = [c.name for c in items]
            self.assertEqual(names, sorted(names))

    def test_git_in_safe_section(self):
        """`git` — в первой секции (Безопасные)."""
        grouped = commands.get_by_section()
        safe_section, safe_items = grouped[0]
        self.assertEqual(safe_section, commands.SECTIONS[0])
        self.assertIn('git', [c.name for c in safe_items])


class BuildHelpTextTests(unittest.TestCase):
    """Проверки генерации текста помощи."""

    def setUp(self):
        """Сгенерировать текст помощи один раз на тест."""
        self.text = help_mod.build_help_text()

    def test_starts_with_header(self):
        """Начинается с заголовка «Доступные команды:»."""
        self.assertTrue(self.text.startswith('Доступные команды:'))

    def test_all_canonical_names_present(self):
        """Все канонические имена присутствуют."""
        for name in CANONICAL_NAMES:
            self.assertIn(name, self.text, name)

    def test_aliases_in_parentheses(self):
        """Алиасы — в скобках."""
        self.assertIn('git-статус (git-status)', self.text)
        self.assertIn('git-лог (git-log)', self.text)
        self.assertIn('git-диф (git-diff)', self.text)

    def test_warning_prefix(self):
        """`открой` помечен ⚠."""
        self.assertIn('⚠ открой', self.text)

    def test_dangerous_prefix(self):
        """`измени` помечен ⛔."""
        self.assertIn('⛔ измени', self.text)
        self.assertIn('⛔ запусти', self.text)

    def test_git_dynamic_hint_has_allowed(self):
        """Строка `git` содержит разрешённые read-only подкоманды."""
        for name in git_jobs.list_allowed():
            self.assertIn(name, self.text, name)

    def test_git_dynamic_hint_mentions_fetch(self):
        """`fetch` — в «Разрешено» (SAFE + enabled)."""
        self.assertIn('Разрешено:', self.text)
        self.assertIn('fetch', self.text)

    def test_git_dynamic_hint_shows_enabled_changing(self):
        """`push`/`pull`/`stash` — в «С подтверждением»."""
        self.assertIn('С подтверждением:', self.text)
        lines = [
            ln for ln in self.text.splitlines()
            if ln.strip().startswith('С подтверждением:')
        ]
        self.assertTrue(lines)
        joined = '\n'.join(lines)
        self.assertIn('push', joined)
        self.assertIn('pull', joined)
        self.assertIn('stash', joined)
        # checkout удалён из реестра — в справке его быть не должно.
        self.assertNotIn('checkout', joined)

    def test_git_dynamic_hint_shows_enabled_dangerous(self):
        """`push --force` — в «С подтверждением словом»."""
        lines = [
            ln for ln in self.text.splitlines()
            if 'С подтверждением словом' in ln
        ]
        self.assertTrue(lines, 'нет строки «С подтверждением словом»')
        self.assertIn('push --force', lines[0])

    def test_git_dynamic_hint_shows_restore(self):
        """`restore` — в «С подтверждением словом» (шаг 12.2)."""
        lines = [
            ln for ln in self.text.splitlines()
            if 'С подтверждением словом' in ln
        ]
        self.assertTrue(lines, 'нет строки «С подтверждением словом»')
        joined = '\n'.join(lines)
        self.assertIn('restore', joined)

    def test_git_dynamic_hint_no_future_changing(self):
        """«Пока не поддерживается» отсутствует — все изменяющие включены."""
        lines = [
            ln for ln in self.text.splitlines()
            if ln.strip().startswith('Пока не поддерживается:')
        ]
        self.assertFalse(lines, 'строка «Пока не поддерживается» должна исчезнуть')

    def test_git_dynamic_hint_mentions_future_dangerous(self):
        """`reset --hard`/`clean -fd` — «Опасные (пока не поддерживается)»."""
        lines = [
            ln for ln in self.text.splitlines()
            if 'Опасные (пока не поддерживается)' in ln
        ]
        self.assertTrue(lines)
        joined = '\n'.join(lines)
        self.assertIn('reset --hard', joined)
        self.assertIn('clean -fd', joined)

    def test_background_mark(self):
        """`тесты` помечен «(фоновый запуск)»."""
        lines = [ln for ln in self.text.splitlines() if 'тесты' in ln]
        self.assertTrue(any('фоновый запуск' in ln for ln in lines))

    def test_ui_only_mark(self):
        """`очистить` помечен «(в Консоли)»."""
        lines = [ln for ln in self.text.splitlines() if 'очистить' in ln]
        self.assertTrue(any('в Консоли' in ln for ln in lines))

    def test_no_trailing_blank_line(self):
        """Нет финальной пустой строки."""
        self.assertFalse(self.text.endswith('\n'))
        self.assertFalse(self.text.endswith('\n\n'))

    def test_sections_present_in_order(self):
        """Все непустые секции присутствуют в тексте в порядке."""
        last_pos = -1
        for section in commands.SECTIONS:
            pos = self.text.find(section)
            if pos == -1:
                continue
            self.assertGreater(pos, last_pos, section)
            last_pos = pos


if __name__ == '__main__':
    unittest.main()
