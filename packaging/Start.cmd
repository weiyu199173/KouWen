@echo off
setlocal
cd /d "%~dp0"
void.exe
if errorlevel 1 pause
