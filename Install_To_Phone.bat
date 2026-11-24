@echo off
title Install HOVIRA to Android Phone
color 0A

echo ======================================================================
echo           HOVIRA - Install Android APK (No Android Studio)
echo ======================================================================
echo.
cd /d "%~dp0"

if not exist "Hovira_Android.apk" (
    echo [!] "Hovira_Android.apk" not found in this folder!
    echo Looking for debug APK in android build folder...
    if exist "android\app\build\outputs\apk\debug\app-debug.apk" (
        copy "android\app\build\outputs\apk\debug\app-debug.apk" "Hovira_Android.apk"
    ) else (
        echo [!] Please build or place Hovira_Android.apk here first.
        pause
        exit /b 1
    )
)

echo Checking for connected Android device via ADB...
set "ADB_EXE=C:\Users\Anas\AppData\Local\Android\Sdk\platform-tools\adb.exe"
if not exist "%ADB_EXE%" (
    where adb >nul 2>&1
    if %errorlevel% equ 0 (
        set "ADB_EXE=adb"
    ) else (
        echo.
        echo [!] ADB was not found on this system.
        echo.
        echo [*] NO PROBLEM! You do NOT need a PC or Android Studio to install:
        echo     1. Simply copy "Hovira_Android.apk" from this folder to your phone
        echo        (via WhatsApp, Telegram, Google Drive, or USB cable).
        echo     2. On your phone, tap "Hovira_Android.apk" in your Files or Downloads.
        echo     3. Tap "Install" (Allow from this source if prompted).
        echo     4. Done!
        echo.
        pause
        exit /b 0
    )
)

echo [*] Using ADB: %ADB_EXE%
"%ADB_EXE%" devices
echo.
echo Installing Hovira_Android.apk to your connected phone...
"%ADB_EXE%" install -r "Hovira_Android.apk"

if %errorlevel% equ 0 (
    echo.
    echo ======================================================================
    echo [*] SUCCESS! HOVIRA has been installed on your Android phone!
    echo ======================================================================
    echo Starting HOVIRA on phone...
    "%ADB_EXE%" shell am start -n com.hovira/.ui.MainActivity
) else (
    echo.
    echo [!] ADB install failed. Make sure:
    echo     1. Your phone is connected via USB.
    echo     2. USB Debugging is turned ON in Developer Options.
    echo.
    echo Alternatively, copy "Hovira_Android.apk" directly to your phone and tap to install!
)

echo.
pause
