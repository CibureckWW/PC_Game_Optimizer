@echo off
setlocal
cd /d "%~dp0"

rem Launch without a console window. pythonw.exe is used when available.
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" main.py %*
) else (
    start "" pythonw main.py %*
)
endlocal
