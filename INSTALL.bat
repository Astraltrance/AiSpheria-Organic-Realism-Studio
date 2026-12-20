@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.13 -m venv .venv || py -3.12 -m venv .venv || py -3.11 -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
 echo Installation complete. Use LAUNCH.bat.
pause
exit /b 0
:fail
echo Installation failed.
pause
exit /b 1
