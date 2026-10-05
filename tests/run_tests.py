# -*- coding: utf-8 -*-
"""
Запуск всех тестов NearlyGitAgent.
"""

import unittest
import sys
import os

# Добавить корень проекта в sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run_all_tests():
    """Запуск всех тестов в папке tests/."""
    print('=' * 60)
    print(' ЗАПУСК ТЕСТОВ NEARLYGITAGENT')
    print('=' * 60)
    print()

    loader = unittest.TestLoader()
    suite = loader.discover(
        os.path.dirname(os.path.abspath(__file__)),
        pattern='test_*.py'
    )

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print()
    print('=' * 60)
    print(' ИТОГИ')
    print('=' * 60)
    print(f'  Всего тестов: {result.testsRun}')
    print(f'  Успешно:      {result.testsRun - len(result.failures) - len(result.errors)}')
    print(f'  Ошибок:       {len(result.errors)}')
    print(f'  Падений:      {len(result.failures)}')
    print('=' * 60)

    if result.wasSuccessful():
        print('ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО!')
        return 0
    else:
        print('ЕСТЬ ОШИБКИ! Проверьте вывод выше.')
        return 1


if __name__ == '__main__':
    sys.exit(run_all_tests())