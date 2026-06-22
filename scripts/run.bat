@echo off
REM Silent launcher (no console window). Prefers the portable runtime, then a venv.
setlocal
for %%I in ("%~dp0..") do set "ROOT=%%~fI"

set "PYW=%ROOT%\runtime\python\pythonw.exe"
if not exist "%PYW%" set "PYW=%ROOT%\runtime\venv\Scripts\pythonw.exe"
if not exist "%PYW%" (
    echo Python runtime not found. Run scripts\install.bat first.
    pause
    exit /b 1
)

start "" /D "%ROOT%" "%PYW%" -m app.main
endlocal
