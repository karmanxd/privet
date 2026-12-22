@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 (python -m venv .venv) else (py -3 -m venv .venv)
if errorlevel 1 goto failed
:deps
.venv\Scripts\python.exe -c "import PySide6.QtWidgets" 2>nul
if errorlevel 1 .venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
if not errorlevel 1 exit /b
:failed
echo Install Python 3.12 x64 and check your Internet connection.
pause
