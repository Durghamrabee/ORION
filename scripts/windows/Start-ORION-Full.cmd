@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
call "%~dp0Start-ORION.cmd" --desktop --voice --vision %*
exit /b %errorlevel%
