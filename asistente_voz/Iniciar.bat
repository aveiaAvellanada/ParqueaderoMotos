@echo off
rem Abre el asistente de voz del parqueadero. No necesita internet.
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
    echo Primero hay que correr Instalar.bat una vez, con internet.
    pause
    exit /b 1
)
start "" .venv\Scripts\pythonw.exe app.py
