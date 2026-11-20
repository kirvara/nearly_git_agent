@echo off
chcp 65001 >nul
cd /d D:\ai_workspace\projects\nearly_git_agent
python tools\check_style.py
pause