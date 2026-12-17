@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo Chua thay moi truong venv, dang tu dong chay setup_windows.bat...
    call "setup_windows.bat"
    if errorlevel 1 exit /b 1
)

if not exist "venv\Scripts\python.exe" (
    echo [LOI] Khong tim thay venv\Scripts\python.exe. Vui long chay setup_windows.bat truoc.
    pause
    exit /b 1
)

"venv\Scripts\python.exe" voice_gui.py
if errorlevel 1 (
    echo.
    echo [LOI] Ung dung GUI da thoat voi ma loi %errorlevel%.
    pause
)
exit /b %errorlevel%
