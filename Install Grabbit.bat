@echo off
setlocal
title Install Grabbit
cd /d "%~dp0"
echo.
echo   ==============================
echo     Installing Grabbit
echo   ==============================
echo.
echo   This sets up Python, ffmpeg and Deno if they're missing,
echo   then puts a Grabbit icon on your desktop. It can take a few minutes.
echo.

if not exist "app\app.py" (
  echo   The "app" folder is missing. Unzip the whole Grabbit zip first, then run this again.
  goto :fail
)

rem ---------- Python (required) ----------
call :findpy
if defined PY goto :havepy
call :needwinget
if errorlevel 1 goto :nopy
echo   Installing Python...
winget install --id Python.Python.3.12 -e --scope user --silent --accept-package-agreements --accept-source-agreements
call :findpy
if defined PY goto :havepy
:nopy
echo.
echo   Could not set up Python automatically.
echo   Install it from https://www.python.org/downloads/
echo   tick "Add python.exe to PATH" during setup, then run this again.
goto :fail
:havepy
echo   Python : OK

rem ---------- ffmpeg (HD quality + MP3) ----------
call :has ffmpeg
if not errorlevel 1 goto :haveffmpeg
call :needwinget
if errorlevel 1 goto :haveffmpeg
echo   Installing ffmpeg...
winget install --id Gyan.FFmpeg -e --silent --accept-package-agreements --accept-source-agreements
:haveffmpeg
echo   ffmpeg : OK

rem ---------- Deno (needed for many YouTube videos) ----------
call :has deno
if not errorlevel 1 goto :havedeno
call :needwinget
if errorlevel 1 goto :havedeno
echo   Installing Deno...
winget install --id DenoLand.Deno -e --silent --accept-package-agreements --accept-source-agreements
:havedeno
echo   Deno   : OK

rem ---------- Grabbit's Python parts ----------
echo   Installing Grabbit's parts (yt-dlp, app window)...
"%PY%" -m pip install -U -q --disable-pip-version-check "yt-dlp[default,curl-cffi]" pywebview
if errorlevel 1 (
  echo   Could not install Grabbit's parts. Check your internet connection and run this again.
  goto :fail
)

rem ---------- copy Grabbit into Programs ----------
set "DEST=%LOCALAPPDATA%\Programs\Grabbit"
echo   Copying Grabbit to %DEST%
if not exist "%DEST%" mkdir "%DEST%"
xcopy /e /i /y /q "app" "%DEST%" >nul
if errorlevel 1 (
  echo   Could not copy Grabbit's files.
  goto :fail
)

rem ---------- desktop + Start menu icons ----------
for %%F in ("%PY%") do set "PYW=%%~dpFpythonw.exe"
if not exist "%PYW%" set "PYW=%PY%"
powershell -NoProfile -ExecutionPolicy Bypass -File "%DEST%\shortcuts.ps1" -Action create -PythonW "%PYW%" -AppDir "%DEST%"
if errorlevel 1 (
  echo   Could not create the desktop icon.
  goto :fail
)

echo.
echo   Grabbit is installed!  Look for the Grabbit icon on your desktop
echo   and in the Start menu. Opening it now...
rem /d: run from the install folder, so the unzipped folder can be deleted.
start "" /d "%DEST%" "%PYW%" "%DEST%\app.py"
timeout /t 6 >nul
exit /b 0

:fail
echo.
pause
exit /b 1

rem ================= helpers =================
:findpy
set "PY="
for %%V in (313 312 311 310) do if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
if defined PY exit /b 0
for /f "delims=" %%i in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%i"
if defined PY if exist "%PY%" exit /b 0
set "PY="
for /f "delims=" %%i in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%i"
if defined PY if exist "%PY%" exit /b 0
set "PY="
exit /b 0

:has
where %1 >nul 2>nul && exit /b 0
if exist "%LOCALAPPDATA%\Microsoft\WinGet\Links\%1.exe" exit /b 0
if exist "%USERPROFILE%\.deno\bin\%1.exe" exit /b 0
dir /s /b "%LOCALAPPDATA%\Microsoft\WinGet\Packages\%1.exe" >nul 2>nul && exit /b 0
exit /b 1

:needwinget
where winget >nul 2>nul && exit /b 0
echo   winget is missing, so tools can't be installed automatically.
echo   Get "App Installer" from the Microsoft Store, then run this again.
exit /b 1
