@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo  PC Game Optimizer - Standalone Rollback Tool
echo ============================================================
echo.

if exist "RollbackTool.exe" (
    "RollbackTool.exe" %*
) else if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" rollback_tweaks.py %*
) else (
    python rollback_tweaks.py %*
)

echo.
pause
endlocal
