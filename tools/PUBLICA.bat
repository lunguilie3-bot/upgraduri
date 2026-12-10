@echo off
cd /d "%~dp0"
where python >nul 2>nul || (echo Python nu este instalat: python.org & pause & exit /b 1)
start "" pythonw publica.py
