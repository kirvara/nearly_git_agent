"""Тесты render_graph_ascii: рендер структуры графа."""

import unittest

from core.git_ops import render_graph_ascii


def _graph(commits, current=None):
    return {'commits': commits, 'current': current, 'branches': []}


def _c(hash_, parents, subject, branches=None):
    return {
        'hash': hash_,
        'parents': parents,
        'subject': subject,
        'branches': branches or [],
    }


class TestRenderGraphAscii(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(render_graph_ascii(_graph([])), '')

    def test_single_commit(self):
        out = render_graph_ascii(
            _graph([_c('h1', [], 'первый')]), current='master'
        )
        self.assertEqual(out, '* первый')

    def test_branch_second_lane(self):
        commits = [
            _c('h3', ['h1'], 'feat: на ветке', ['feat']),
            _c('h2', ['h1'], 'feat: на master', ['master']),
            _c('h1', [], 'root'),
        ]
        out = render_graph_ascii(_graph(commits), current='feat')
        self.assertEqual(
            out,
            '* feat: на ветке [feat *]\n'
            '| * feat: на master [master]\n'
            '* root',
        )

    def test_merge_two_parents(self):
        commits = [
            _c('h4', ['h2', 'h3'], 'merge', ['master']),
            _c('h3', ['h1'], 'feat: сторона', ['feat']),
            _c('h2', ['h1'], 'feat: мастер', []),
            _c('h1', [], 'root'),
        ]
        out = render_graph_ascii(_graph(commits), current='master')
        self.assertEqual(
            out,
            '* merge [master *]\n'
            '| * feat: сторона [feat]\n'
            '* | feat: мастер\n'
            '* root',
        )

    def test_common_ancestor_once(self):
        # h1 — родитель обеих ветвей: встречается в графе один раз.
        commits = [
            _c('h2', ['h1'], 'feat: а', ['feat']),
            _c('h3', ['h1'], 'feat: б', []),
            _c('h1', [], 'root'),
        ]
        out = render_graph_ascii(_graph(commits))
        self.assertEqual(out.count('root'), 1)

    def test_branch_label_star_only_for_current(self):
        commits = [_c('h1', [], 'первый', ['master', 'dev'])]
        out = render_graph_ascii(_graph(commits), current='master')
        self.assertTrue(out.endswith('[master *, dev]'))


if __name__ == '__main__':
    unittest.main()