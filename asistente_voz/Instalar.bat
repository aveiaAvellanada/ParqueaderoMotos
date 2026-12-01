@echo off
rem Instala el asistente de voz del parqueadero. Necesita internet solo esta vez.
setlocal
cd /d "%~dp0"
echo Instalando el asistente de voz del parqueadero...

where py >nul 2>nul
if errorlevel 1 goto sin_python
py -3.11 --version >nul 2>nul
if errorlevel 1 goto sin_python

if not exist .venv\Scripts\python.exe (
    py -3.11 -m venv .venv
    if errorlevel 1 goto error
)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error
.venv\Scripts\python.exe -c "import es_core_news_sm" >nul 2>nul
if errorlevel 1 (
    .venv\Scripts\python.exe -m spacy download es_core_news_sm
    if errorlevel 1 goto error
)
if not exist modelos\vosk-model-small-es-0.42 (
    if not exist modelos mkdir modelos
    if not exist modelos\vosk.zip (
        powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest 'https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip' -OutFile 'modelos\vosk.zip'"
        if errorlevel 1 goto error
    )
    tar -xf modelos\vosk.zip -C modelos
    if errorlevel 1 goto error
    del modelos\vosk.zip
)
echo.
echo Listo. Para abrir el asistente usa Iniciar.bat (ya no necesita internet).
pause
exit /b 0

:sin_python
echo Falta Python 3.11. Instalalo desde https://www.python.org/downloads/release/python-3119/
echo (marca "Add python.exe to PATH") y vuelve a correr este archivo.
pause
exit /b 1

:error
echo.
echo Algo fallo en la instalacion. Revisa la conexion a internet y vuelve a correr este archivo.
pause
exit /b 1
