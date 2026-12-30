@echo off
setlocal
cd /d "%~dp0"
if not exist backend\.venv\Scripts\python.exe python -m venv backend\.venv || exit /b 1
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt || exit /b 1
set OMP_NUM_THREADS=1
set PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
cd backend
.venv\Scripts\python.exe -m pytest -q || exit /b 1
cd ..\frontend
call npm install || exit /b 1
call npm run check || exit /b 1
call npm run build || exit /b 1
endlocal
