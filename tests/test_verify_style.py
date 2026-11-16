# -*- coding: utf-8 -*-
"""Тесты L4: проверка стиля (core/verify/style.py)."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.verify.base import LEVEL_ERROR, LEVEL_WARNING
from core.verify.style import check_style


def _write(root, rel, text):
    """Записать файл байтово (UTF-8)."""
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'wb') as f:
        f.write(text.encode('utf-8'))


class TestCheckStyle(unittest.TestCase):
    """Проверка правил check_style."""

    def setUp(self):
        """Временный корень."""
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        """Удалить корень."""
        shutil.rmtree(self.root, ignore_errors=True)

    def test_happy_path(self):
        """Чистый файл — без ошибок."""
        _write(self.root, 'core/a.py', '"""Модуль."""\n\ndef f():\n    """Функция."""\n    return 1\n')
        r = check_style(self.root)
        self.assertTrue(r.ok)
        self.assertEqual(r.count_by_level()[LEVEL_ERROR], 0)

    def test_tab_error(self):
        """Таб в отступе — error."""
        _write(self.root, 'core/a.py', 'def f():\n\treturn 1\n')
        r = check_style(self.root)
        self.assertTrue(any(i.code == 'STYLE_TAB' and i.level == LEVEL_ERROR for i in r.issues))

    def test_emoji_in_comment_error(self):
        """Эмодзи в комментарии — error (ломает CP866-вывод)."""
        _write(self.root, 'core/a.py', 'x = 1  # \U0001F600\n')
        r = check_style(self.root)
        self.assertTrue(any(i.code == 'STYLE_EMOJI' and i.level == LEVEL_ERROR for i in r.issues))

    def test_long_line_warning(self):
        """Длинная строка — warning."""
        _write(self.root, 'core/a.py', 'x = ' + '"a"' * 60 + '\n')
        r = check_style(self.root)
        self.assertTrue(any(i.code == 'STYLE_LONG_LINE' for i in r.issues))

    def test_func_name_warning(self):
        """Функция не snake_case — warning."""
        _write(self.root, 'core/a.py', 'def BadName():\n    """x."""\n    pass\n')
        r = check_style(self.root)
        self.assertTrue(any(i.code == 'STYLE_NAME_FUNC' for i in r.issues))

    def test_class_name_warning(self):
        """Класс не PascalCase — warning."""
        _write(self.root, 'core/a.py', 'class bad_class:\n    """x."""\n    pass\n')
        r = check_style(self.root)
        self.assertTrue(any(i.code == 'STYLE_NAME_CLASS' for i in r.issues))

    def test_no_docstring_warning(self):
        """Нет docstring у публичной функции — warning."""
        _write(self.root, 'core/a.py', 'def f():\n    return 1\n')
        r = check_style(self.root)
        self.assertTrue(any(i.code == 'STYLE_NO_DOCSTRING' for i in r.issues))

    def test_doc_not_russian(self):
        """Docstring без русского — warning."""
        _write(self.root, 'core/a.py', 'def f():\n    """English only."""\n    pass\n')
        r = check_style(self.root)
        self.assertTrue(any(i.code == 'STYLE_DOC_RU' for i in r.issues))

    def test_hard_path_warning(self):
        """Хардкод абсолютного пути — warning."""
        _write(self.root, 'core/a.py', 'p = "C:\\\\work\\\\x.txt"\n')
        r = check_style(self.root)
        self.assertTrue(any(i.code == 'STYLE_HARD_PATH' for i in r.issues))

    def test_scope_limits(self):
        """scope ограничивает набор файлов."""
        _write(self.root, 'core/good.py', 'def f():\n    """Ф."""\n    return 1\n')
        _write(self.root, 'core/bad.py', 'def BadName():\n    pass\n')
        r = check_style(self.root, scope=['core/good.py'])
        self.assertTrue(r.ok)


if __name__ == '__main__':
    unittest.main()