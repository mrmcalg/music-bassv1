@echo off
cd /d "%~dp0"
title Bass Tab Local
echo Carpeta: %CD%
set BASSTAB_OPEN=1
.venv\Scripts\python.exe app.py
echo.
echo La app se detuvo (codigo %errorlevel%). Detalle en logs.txt
pause
