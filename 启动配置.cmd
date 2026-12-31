@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -X utf8 canvas.py setup
) else (
  python -X utf8 canvas.py setup
)
if errorlevel 1 pause
