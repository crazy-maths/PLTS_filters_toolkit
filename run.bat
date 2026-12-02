@echo off
rem PLTS Toolkit launcher for Windows. Double-click it, or type run.bat in a terminal.
rem The first time it creates a private Python environment in .venv and installs the requirements
rem (a few minutes, needs the internet); after that it starts the app directly. Nothing is installed
rem system-wide: deleting the .venv folder undoes it.
setlocal
cd /d "%~dp0"
set "VPY=.venv\Scripts\python.exe"

rem Install when .venv is missing or incomplete, or when requirements.txt has changed since.
if not exist "%VPY%" goto install
"%VPY%" -m pip --version >nul 2>nul || goto install
fc /b requirements.txt .venv\requirements.installed >nul 2>nul || goto install
goto check

:install
set "PY="
where py >nul 2>nul && py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul && set "PY=python"
if not defined PY (
    echo.
    echo   Python 3.11 or newer was not found.
    echo   Install it from https://www.python.org/downloads/ and, in the installer, tick
    echo   "Add python.exe to PATH". Then double-click run.bat again.
    echo.
    pause
    exit /b 1
)
echo Installing the requirements into .venv (first start or updated requirements; a few minutes) ...
if not exist "%VPY%" goto makevenv
"%VPY%" -m pip --version >nul 2>nul && goto pipinstall

:makevenv
if exist .venv rmdir /s /q .venv
%PY% -m venv .venv || goto failed

:pipinstall
"%VPY%" -m pip install --upgrade pip || goto failed
"%VPY%" -m pip install -r requirements.txt || goto failed
copy /y requirements.txt .venv\requirements.installed >nul

:check
"%VPY%" -c "import PyQt6.QtWebEngineWidgets, matplotlib, networkx" || goto broken
start "" ".venv\Scripts\pythonw.exe" app.py %*
exit /b 0

:failed
echo.
echo   Installing the requirements failed (see the messages above).
echo   Check the internet connection and run run.bat again.
echo.
pause
exit /b 1

:broken
echo.
echo   The environment in .venv cannot load the requirements (see the messages above).
echo   Delete the .venv folder and run run.bat again to reinstall it.
echo.
pause
exit /b 1
