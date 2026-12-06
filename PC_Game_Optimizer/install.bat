@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Creating Python virtual environment...
python -m venv .venv
if errorlevel 1 goto :error

echo [2/3] Checking dependencies...
".venv\Scripts\python.exe" -c "import PyQt6, psutil" >nul 2>&1
if not errorlevel 1 goto :ready

echo [3/3] Installing dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade --disable-pip-version-check pip
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if not errorlevel 1 goto :ready

echo Direct PyPI failed. Trying mirror...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --timeout 60 --retries 2 --index-url https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com -r requirements.txt
if errorlevel 1 goto :error

:ready
echo.
echo Installation complete. Run run.bat or build_exe.bat.
pause
exit /b 0

:error
echo.
echo Installation failed. Check Python 3.10+ and your internet connection.
pause
exit /b 1
