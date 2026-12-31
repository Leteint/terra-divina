@echo off
REM Lance Terra Divina sous Windows (Python 3.10+ requis : https://www.python.org)
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Premiere utilisation : installation de pygame-ce...
    py -3 -m venv .venv || python -m venv .venv
    .venv\Scripts\pip install -q -r requirements.txt
)
start "" .venv\Scripts\pythonw.exe terra_divina.py
