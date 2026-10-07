@echo off
chcp 65001 >nul
cd /d D:\ai_workspace\projects\nearly_git_agent
title NearlyGitAgent — Консоль

echo ============================================
echo  ЗАПУСК NEARLYGITAGENT (КОНСОЛЬ)
echo ============================================
echo.

echo Проверяю Ollama...
curl -s http://localhost:11434/api/tags >nul 2>&1
if not %errorlevel%==0 (
    echo.
    echo [ОШИБКА] Ollama не запущена!
    echo.
    echo Запустите Ollama в отдельном окне:
    echo   start_ollama.bat
    echo.
    pause
    exit /b 1
)
echo Ollama доступна.
echo.

echo Запускаю консоль...
python main.py
pause