@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo DragonLab environment missing. Please see README.md.
  pause
  exit /b 1
)
echo DragonLab - http://127.0.0.1:8731/
echo Press Ctrl+C to stop the local server.
".venv\Scripts\python.exe" -X utf8 launch.py
if errorlevel 1 pause
