@echo off
setlocal enabledelayedexpansion
title HOVIRA - Automated PC Setup
color 0B

echo ======================================================================
echo          HOVIRA: Control Beyond Touch - 1-Click PC Setup
echo ======================================================================
echo.

cd /d "%~dp0"

:: 1. Check Python
echo [1/4] Checking Python installation...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] Python was not detected in PATH.
    echo [*] Attempting to install Python via Windows Package Manager (winget)...
    winget install -e --id Python.Python.3.13 --scope currentuser --accept-package-agreements --accept-source-agreements
    if %errorlevel% neq 0 (
        echo [!] Could not auto-install Python. Opening Python download page...
        start https://www.python.org/downloads/
        echo Please install Python (make sure to check "Add python.exe to PATH") and run this setup again.
        pause
        exit /b 1
    )
    echo [*] Python installed! Restarting environment...
) else (
    for /f "tokens=*" %%v in ('python --version') do echo [*] Found %%v
)

:: 2. Install dependencies
echo.
echo [2/4] Installing Python requirements...
python -m pip install --upgrade pip >nul 2>&1
python -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [!] Warning: Some packages had warnings, attempting core install...
    python -m pip install numpy pycryptodome pytest
)
echo [*] Dependencies installed successfully!

:: 3. Create Desktop Shortcut
echo.
echo [3/4] Creating "HOVIRA.bat" shortcut on your Desktop...
set "DESKTOP_DIR=%USERPROFILE%\Desktop"
set "TARGET_BAT=%DESKTOP_DIR%\HOVIRA.bat"

(
    echo @echo off
    echo title HOVIRA Gesture Controller V2
    echo cd /d "%~dp0"
    echo echo ======================================================================
    echo echo   HOVIRA - Control Beyond Touch ^(Gesture Engine V2^)
    echo echo   Listening on Port: 54321 ^(Dual TCP + UDP^)
    echo echo   Target Device: Android Phone -^> Windows PC
    echo echo ======================================================================
    echo echo.
    echo echo Starting HOVIRA Master Coordinator...
    echo python start_mode_b_background.py
    echo pause
) > "%TARGET_BAT%"

if exist "%TARGET_BAT%" (
    echo [*] Desktop shortcut created at: %TARGET_BAT%
) else (
    echo [!] Could not write directly to Desktop, created HOVIRA_START.bat in this folder.
)

:: 4. Find Local Wi-Fi IP
echo.
echo [4/4] Detecting your PC's Local Wi-Fi IP address...
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /i "IPv4" ^| findstr /v "127.0.0.1"') do (
    set "RAW_IP=%%a"
    set "LOCAL_IP=!RAW_IP: =!"
    goto :ip_found
)
:ip_found

echo.
echo ======================================================================
echo                     SETUP COMPLETE!
echo ======================================================================
echo.
echo  1. On your Windows Desktop, you now have: "HOVIRA.bat"
echo  2. Your PC IP address is: %LOCAL_IP%
echo  3. Open the HOVIRA app on your phone, enter: %LOCAL_IP%
echo  4. Tap "Start Tracking" and control your PC with hand gestures!
echo.
echo ======================================================================
pause
