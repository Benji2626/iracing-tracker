@echo off
title iRacing Tracker - rebuild Excel file
cd /d "%~dp0"
py -m tracker --rebuild
pause
