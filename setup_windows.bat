@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ======================================================================
echo   CAI DAT MOI TRUONG WINDOWS - F5-TTS VOICE CLONING CLIENT
echo ======================================================================
echo.

set "PY_CMD="
python --version >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
    goto :found_python
)

py -3 --version >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=py -3"
    goto :found_python
)

echo [LOI] Khong tim thay Python tren may Windows cua ban!
echo Vui long tai Python 3.10+ tai: https://www.python.org/downloads/
echo Luu y: Khi cai dat hay tich chon "Add Python to PATH" roi chay lai file nay.
echo.
pause
exit /b 1

:found_python
echo [1/4] Dang su dung Python: %PY_CMD%
if not exist "venv\Scripts\python.exe" (
    echo [2/4] Dang tao moi truong ao venv...
    %PY_CMD% -m venv venv
    if errorlevel 1 (
        echo [LOI] Khong the tao venv.
        pause
        exit /b 1
    )
) else (
    echo [2/4] Da co san thu muc venv.
)

echo [3/4] Dang cap nhat pip va cai dat thu vien (gradio_client)...
"venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 (
    echo [CANH BAO] Khong cap nhat duoc pip, tiep tuc cai thu vien...
)
"venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [LOI] Cai dat thu vien that bai. Hay kiem tra ket noi mang.
    pause
    exit /b 1
)

echo [4/4] Dang chuan bi thu muc samples va output_audio...
if not exist "samples" mkdir "samples"
if not exist "output_audio" mkdir "output_audio"

echo.
echo ======================================================================
echo   CAI DAT THANH CONG!
echo   - Hay dat file giong mau vao: samples\adam_sample.wav
echo   - Bam dup vao run_gui.bat de mo giao dien va dan link Colab.
echo ======================================================================
echo.
pause
exit /b 0
