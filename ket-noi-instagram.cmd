@echo off
setlocal
cd /d "%~dp0"
python -m pip install --disable-pip-version-check --target ".tmp\ig-setup-packages" -r "scripts\social\requirements-setup.txt"
if errorlevel 1 goto failed
python "scripts\social\setup_instagram.py"
if errorlevel 1 goto failed
echo.
pause
exit /b 0
:failed
echo.
echo Chua hoan tat ket noi Instagram. Bao Codex thong bao loi, khong gui cookie hay mat khau.
pause
exit /b 1
