@echo off
REM Debug launcher: runs with a visible console so Python errors/logs are shown.
setlocal
for %%I in ("%~dp0..") do set "ROOT=%%~fI"

set "PY=%ROOT%\runtime\python\python.exe"
if not exist "%PY%" set "PY=%ROOT%\runtime\venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Python runtime not found. Run scripts\install.bat first.
    pause
    exit /b 1
)

cd /d "%ROOT%"
"%PY%" -m app.main
echo.
echo (app exited)
pause
endlocal
