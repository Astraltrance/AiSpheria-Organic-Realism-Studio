@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run INSTALL.bat first. & pause & exit /b 1)
echo Close Organic Realism Studio before continuing.
pause
".venv\Scripts\python.exe" update.py
if errorlevel 1 pause
