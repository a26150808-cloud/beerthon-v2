@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
python -B run_beerthon.py
if errorlevel 1 echo Update stopped. Please check the message above.
pause

