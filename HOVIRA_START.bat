@echo off
title HOVIRA Gesture Controller V2
cd /d "%~dp0"
echo ======================================================================
echo   HOVIRA - Control Beyond Touch (Gesture Engine V2)
echo   Listening on Port: 54321 (Dual TCP + UDP)
echo   Target Device: Vivo T4x 5G -> Windows PC
echo ======================================================================
echo.
echo Starting HOVIRA Master Coordinator...
"C:\Users\Anas\AppData\Local\Programs\Python\Python313\python.exe" start_mode_b_background.py
pause
