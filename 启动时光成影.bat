@echo off
rem TimeFilm launcher: auto-locate project dir and use bundled venv
setlocal

rem project dir = folder of this BAT (handles spaces in path)
set "PROJECT_DIR=%~dp0"
set "VENV_DIR=%PROJECT_DIR%venv"
set "PYTHONW=%VENV_DIR%\Scripts\pythonw.exe"
set "PYTHON=%VENV_DIR%\Scripts\python.exe"
set "SCRIPT=%PROJECT_DIR%TimeFilm.py"
set "REQ=%PROJECT_DIR%requirements.txt"

rem first run: create venv and install dependencies
if not exist "%PYTHON%" (
    echo First run: creating venv and installing dependencies...
    py -3.12 -m venv "%VENV_DIR%"
    if errorlevel 1 goto :err
    "%PYTHON%" -m pip install -r "%REQ%"
    if errorlevel 1 goto :err
)

rem launch GUI without console window
if not exist "%PYTHONW%" goto :err
start "" "%PYTHONW%" "%SCRIPT%"
exit /b 0

:err
echo.
echo Launch failed: cannot create venv or find Python. Check your environment.
pause
exit /b 1
