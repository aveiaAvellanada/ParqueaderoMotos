# Espera a que termine cadena_final.ps1 y cierra lo que abrió el proyecto, haya salido bien o no: con el visor en tiempo
# real, Unreal mantiene la GPU al 97 % aunque no capture nada. No toca los demás programas. Sin -Apagar, Windows vuelve a
# poder suspender el equipo porque ya nada lo mantiene despierto.
# Con -Apagar lo apaga $Espera segundos después de cerrar, forzando el cierre de lo que siga abierto; mientras tanto lo
# mantiene despierto, porque un equipo suspendido no llega a apagarse. Se cancela con: shutdown /a
# Con -Relanzar N, si la cadena se detiene porque la captura no terminó ("Se detiene: hay N imágenes"), la vuelve a lanzar
# con los mismos argumentos (sigue donde iba), hasta N veces, y solo cierra cuando la cadena termina de otra forma.
# Uso: pwsh -File pipeline\cerrar_al_terminar.ps1 [-Apagar] [-Espera 900] [-Relanzar 0]
param([switch]$Apagar, [int]$Espera = 900, [int]$Relanzar = 0)

Set-Location (Split-Path $PSScriptRoot -Parent)
$registro = 'dataset\cadena_log.txt'

if ($Apagar) {
    Add-Type -Namespace Cierre -Name Energia -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint estado);
'@
    [void][Cierre.Energia]::SetThreadExecutionState([uint32]"0x80000001")    # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
}

function Cadenas {
    @(Get-CimInstance Win32_Process -Filter "Name='pwsh.exe'" | Where-Object { $_.CommandLine -like '*cadena_final.ps1*' })
}
function CadenaActiva { (Cadenas).Count -gt 0 }

if (-not (CadenaActiva)) {
    'La cadena no está corriendo: no se cierra nada.'
    exit 1
}
# Lo que va después de cadena_final.ps1 en su línea de comandos: los mismos argumentos para relanzarla.
$argumentos = ((Cadenas)[0].CommandLine -split 'cadena_final\.ps1', 2)[1].Trim().TrimStart('"', "'").Trim()
for ($vez = 1; ; $vez++) {
    while (CadenaActiva) { Start-Sleep -Seconds 30 }
    $ultima = Get-Content -Path $registro -Tail 1
    if ($vez -gt $Relanzar -or $ultima -notlike '*Se detiene: hay *') { break }
    Add-Content -Path $registro -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') Se relanza la cadena ($vez de $Relanzar): $argumentos"
    Start-Process pwsh -WindowStyle Hidden -WorkingDirectory (Get-Location) `
        -ArgumentList "-NoProfile -File pipeline\cadena_final.ps1 $argumentos"
    Start-Sleep -Seconds 60
}

Get-Process UnrealEditor, LiveCodingConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Get-Process EpicWebHelper -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '*UE_5.8*' } | Stop-Process -Force
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like '*progreso.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Add-Content -Path $registro -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') Unreal y el avance en vivo cerrados"
if ($Apagar) {
    shutdown /s /t $Espera /c "Termino la cadena del parqueadero. Para cancelar el apagado: shutdown /a"
    Add-Content -Path $registro -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') Apagado programado en $Espera s (codigo $LASTEXITCODE)"
    Start-Sleep -Seconds ($Espera + 60)
}
'Cerrado.'
