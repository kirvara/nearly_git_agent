@echo off
chcp 65001 >nul
cd /d D:\ai_workspace\projects\nearly_git_agent
echo ============================================
echo ПРОВЕРКА NEARLYGITAGENT
echo ============================================
echo.
echo --- Последние 5 коммитов ---
git log --oneline -5
echo.
echo --- Статус ---
git status
echo.
echo --- .aider.conf.yml ---
type .aider.conf.yml
echo.
echo --- Тесты (кратко) ---
python tests\run_tests.py
echo.
echo ============================================
echo Готово.
echo ============================================
pause