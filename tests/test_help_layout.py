"""Тесты раскладки справки: каждый класс закрывает подтверждённый баг."""
import unittest

from core.help_layout import (
    Segment,
    cell_segments,
    chars_for_width,
    list_prefix,
    parse_blocks,
    parse_table,
    should_rerender,
    table_widths,
    wrap_segments,
)


def plain(lines):
    return [''.join(s.text for s in ln) for ln in lines]

class TestBug1_InlineLinks(unittest.TestCase):
    def test_link_stays_inline(self):
        lines = wrap_segments('См. [файлы](files.md) для подробностей.', 80)
        self.assertEqual(len(lines), 1)
        self.assertEqual(plain(lines)[0], 'См. файлы для подробностей.')
        self.assertTrue(any(s.target == 'files.md' for s in lines[0]))

    def test_punctuation_glued(self):
        lines = wrap_segments('см. [Опасные команды](x.md).', 80)
        self.assertEqual(plain(lines)[0], 'см. Опасные команды.')


class TestBug2_BulletPrefix(unittest.TestCase):
    def test_bullet_starting_with_link_keeps_prefix(self):
        lines = wrap_segments('[Файлы](files.md)', 80,
                              prefix='  \u2022  ', indent='     ')
        self.assertTrue(plain(lines)[0].startswith('  \u2022  '))
        self.assertTrue(any(s.target == 'files.md' for s in lines[0]))


class TestBug6_BlockJoining(unittest.TestCase):
    def test_paragraph_joined(self):
        b = parse_blocks(['Эти команды только читают информацию. Проект не меняют,',
                          'их можно выполнять свободно в любой момент.'])
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0].kind, 'paragraph')
        self.assertIn('не меняют, их можно', b[0].text)

    def test_bullet_continuation_joined(self):
        b = parse_blocks(['- Команды с подтверждением —',
                          '  см. [Изменяющие команды](console_changing.md).'])
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0].kind, 'bullet')
        self.assertIn('[Изменяющие команды]', b[0].text)

    def test_link_only_lines_merge(self):
        self.assertEqual(len(parse_blocks(['[выход](a.md)', '[очистить](b.md)'])), 1)

    def test_source_truncation(self):
        self.assertEqual(len(parse_blocks(['# З', 'текст', '# Источник', 'скрыто'])), 2)


class TestBug4_Headings(unittest.TestCase):
    def test_h3(self):
        self.assertEqual(parse_blocks(['### Подраздел'])[0].kind, 'h3')


class TestNumbered(unittest.TestCase):
    def test_kind_and_code_stripped(self):
        b = parse_blocks(['1. `git-статус` — узнать, что изменено.'])
        self.assertEqual(b[0].kind, 'numbered')
        self.assertEqual(b[0].number, '1')
        self.assertNotIn('`', b[0].text)

    def test_prefix_alignment(self):
        p, ind = list_prefix(parse_blocks(['1. x'])[0])
        self.assertEqual(len(p), len(ind))


class TestBug5_WrapContract(unittest.TestCase):
    def test_no_newlines_inside_lines(self):
        for ln in wrap_segments('Привет мир ещё текст', 10):
            self.assertTrue(all('\n' not in s.text for s in ln))

    def test_hanging_indent(self):
        lines = wrap_segments('довольно длинный текст пункта списка переносится',
                              20, prefix='  \u2022  ', indent='     ')
        self.assertGreater(len(lines), 1)
        self.assertTrue(plain(lines)[1].startswith('     '))


class TestBug3_Width(unittest.TestCase):
    def test_chars_for_width(self):
        self.assertEqual(chars_for_width(884, 8), 108)
        self.assertEqual(chars_for_width(1, 8), 80)
        self.assertEqual(chars_for_width(100, 8), 40)

    def test_first_configure_rerenders(self):
        self.assertTrue(should_rerender(0, 880))
        self.assertFalse(should_rerender(880, 885))
        self.assertTrue(should_rerender(880, 900))


class TestTable(unittest.TestCase):
    def test_separator_skipped(self):
        self.assertEqual(parse_table(['| a | b |', '|---|---|', '| 1 | 2 |']),
                         [['a', 'b'], ['1', '2']])

    def test_widths_visual(self):
        self.assertEqual(table_widths(parse_table(['| [метка](x.md) | zz |'])), [5, 2])

    def test_index_compact_fits(self):
        rows = [
            ['Раздел', 'О чём', 'Когда заглядывать'],
            ['[Вкладка Консоль](c.md)',
             'Git-команды и уровни опасности', 'Чем команды отличаются'],
            ['[Безопасные команды (SAFE)](s.md)',
             'Только чтение, ничего не меняют',
             'Сомневаешься в безопасности'],
            ['[Меняющие команды (CHANGING)](g.md)',
             'Меняют копию/репозиторий; диалог Да/Нет',
             'Перед коммитом, пушем, сбросом'],
            ['[Необратимые команды (DANGEROUS)](d.md)',
             'Разрушают историю; слово-подтверждение',
             'Перед force-push, reset --hard'],
        ]

        w = table_widths(rows)
        self.assertLessEqual(sum(w) + 2 * (len(w) - 1), 108)

    def test_cell_segments(self):
        self.assertEqual(cell_segments('см. [x](y.md) ок')[1], Segment('x', 'y.md'))


FENCE = '`' * 3  # ограждение кода, чтобы не вставлять бэктики в докстринги


class TestCodeBlocks(unittest.TestCase):
    """Ограждения кода — требование читалки: команды в планах не должны
    переноситься по ширине и терять дословность."""

    def test_fence_is_separate_block(self):
        b = parse_blocks([FENCE, 'line1', 'line2', FENCE, 'Следующий абзац.'])
        self.assertEqual(len(b), 2)
        self.assertEqual(b[0].kind, 'code')
        self.assertEqual(b[1].kind, 'paragraph')

    def test_content_preserved_verbatim(self):
        b = parse_blocks([FENCE, '  git switch -c feature/md-reader', FENCE])
        self.assertEqual(b[0].text, '  git switch -c feature/md-reader')

    def test_no_wrap_needed_contract(self):
        b = parse_blocks([FENCE, 'x = 1', FENCE])
        self.assertNotIn('`', b[0].text)

    def test_code_lines_not_parsed_as_links(self):
        b = parse_blocks([FENCE, 'config = "[x](y.md)"', FENCE])
        # код рендерится в дословном режиме — так его вызовет и UI
        for text in (b[0].text, b[0].text + '\nвторая строка'):
            lines = wrap_segments(text, 80, verbatim=True)
            targets = [s.target for ln in lines for s in ln]
            self.assertTrue(all(x is None for x in targets),
                            f'ссылка внутри кода: {targets}')
        self.assertEqual(plain(wrap_segments(b[0].text, 80, verbatim=True))[0],
                         'config = "[x](y.md)"')

    def test_verbatim_single_line_without_newline(self):
        # однострочный код без перевода строки тоже должен быть дословным
        lines = wrap_segments('git switch -c feature/md-reader', 20, verbatim=True)
        self.assertEqual(len(lines), 1)
        self.assertEqual(plain(lines)[0], 'git switch -c feature/md-reader')


class TestInlineFormat(unittest.TestCase):
    """Baseline inline-разметки для читалки."""

    def test_inline_code_stripped(self):
        b = parse_blocks(['1. `git-статус` — узнать.'])
        self.assertNotIn('`', b[0].text)

    def test_bold_markers_stripped(self):
        b = parse_blocks(['Это **жирный** текст.'])
        self.assertEqual(b[0].kind, 'paragraph')
        self.assertEqual(b[0].text, 'Это жирный текст.')


if __name__ == '__main__':
    unittest.main()