@echo off
title Build iRacing Tracker.exe
cd /d "%~dp0"
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /optimize /target:exe /win32icon:tracker.ico /out:"iRacing Tracker.exe" launcher\Launcher.cs
if errorlevel 1 (
    echo Build failed.
) else (
    echo Built iRacing Tracker.exe
)
pause
