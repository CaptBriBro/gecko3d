@echo off
setlocal
cd /d "%~dp0"
python scripts\launch.py %*
exit /b %errorlevel%
