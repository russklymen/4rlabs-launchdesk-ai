@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto packages
py -3.12 -m venv .venv
if errorlevel 1 python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto missing
:packages
if exist ".venv\phase3-ready.txt" goto start
echo Installing LaunchDesk packages into the local .venv folder...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo ready > ".venv\phase3-ready.txt"
:start
echo Open http://127.0.0.1:8022/ and keep this window open.
".venv\Scripts\python.exe" start.py
if errorlevel 1 goto failed
exit /b 0
:missing
echo Install Python 3.12 with the Python launcher and try again.
:failed
pause
exit /b 1
