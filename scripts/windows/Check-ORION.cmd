@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup-ORION.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m orion.doctor %*
set "rc=%errorlevel%"
pause
exit /b %rc%
