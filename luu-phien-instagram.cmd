@echo off
setlocal
cd /d "%~dp0"
python -m pip install --disable-pip-version-check --target ".tmp\ig-setup-packages" "PyNaCl>=1.5,<2"
if errorlevel 1 goto failed
python "scripts\social\save_instagram_session.py"
if errorlevel 1 goto failed
exit /b 0
:failed
echo Chua mo duoc cong cu luu phien Instagram. Bao Codex loi nay, khong gui cookie.
pause
exit /b 1
