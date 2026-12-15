@echo off
title Uninstall Grabbit
echo.
echo   This removes Grabbit and its desktop / Start menu icons.
echo   (Python, ffmpeg and Deno stay installed - other programs may use them.)
echo.
choice /c YN /m "  Uninstall Grabbit"
if errorlevel 2 exit /b 0

set "DEST=%LOCALAPPDATA%\Programs\Grabbit"
taskkill /f /fi "WINDOWTITLE eq Grabbit" >nul 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%DEST%\shortcuts.ps1" -Action remove
cd /d "%TEMP%"
echo   Grabbit has been removed.
rem Delete the program folder (including this file) after this window closes.
start "" /min cmd /c "timeout /t 2 >nul & rmdir /s /q "%DEST%""
timeout /t 3 >nul
