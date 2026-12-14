@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup-ORION.cmd first.
  exit /b 1
)
set "ORION_PYTHON=%CD%\.venv\Scripts\python.exe"
set "ORION_FULL=0"
if /I "%~1"=="full" set "ORION_FULL=1"
where flutter >nul 2>nul
if errorlevel 1 (
  echo Install Flutter SDK and Visual Studio Desktop development with C++ first.
  exit /b 1
)
cd flutter_app
if not exist "windows\CMakeLists.txt" (
  call flutter create --platforms=windows --project-name=orion_desktop --no-pub .
  if errorlevel 1 exit /b 1
)
call flutter pub get
if errorlevel 1 exit /b 1
call flutter run -d windows
exit /b %errorlevel%
