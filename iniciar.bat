@echo off
cd /d "%~dp0"
echo === Bass Tab Local (sin Docker) ===
where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo AVISO: ffmpeg no esta en el PATH. Sin el, solo se aceptan archivos .wav en modo "ya es solo el bajo".
)
if not exist .venv (
    py -3.11 -m venv .venv
    if errorlevel 1 (
        echo ERROR: no se encontro Python 3.11. Instalalo y vuelve a ejecutar. Con 3.12 o superior falla la instalacion.
        pause
        exit /b 1
    )
)
call .venv\Scripts\activate.bat
set REQ=requirements.txt
if exist requirements-fijo.txt set REQ=requirements-fijo.txt
echo Usando %REQ%
python -m pip install -r %REQ%
if errorlevel 1 (
    echo ERROR instalando dependencias. Revisa el mensaje de arriba.
    pause
    exit /b 1
)
python -m pip install "setuptools<81"
set BASSTAB_OPEN=1
echo.
echo Abre http://127.0.0.1:8000 en tu navegador. Cierra esta ventana para apagar la app.
python app.py
pause
