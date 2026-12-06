@echo off
setlocal
cd /d "%~dp0"

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

echo [1/4] Checking build dependencies...
"%PY%" -c "import PyInstaller, PyQt6, psutil" >nul 2>&1
if not errorlevel 1 goto :deps_ready

echo Installing build dependencies...
"%PY%" -m pip install --upgrade --disable-pip-version-check pyinstaller
if errorlevel 1 goto :mirror_pyinstaller
goto :install_requirements

:mirror_pyinstaller
echo Direct PyPI failed. Trying mirror...
"%PY%" -m pip install --upgrade --disable-pip-version-check --timeout 60 --retries 2 --index-url https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com pyinstaller
if errorlevel 1 goto :error

:install_requirements
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt
if not errorlevel 1 goto :deps_ready

echo Direct PyPI failed. Trying mirror...
"%PY%" -m pip install --disable-pip-version-check --timeout 60 --retries 2 --index-url https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com -r requirements.txt
if errorlevel 1 goto :error

:deps_ready
echo [2/4] Generating application icon...
"%PY%" tools\generate_icon.py
if errorlevel 1 goto :error

echo [3/4] Building PC_Game_Optimizer.exe...
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --uac-admin ^
    --name "PC_Game_Optimizer" ^
    --icon "assets\app.ico" ^
    --add-data "assets;assets" ^
    --hidden-import PyQt6.QtSvg ^
    --hidden-import PyQt6.QtNetwork ^
    --hidden-import pynvml ^
    main.py
if errorlevel 1 goto :error

echo [4/4] Building standalone RollbackTool.exe...
"%PY%" -m PyInstaller --noconfirm --clean --onefile --console --uac-admin ^
    --name "RollbackTool" ^
    rollback_tweaks.py
if errorlevel 1 goto :error

copy /Y "rollback_tweaks.py" "dist\rollback_tweaks.py" >nul
copy /Y "Rollback.bat" "dist\Rollback.bat" >nul
copy /Y "README.md" "dist\README.md" >nul
if not exist "dist\docs\screenshots" mkdir "dist\docs\screenshots"
copy /Y "docs\screenshots\*.png" "dist\docs\screenshots\" >nul
if not exist "dist\backups" mkdir "dist\backups"
if not exist "dist\logs" mkdir "dist\logs"
if not exist "dist\data" mkdir "dist\data"

echo.
echo ============================================================
echo  Build complete.
echo  Main app:      dist\PC_Game_Optimizer.exe
echo  Rollback tool: dist\RollbackTool.exe
echo ============================================================
echo.
echo Keep RollbackTool.exe and the backups folder next to the main EXE.
pause
exit /b 0

:error
echo.
echo Build failed. Check the output above.
pause
exit /b 1
