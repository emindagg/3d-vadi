@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Canak Vadi ve Sicaklik Terselmesi 3B Laboratuvari baslatiliyor...
where python >nul 2>nul
if %errorlevel%==0 (
    python start_server.py
    goto :eof
)
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 start_server.py
    goto :eof
)
echo Python bulunamadi; Vite onizleme sunucusu deneniyor...
call npm run preview -- --open
