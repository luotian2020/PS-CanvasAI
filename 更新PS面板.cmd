@echo off
setlocal
powershell.exe -NoProfile -File "%~dp0scripts\install-panel.ps1"
if errorlevel 1 echo Installation failed. See README.md for manual setup.
pause
