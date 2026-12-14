@echo off
rem Compatibility entry point; implementation lives in scripts\windows.
call "%~dp0scripts\windows\Start-ORION.cmd" %*
exit /b %errorlevel%
