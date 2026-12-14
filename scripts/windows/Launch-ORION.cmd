@echo off
setlocal
cd /d "%~dp0"
if not defined ORION_PYTHON (
  echo Set ORION_PYTHON to the absolute path of the Python interpreter with ORION installed.
  pause
  exit /b 1
)
if not exist "%ORION_PYTHON%" (
  echo Configured Python interpreter not found.
  pause
  exit /b 1
)
"%ORION_PYTHON%" -m orion --version
if errorlevel 1 (
  echo Install the ORION Python package first.
  pause
  exit /b 1
)
start "" "%~dp0orion_desktop.exe"
exit /b %errorlevel%
