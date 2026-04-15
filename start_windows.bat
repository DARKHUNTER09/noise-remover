@echo off
title ClearWave - AI Noise Remover

echo.
echo  ================================================
echo    ClearWave - AI Background Noise Remover
echo  ================================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  ERROR: Python not found.
    echo  Please install Python 3.8+ from https://python.org
    pause
    exit /b 1
)

:: Check ffmpeg (optional)
ffmpeg -version >nul 2>&1
if errorlevel 1 (
    echo  NOTE: ffmpeg not found. Only WAV files will be supported.
    echo  Install ffmpeg from https://ffmpeg.org for MP3/OGG/FLAC support.
    echo.
)

:: Install deps if needed
echo  Checking dependencies...
pip install -r requirements.txt -q

:: Make folders
if not exist uploads mkdir uploads
if not exist outputs mkdir outputs

echo.
echo  Starting server at http://localhost:5000
echo  Press Ctrl+C to stop.
echo.

start "" http://localhost:5000
python app.py
pause
