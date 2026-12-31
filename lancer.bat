@echo off
REM Lance Terra Divina sous Windows (Python 3.10 ou plus requis : https://www.python.org)
cd /d "%~dp0"
if exist .venv\Scripts\pythonw.exe goto lancer

set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo.
    echo  Python n'est pas installe sur ce PC.
    echo  Installez-le depuis https://www.python.org/downloads/
    echo  en cochant "Add python.exe to PATH", puis relancez lancer.bat.
    echo.
    pause
    exit /b 1
)
echo Premiere utilisation : installation de pygame-ce (une seule fois)...
%PY% -m venv .venv
if errorlevel 1 goto erreur
.venv\Scripts\python.exe -m pip install -q -r requirements.txt
if errorlevel 1 goto erreur

:lancer
start "" .venv\Scripts\pythonw.exe terra_divina.py
exit /b 0

:erreur
echo.
echo  L'installation a echoue (connexion Internet ?). Supprimez le dossier .venv et relancez.
rmdir /s /q .venv 2>nul
pause
exit /b 1
