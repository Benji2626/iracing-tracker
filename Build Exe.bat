@echo off
title Build Baron Lap Lab.exe
cd /d "%~dp0"
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /optimize /target:winexe /win32icon:tracker.ico /reference:System.Windows.Forms.dll /out:"Baron Lap Lab.exe" launcher\Launcher.cs
if errorlevel 1 (
    echo Build failed.
) else (
    echo Built Baron Lap Lab.exe - copy it to your desktop if you like.
)
pause
