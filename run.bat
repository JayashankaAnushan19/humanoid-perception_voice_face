@echo off
REM ---------------------------------------------------------------------------
REM  Humanoid Perception: one-click setup and launch.
REM  First run: creates the Python environment, installs packages and
REM  downloads the speech model. Every run: opens the web interface.
REM ---------------------------------------------------------------------------
setlocal EnableExtensions
cd /d "%~dp0"
title Humanoid Perception

set "VENV=humanoid_py310_env"
set "PY=%VENV%\Scripts\python.exe"
set "STAMP=%VENV%\.requirements-installed.txt"

REM 1. Python environment
if exist "%PY%" goto :have_venv
call :find_python || goto :fail
echo [setup] Creating the Python 3.10 environment in %VENV% ...
%BASE_PY% -m venv "%VENV%" || goto :fail
:have_venv

REM 2. Packages (reinstalled only when requirements.txt changes)
fc /b requirements.txt "%STAMP%" >nul 2>&1
if not errorlevel 1 goto :have_packages
echo [setup] Installing Python packages. The first time takes a few minutes...
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto :fail
copy /y requirements.txt "%STAMP%" >nul
:have_packages

REM 3. Speech model
"%PY%" scripts\download_model.py || goto :fail

REM 4. Start the web interface (your browser opens automatically)
echo.
"%PY%" -m webapp %*
if errorlevel 1 goto :fail
exit /b 0

:find_python
py -3.10 -c "import sys" >nul 2>&1 && (set "BASE_PY=py -3.10" & exit /b 0)
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 10))" >nul 2>&1 && (set "BASE_PY=python" & exit /b 0)
echo [error] Python 3.10 was not found.
echo         Install 64-bit Python 3.10 from https://www.python.org/downloads/release/python-31011/
echo         and tick "Add python.exe to PATH" during setup.
exit /b 1

:fail
echo.
echo [error] Something went wrong. Read the messages above, then press any key to close.
pause >nul
exit /b 1
