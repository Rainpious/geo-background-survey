@echo off
setlocal
if not exist "%~dp0.runtime\READY" (
    powershell.exe -NoProfile -File "%~dp0setup.ps1"
    if errorlevel 1 exit /b 1
)
"%~dp0.runtime\python\python.exe" -X utf8 "%~dp0workflow.py" %*
exit /b %errorlevel%

