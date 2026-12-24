@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo DragonLab environment missing. Please see README.md.
  pause
  exit /b 1
)
echo DragonLab Beta - http://127.0.0.1:8731/?panel=access
echo Keep this window open while using DragonLab.
".venv\Scripts\python.exe" -X utf8 launch.py --connect
if errorlevel 1 pause
