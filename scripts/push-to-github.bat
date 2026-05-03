@echo off
REM Double-click to commit + push to https://github.com/kirannr578/uncleSAM
REM Or run from a terminal:  scripts\push-to-github.bat

cd /d "%~dp0.."

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0push-to-github.ps1"

echo.
pause
