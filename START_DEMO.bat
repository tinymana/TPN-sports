@echo off
title TPN Sports demo
cd /d "%~dp0"
set SPORTS_DEMO=1
set SPORTS_SILENT=1
set PYTHONUTF8=1
start "" http://127.0.0.1:8013/studio/
python -m gantry.server
pause
