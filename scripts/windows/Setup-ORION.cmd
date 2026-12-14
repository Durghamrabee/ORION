@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
title ORION - Setup
echo ORION first release candidate - local installation
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul
if errorlevel 1 goto fallback
py -3.12 -m venv .venv
if not errorlevel 1 goto install
py -3.10 -m venv .venv
if not errorlevel 1 goto install
:fallback
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 goto failed
python -m venv .venv
if errorlevel 1 goto failed
:install
".venv\Scripts\python.exe" -m pip install ".[system,vision,vault]"
if errorlevel 1 goto failed
echo.
echo Base desktop installation complete. Optional voice packages:
choice /C YN /N /M "Install local voice packages now? [Y/N] "
if errorlevel 2 goto check
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install ".[voice]"
  if errorlevel 1 echo Voice installation failed. Base desktop remains available.
)
:check
".venv\Scripts\python.exe" -m orion.doctor
if errorlevel 1 goto failed
echo.
echo Setup complete. Open Start-ORION.cmd or Start-ORION-Full.cmd.
pause
exit /b 0
:failed
echo Setup failed. Install Python 3.10 or 3.12 with Tcl/Tk and pip, then retry.
pause
exit /b 1
