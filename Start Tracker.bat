@echo off
title iRacing Tracker
cd /d "%~dp0"
py -c "import irsdk, openpyxl, yaml" 2>nul
if errorlevel 1 (
    echo Installing what the tracker needs - first run only...
    py -m pip install -r requirements.txt
)
py -m tracker
pause
