# Vigila el editor mientras corre capturar_dataset.py: mantiene despierto el equipo y, si Unreal se minimiza, lo restaura
# sin quitar el foco y anota la hora. Cada 5 minutos anota la temperatura de la GPU y la velocidad del ventilador.
# Con el editor minimizado las capturas salen con la exposición desajustada, así que las escenas de esas horas hay que
# revisarlas (compararlas con el log de la generación).
# Con -Proceso vigila mientras corre otro script de Python (p. ej. verificar_demo.py, que también necesita el editor).
# Uso: pwsh -File pipeline\vigilar_editor.ps1 dataset\crudo_restauraciones.txt [dataset\crudo_temperaturas.txt] [-Proceso capturar_dataset.py]
param([string]$registro, [string]$temperaturas = 'dataset\crudo_temperaturas.txt', [string]$Proceso = 'capturar_dataset.py')

Add-Type -Namespace Vigilancia -Name Ventanas -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int n);
[DllImport("user32.dll")] public static extern bool IsIconic(System.IntPtr h);
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint estado);
'@

# Mientras este proceso viva, Windows no suspende el equipo ni apaga la pantalla. No cambia ninguna configuración.
[void][Vigilancia.Ventanas]::SetThreadExecutionState([uint32]"0x80000003")    # ES_CONTINUOUS | SYSTEM | DISPLAY

function Capturando {
    @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*$Proceso*" }).Count -gt 0
}

Start-Sleep -Seconds 30
$vueltas = 0
while (Capturando) {
    if ($vueltas++ % 30 -eq 0) {
        Add-Content -Path $temperaturas -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $(nvidia-smi --query-gpu=temperature.gpu,fan.speed --format=csv,noheader)"
    }
    $editor = Get-Process UnrealEditor -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like 'ParqueaderoMotos*' }
    if ($editor -and [Vigilancia.Ventanas]::IsIconic($editor.MainWindowHandle)) {
        [void][Vigilancia.Ventanas]::ShowWindow($editor.MainWindowHandle, 4)    # SW_SHOWNOACTIVATE
        Add-Content -Path $registro -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') editor restaurado"
    }
    Start-Sleep -Seconds 10
}
