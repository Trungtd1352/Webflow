@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [LOI] Chua cai dat moi truong! Hay bam dup vao setup_windows.bat truoc.
    pause
    exit /b 1
)

set "SCRIPT_FILE=%~1"
if "%SCRIPT_FILE%"=="" set "SCRIPT_FILE=script_sample.txt"

echo ======================================================================
echo   F5-TTS TIENG VIET - BATCH MODE
echo   File kich ban: %SCRIPT_FILE%
echo ======================================================================
echo.

"venv\Scripts\python.exe" voice_client.py batch "%SCRIPT_FILE%" --skip-existing
echo.
pause
exit /b %errorlevel%
