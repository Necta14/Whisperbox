@echo off
setlocal enabledelayedexpansion
title Transcriber Whisper Modern - Setup

REM ============================================================================
REM  One-click environment bootstrapper.
REM  - portable Python 3.11 (python-build-standalone) or a system 3.10-3.12 venv
REM  - all Python dependencies from requirements.txt
REM  - a private FFmpeg build under runtime\ffmpeg
REM  - app icon (.ico) and a portable Launcher.exe
REM  Idempotent: re-run any time; existing pieces are reused.
REM ============================================================================

REM ---- resolve paths ---------------------------------------------------------
set "SCRIPTS=%~dp0"
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
set "RUNTIME=%ROOT%\runtime"
set "PYSTD=%RUNTIME%\python"
set "VENV=%RUNTIME%\venv"
set "FFMPEG=%RUNTIME%\ffmpeg"

REM expose to PowerShell helpers (avoids quoting paths with spaces)
set "TWM_ROOT=%ROOT%"
set "TWM_RUNTIME=%RUNTIME%"
set "TWM_FFMPEG=%FFMPEG%"

REM /auto -> unattended (no final pause); used by the Setup.exe installer
set "AUTO="
if /i "%~1"=="/auto" set "AUTO=1"

echo.
echo ===========================================================
echo   Transcriber Whisper Modern - setup
echo   Folder: %ROOT%
echo ===========================================================
echo.

if not exist "%RUNTIME%" mkdir "%RUNTIME%"

REM ---- [1/7] Python runtime --------------------------------------------------
echo [1/7] Preparing Python runtime...
set "PYEXE="
set "MODE="

if exist "%PYSTD%\python.exe" (
    set "PYEXE=%PYSTD%\python.exe"
    set "MODE=standalone"
    echo       Using existing portable Python at runtime\python
    goto have_python
)

echo       Downloading portable Python 3.11 (python-build-standalone)...
call :download_python
if exist "%PYSTD%\python.exe" (
    set "PYEXE=%PYSTD%\python.exe"
    set "MODE=standalone"
    goto have_python
)

echo       Download failed; looking for a system Python 3.10-3.12...
set "SYSPY="
for %%V in (3.11 3.12 3.10) do (
    if not defined SYSPY (
        py -%%V -V >nul 2>&1 && set "SYSPY=py -%%V"
    )
)
if defined SYSPY (
    echo       Creating virtual environment from !SYSPY!...
    !SYSPY! -m venv "%VENV%"
    set "PYEXE=%VENV%\Scripts\python.exe"
    set "MODE=venv"
    goto have_python
)

echo.
echo   ERROR: Could not obtain Python. You need either internet access (to fetch
echo          the portable runtime) or a system Python 3.10-3.12 installed.
goto fail

:have_python
if not exist "%PYEXE%" ( echo   ERROR: Python executable missing at "%PYEXE%". & goto fail )
echo       Python ready (%MODE%).
"%PYEXE%" -m pip --version >nul 2>&1 || "%PYEXE%" -m ensurepip --upgrade >nul 2>&1

REM ---- [2/7] pip + dependencies ----------------------------------------------
echo.
echo [2/7] Installing Python dependencies (this can take several minutes)...
"%PYEXE%" -m pip install --upgrade pip wheel
if errorlevel 1 ( echo   ERROR: could not upgrade pip. & goto fail )
"%PYEXE%" -m pip install -r "%ROOT%\requirements.txt"
if errorlevel 1 ( echo   ERROR: dependency installation failed. See output above. & goto fail )
REM faster-whisper pulls in the CPU 'onnxruntime', which shares the same import
REM name and overwrites the DirectML build. Force-reinstall the DirectML build
REM last so DmlExecutionProvider is available (it still includes the CPU EP).
echo       Enabling DirectML execution provider...
"%PYEXE%" -m pip install --force-reinstall --no-deps onnxruntime-directml
echo       Dependencies installed.

REM ---- [3/7] FFmpeg ----------------------------------------------------------
echo.
echo [3/7] Preparing FFmpeg...
if exist "%FFMPEG%\bin\ffmpeg.exe" (
    echo       FFmpeg already present.
) else (
    echo       Downloading FFmpeg, approx 80 MB...
    call :download_ffmpeg
    if exist "%FFMPEG%\bin\ffmpeg.exe" ( echo       FFmpeg ready. ) else ( echo       WARNING: FFmpeg not installed; transcription needs it. )
)

REM ---- [4/7] App icon --------------------------------------------------------
echo.
echo [4/7] Generating application icon...
"%PYEXE%" "%SCRIPTS%make_icon.py"

REM ---- [5/7] Portable launcher ----------------------------------------------
echo.
echo [5/7] Building portable launcher...
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if exist "%CSC%" (
    if exist "%ROOT%\assets\icon.ico" (
        "%CSC%" /nologo /target:winexe /win32icon:"%ROOT%\assets\icon.ico" /out:"%ROOT%\Launcher.exe" "%SCRIPTS%Launcher.cs"
    ) else (
        "%CSC%" /nologo /target:winexe /out:"%ROOT%\Launcher.exe" "%SCRIPTS%Launcher.cs"
    )
    if exist "%ROOT%\Launcher.exe" ( echo       Launcher.exe created. ) else ( echo       Could not compile Launcher.exe; creating a shortcut instead. & call :make_shortcut )
) else (
    echo       C# compiler not found; creating a shortcut instead.
    call :make_shortcut
)

REM ---- [6/7] Verify ----------------------------------------------------------
echo.
echo [6/7] Verifying environment...
"%PYEXE%" -c "import onnxruntime as o;print('      ONNX providers:',', '.join(o.get_available_providers()))" || echo       (onnxruntime check skipped)
"%PYEXE%" -c "import faster_whisper;print('      faster-whisper: OK')" || echo       (faster-whisper check skipped)
"%PYEXE%" -c "import PySide6;print('      PySide6: OK')" || echo       (PySide6 check skipped)
if exist "%FFMPEG%\bin\ffmpeg.exe" (
    "%FFMPEG%\bin\ffmpeg.exe" -version 2>nul | findstr /b /c:"ffmpeg version" >nul && echo       FFmpeg: OK
)

REM ---- [7/7] Done ------------------------------------------------------------
echo.
echo [7/7] Setup complete.
echo.
echo   Launch the app with:
if exist "%ROOT%\Launcher.exe" ( echo       Launcher.exe ) else ( echo       scripts\run.bat   ^(or the created shortcut^) )
echo.
echo   Put models under .\models (or anywhere) and select them on the Models page.
echo.
if not defined AUTO pause
endlocal
exit /b 0

REM ===========================================================================
REM  Helper subroutines
REM ===========================================================================
:download_python
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $h=@{'User-Agent'='twm-setup'}; $rel=Invoke-RestMethod -Headers $h 'https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest'; $a=$rel.assets | Where-Object { $_.name -like 'cpython-3.11.*-x86_64-pc-windows-msvc-install_only.tar.gz' } | Select-Object -First 1; if(-not $a){ throw 'No 3.11 install_only asset in latest release' }; $z=Join-Path $env:TEMP 'twm_python.tar.gz'; Invoke-WebRequest -Headers $h -Uri $a.browser_download_url -OutFile $z; & (Join-Path $env:SystemRoot 'System32\tar.exe') -xzf $z -C $env:TWM_RUNTIME; if($LASTEXITCODE -ne 0){ throw 'tar extraction failed' }; Remove-Item $z -Force } catch { Write-Host ('      Python download error: ' + $_.Exception.Message); exit 1 }"
exit /b 0

:download_ffmpeg
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $u='https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'; $z=Join-Path $env:TEMP 'twm_ffmpeg.zip'; Invoke-WebRequest -Uri $u -OutFile $z; $tmp=Join-Path $env:TEMP 'twm_ffmpeg_x'; if(Test-Path $tmp){ Remove-Item $tmp -Recurse -Force }; Expand-Archive -Path $z -DestinationPath $tmp -Force; $exe=Get-ChildItem -Path $tmp -Recurse -Filter ffmpeg.exe | Select-Object -First 1; if(-not $exe){ throw 'ffmpeg.exe not found in archive' }; $bin=Split-Path $exe.FullName; New-Item -ItemType Directory -Force -Path (Join-Path $env:TWM_FFMPEG 'bin') | Out-Null; Copy-Item (Join-Path $bin '*') -Destination (Join-Path $env:TWM_FFMPEG 'bin') -Force; Remove-Item $z -Force; Remove-Item $tmp -Recurse -Force } catch { Write-Host ('      FFmpeg download error: ' + $_.Exception.Message); exit 1 }"
exit /b 0

:make_shortcut
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $ws=New-Object -ComObject WScript.Shell; $lnk=$ws.CreateShortcut((Join-Path $env:TWM_ROOT 'Transcriber Whisper Modern.lnk')); $py=Join-Path $env:TWM_ROOT 'runtime\python\pythonw.exe'; if(-not (Test-Path $py)){ $py=Join-Path $env:TWM_ROOT 'runtime\venv\Scripts\pythonw.exe' }; $lnk.TargetPath=$py; $lnk.Arguments='-m app.main'; $lnk.WorkingDirectory=$env:TWM_ROOT; $ico=Join-Path $env:TWM_ROOT 'assets\icon.ico'; if(Test-Path $ico){ $lnk.IconLocation=$ico }; $lnk.Save(); Write-Host '      Shortcut created.' } catch { Write-Host ('      Shortcut error: ' + $_.Exception.Message) }"
exit /b 0

:fail
echo.
echo   Setup did not finish successfully. Review the messages above.
echo.
if not defined AUTO pause
endlocal
exit /b 1
