@echo off
chcp 65001 >nul
echo ============================================
echo ЗАПУСК OLLAMA
echo ============================================
echo.
echo Проверяю, запущена ли Ollama...
curl -s http://localhost:11434/api/tags >nul 2>&1
if %errorlevel%==0 (
echo Ollama уже запущена.
echo.
ollama list
echo.
pause
exit /b 0
)
echo Ollama не отвечает. Запускаю...
echo.
echo ВНИМАНИЕ: это окно нужно оставить открытым!
echo Для выхода нажмите Ctrl+C.
echo.

:: Вызов ollama через where — защита от рекурсии
where ollama.exe >nul 2>&1
if %errorlevel%==0 (
start "" ollama.exe serve
echo Ollama запущена в отдельном окне.
echo Проверьте: curl http://localhost:11434/api/tags
echo.
pause
) else (
echo.
echo [ОШИБКА] Команда ollama.exe не найдена в PATH.
echo Установите Ollama: https://ollama.com/download
echo.
pause
exit /b 1
)