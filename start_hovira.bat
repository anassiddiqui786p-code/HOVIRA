@echo off
title HOVIRA Desktop Controller
cd /d "%~dp0"
echo ===================================================
echo   HOVIRA - Control Beyond Touch
echo   Target Laptop Wi-Fi IP: 10.107.16.249
echo   UDP Listening Port: 54321
echo ===================================================
python launch_hovira_desktop.py
pause
