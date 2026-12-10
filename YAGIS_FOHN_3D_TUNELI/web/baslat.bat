@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Yagis Turleri ve Fohn Ruzgari 3B Tuneli (COG.9.3.2) baslatiliyor...
python start_server.py
if errorlevel 1 (
    echo.
    echo Python bulunamadi veya sunucu baslatilamadi. Python 3 kurulu oldugundan emin olun.
    pause
)
