@echo off
title Meta Nexus Agent - Multi-Platform Social Media Agent (v2.0)
cls

echo ===================================================================
echo   META NEXUS AGENT: MULTI-PLATFORM SOCIAL MEDIA AGENT (v2.0)
echo ===================================================================
echo.

cd /d "%~dp0"

set "PYTHON_EXE="

if exist "%LOCALAPPDATA%\Python\bin\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Python\bin\python.exe"
)

if "%PYTHON_EXE%"=="" (
    where py >nul 2>nul
    if %errorlevel% equ 0 set "PYTHON_EXE=py"
)

if "%PYTHON_EXE%"=="" (
    where python >nul 2>nul
    if %errorlevel% equ 0 set "PYTHON_EXE=python"
)

if not "%PYTHON_EXE%"=="" (
    echo [OK] Detected Python: %PYTHON_EXE%
    echo Verifying dependencies...
    "%PYTHON_EXE%" -m pip install -r requirements.txt --quiet
    "%PYTHON_EXE%" run.py
    pause
    exit /b
)

echo [ERROR] Working Python installation was not found.
pause
