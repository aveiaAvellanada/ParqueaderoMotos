@echo off
rem Asistente de voz conectado al simulador: abre Unreal si hace falta, el servidor del panel de la demostracion
rem (sin su ventana) y el asistente en modo simulador, a la derecha de la pantalla y encima de Unreal.
rem Al cerrar el asistente, el editor vuelve a como estaba y el servidor se apaga. Al cerrar Unreal: No guardar.
cd /d "%~dp0"
if not exist asistente_voz\.venv\Scripts\pythonw.exe (
    echo Falta el entorno del asistente: corre asistente_voz\Instalar.bat una vez, con internet.
    pause
    exit /b 1
)
tasklist /fi "imagename eq UnrealEditor.exe" | find /i "UnrealEditor.exe" >nul || call AbrirUnreal.bat
start "Servidor del simulador" /min pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\panel_demo.py --sin-ventana
start "" asistente_voz\.venv\Scripts\pythonw.exe asistente_voz\app.py --simulador
