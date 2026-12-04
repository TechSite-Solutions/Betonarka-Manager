@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3 -X utf8 launcher.py
if errorlevel 1 (
    python -X utf8 launcher.py
)
pause