# Cadena sin supervisión: genera las escenas que falten, arma el dataset, cierra Unreal y entrena el modelo final.
# capturar_dataset.py salta las escenas ya hechas, así que se puede relanzar sin repetir ni pisar nada.
# Los pasos y sus fallas quedan en dataset\cadena_log.txt. Se ve el avance con:
#   pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\progreso.py --total 2000 --despues final
# Uso: pwsh -File pipeline\cadena_final.ps1 [-Escenas 1000] [-Epocas 40] [-Imgsz 1280] [-Camaras A,C]
# Desde el 2026-11-11 solo A y C (las cámaras reales 1 y 3): 1000 escenas, 2000 imágenes.
param([int]$Escenas = 1000, [int]$Epocas = 40, [int]$Imgsz = 1280, [string[]]$Camaras = @('A', 'C'))
$Camaras = @($Camaras -split ',' | Where-Object { $_ })     # con pwsh -File, -Camaras A,C llega como un solo texto

Set-Location (Split-Path $PSScriptRoot -Parent)
$python = 'pipeline\.venv\Scripts\python.exe'
$registro = 'dataset\cadena_log.txt'
$intentosCaptura = 3

Add-Type -Namespace Cadena -Name Energia -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint estado);
'@
[void][Cadena.Energia]::SetThreadExecutionState([uint32]"0x80000001")    # ES_CONTINUOUS | ES_SYSTEM_REQUIRED

function Anotar($texto) {
    Add-Content -Path $registro -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $texto"
}

Anotar "Inicio: $Escenas escenas, cámaras $($Camaras -join ' '), $Epocas épocas, resolución $Imgsz"
for ($intento = 1; $intento -le $intentosCaptura; $intento++) {
    Start-Process pwsh -WindowStyle Hidden -ArgumentList '-File', 'pipeline\vigilar_editor.ps1', 'dataset\crudo_restauraciones.txt'
    & $python -I -X utf8 pipeline\capturar_dataset.py dataset\crudo --escenas $Escenas --semilla-inicial 1 --camaras @Camaras >> dataset\crudo_log.txt 2>&1
    if ($LASTEXITCODE -eq 0) { break }
    Anotar "Falló la captura (intento $intento de $intentosCaptura, código $LASTEXITCODE)"
    Start-Sleep -Seconds 60
}
$imagenes = @(Get-ChildItem dataset\crudo\images -File).Count
if ($imagenes -lt $Camaras.Count * $Escenas) {
    Anotar "Se detiene: hay $imagenes imágenes de $($Camaras.Count * $Escenas). No se armó ni se entrenó."
    exit 1
}
Anotar "Captura completa: $imagenes imágenes"

& $python -I -X utf8 pipeline\armar_dataset.py dataset\crudo dataset\motos_yolo --camaras @Camaras 2>&1 | Add-Content -Path $registro
if ($LASTEXITCODE -ne 0) {
    Anotar "Se detiene: falló armar_dataset.py (código $LASTEXITCODE). No se entrenó."
    exit 1
}

# El nivel solo tiene poblada la última escena: no hay nada que guardar, y sin el editor quedan libres VRAM y RAM.
Get-Process UnrealEditor -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like 'ParqueaderoMotos*' } | Stop-Process -Force
Start-Sleep -Seconds 20
Anotar "Editor cerrado; empieza el entrenamiento"

foreach ($batch in 3, 2) {
    & $python -I -X utf8 pipeline\entrenar.py --nombre final --sobrescribir --epocas $Epocas --imgsz $Imgsz --batch $batch > dataset\entreno_final_log.txt 2>&1
    if ($LASTEXITCODE -eq 0) {
        Anotar "Entrenamiento terminado con batch $batch"
        exit 0
    }
    Anotar "Falló el entrenamiento con batch $batch (código $LASTEXITCODE)"
}
Anotar "Se detiene: el entrenamiento no terminó con ningún batch."
exit 1
