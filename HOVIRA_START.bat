@echo off
setlocal enabledelayedexpansion
title HOVIRA Precision Gesture Controller
color 0B
cd /d "%~dp0"

echo ======================================================================
echo   HOVIRA - Control Beyond Touch (Precision Workspace Engine)
echo   Listening on Port: 54321 (Dual TCP + UDP)
echo   Target Device: Vivo T4x 5G -^> Windows PC
echo ======================================================================
echo.

:: 1. Clear any zombie process holding port 54321
for /f "tokens=5" %%p in ('netstat -a -n -o ^| findstr :54321') do (
    if not "%%p"=="0" (
        taskkill /PID %%p /F >nul 2>&1
    )
)

:: 2. If phone is connected via USB, enable ultra-low-latency 0ms reverse tunnel
set "ADB_EXE=C:\Users\Anas\AppData\Local\Android\Sdk\platform-tools\adb.exe"
if exist "%ADB_EXE%" (
    "%ADB_EXE%" reverse tcp:54321 tcp:54321 >nul 2>&1
    if !errorlevel! equ 0 (
        echo [*] USB Tunnel Connected! On phone app, you can use: 127.0.0.1
    )
)

:: 3. Find PC Local Wi-Fi IP
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /i "IPv4" ^| findstr /v "127.0.0.1"') do (
    set "RAW_IP=%%a"
    set "LOCAL_IP=!RAW_IP: =!"
    goto :ip_found
)
:ip_found
if defined LOCAL_IP (
    echo [*] Wi-Fi IP Detected: !LOCAL_IP! (Enter this on your phone if using Wi-Fi)
)
echo.
echo ======================================================================
echo Starting HOVIRA Master Coordinator...
echo ======================================================================
echo.

"C:\Users\Anas\AppData\Local\Programs\Python\Python313\python.exe" start_mode_b_background.py
pause
