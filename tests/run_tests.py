# -*- coding: utf-8 -*-
"""
Универсальный запуск тестов (NGA или текущего проекта).
"""

import unittest
import sys
import os

# Принудительно utf-8 для stdout
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')


def run_all_tests():
    # 1. Определяем, где мы находимся
    current_dir = os.getcwd()
    nga_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    is_nga = os.path.abspath(current_dir) == os.path.abspath(nga_root)
    
    if is_nga:
        # Мы в NGA — запускаем его тесты
        test_dir = os.path.dirname(os.path.abspath(__file__))
        top_dir = nga_root
        project_name = "NEARLYGITAGENT"
    else:
        # Мы в другом проекте (например, eng_rus_trainer)
        test_dir = os.path.join(current_dir, 'tests')
        top_dir = current_dir
        project_name = os.path.basename(current_dir).upper()
        
        # Если папки tests нет, пробуем запустить тесты из корня
        if not os.path.isdir(test_dir):
            test_dir = current_dir

    # Добавляем корень текущего проекта в sys.path
    if top_dir not in sys.path:
        sys.path.insert(0, top_dir)

    print('=' * 60)
    print(f' ЗАПУСК ТЕСТОВ {project_name}')
    print(f' Директория: {test_dir}')
    print('=' * 60)
    print()

    loader = unittest.TestLoader()
    suite = loader.discover(
        test_dir,
        pattern='test_*.py',
        top_level_dir=top_dir,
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