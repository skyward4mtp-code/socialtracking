@echo off
setlocal
cd /d "%~dp0"
title Skyward - Cap nhat so lieu
where python >nul 2>nul
if errorlevel 1 goto no_python
python "scripts\social\manual_update.py"
set "update_result=%errorlevel%"
echo.
pause
exit /b %update_result%
:no_python
echo Khong tim thay Python. Hay cai Python va bat Add Python to PATH.
pause
exit /b 1
