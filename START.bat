@echo off
cd /d "%~dp0"
start "" http://127.0.0.1:8447
python -X utf8 guard.py
pause
