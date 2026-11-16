@echo off
title Baron Lap Lab
cd /d "%~dp0"
py -c "import irsdk, openpyxl, yaml" 2>nul
if errorlevel 1 (
    echo Installing what Baron Lap Lab needs - first run only...
    py -m pip install -r requirements.txt
)
echo Opening Baron Lap Lab. This window shows the log; closing the app window stops it.
py -m tracker
pause
