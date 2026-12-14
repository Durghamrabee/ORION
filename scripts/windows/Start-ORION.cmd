@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup-ORION.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m orion --gui --system %*
set "rc=%errorlevel%"
if not "%rc%"=="0" pause
exit /b %rc%
