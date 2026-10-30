@echo off
setlocal
rem Abre ParqueaderoMotos en Unreal 5.8 con el servidor MCP en http://127.0.0.1:8000/mcp
set "UE_EDITOR=C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
set "PROYECTO=%~dp0ParqueaderoMotos.uproject"
if not exist "%UE_EDITOR%" (
    echo No se encontro UnrealEditor.exe en "%UE_EDITOR%"
    exit /b 1
)
start "" "%UE_EDITOR%" "%PROYECTO%" -ModelContextProtocolStartServer
endlocal
