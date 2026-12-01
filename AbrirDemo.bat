@echo off
cd /d "%~dp0"
tasklist /fi "imagename eq UnrealEditor.exe" | find /i "UnrealEditor.exe" >nul || call AbrirUnreal.bat
pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\panel_demo.py
