@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [LOI] Chua cai dat moi truong! Hay bam dup vao setup_windows.bat truoc.
    pause
    exit /b 1
)

echo ======================================================================
echo   F5-TTS TIENG VIET - SINGLE MODE (DOC TUNG CAU)
echo ======================================================================
echo Cau hinh duoc doc tu config.json. De trong cau thoai va nhan Enter de thoat.
echo.

:loop
set "TEXT_INPUT="
set /p "TEXT_INPUT=Nhap cau tieng Viet can doc: "
if "%TEXT_INPUT%"=="" goto :end

set "OUT_NAME="
set /p "OUT_NAME=Ten file .wav (Enter de tu dat ten): "

if "%OUT_NAME%"=="" (
    "venv\Scripts\python.exe" voice_client.py single "%TEXT_INPUT%"
) else (
    "venv\Scripts\python.exe" voice_client.py single "%TEXT_INPUT%" --output "%OUT_NAME%"
)
echo.
goto :loop

:end
exit /b 0
