@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call INSTALL.bat
call LAUNCH.bat
