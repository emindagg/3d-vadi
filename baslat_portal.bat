@echo off
chcp 65001 >nul
cd /d "%~dp0"
python serve_portal.py 8080
pause
