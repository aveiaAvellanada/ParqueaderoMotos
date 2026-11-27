# Restaura en un clon nuevo todo lo que no va en git (grabaciones, assets de Unreal, Recursos, dataset, runs,
# modelo de voz del asistente), desde la Release respaldo-2026-11-26 de GitHub. Necesita `gh` con la sesión
# iniciada (gh auth login).
#
#   powershell -ExecutionPolicy Bypass -File RestaurarRespaldo.ps1
#   powershell -ExecutionPolicy Bypass -File RestaurarRespaldo.ps1 -Solo grabaciones_reales,unreal_content,recursos,runs
#   powershell -ExecutionPolicy Bypass -File RestaurarRespaldo.ps1 -BorrarTars
#   powershell -ExecutionPolicy Bypass -File RestaurarRespaldo.ps1 -Tag respaldo-2026-11-12   (el respaldo anterior)
#
# -Solo: nombres de los archivos sin extensión (ver las notas de la Release). Sin -Solo, baja todos (~6 GB).
# -BorrarTars: borra cada archivo de descarga_respaldo/ después de extraerlo.
param(
    [string[]]$Solo = @(),
    [switch]$BorrarTars,
    [string]$Tag = "respaldo-2026-11-26",
    [string]$Repo = "aveiaAvellanada/ParqueaderoMotos"
)
$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$descarga = Join-Path $raiz "descarga_respaldo"
New-Item -ItemType Directory -Force $descarga | Out-Null

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw "Falta GitHub CLI (gh): https://cli.github.com" }
$tar = Join-Path $env:SystemRoot "System32\tar.exe"
if (-not (Test-Path $tar)) { throw "Falta tar (viene con Windows 10 y 11)" }

function Nombre-Base([string]$archivo) { $archivo -replace '\.tar(\.zst)?$', '' }

Write-Host "Bajando la Release $Tag a $descarga ..."
$patrones = @("--pattern", "SHA256SUMS.txt")
if ($Solo.Count -gt 0) { foreach ($s in $Solo) { $patrones += @("--pattern", "$s.tar*") } }
else { $patrones += @("--pattern", "*.tar*") }
& gh release download $Tag --repo $Repo --dir $descarga --skip-existing @patrones
if ($LASTEXITCODE -ne 0) { throw "Falló gh release download" }

$sumas = @{}
foreach ($linea in Get-Content (Join-Path $descarga "SHA256SUMS.txt")) {
    if ($linea -match '^([0-9a-fA-F]{64})\s+\*?(.+)$') { $sumas[$Matches[2].Trim()] = $Matches[1].ToLower() }
}

$archivos = Get-ChildItem $descarga | Where-Object { $_.Name -match '\.tar(\.zst)?$' } | Sort-Object Name
if ($Solo.Count -gt 0) { $archivos = $archivos | Where-Object { $Solo -contains (Nombre-Base $_.Name) } }
if (($archivos | Where-Object { $_.Name -like "*.zst" }) -and -not ((& $tar --version) -match "zstd")) {
    throw "El tar de este Windows no abre .zst (hace falta Windows 11). Se puede extraer con 7-Zip o zstd."
}
foreach ($t in $archivos) {
    Write-Host "Comprobando $($t.Name) ..."
    $h = (Get-FileHash $t.FullName -Algorithm SHA256).Hash.ToLower()
    if ($sumas.ContainsKey($t.Name) -and $sumas[$t.Name] -ne $h) {
        throw "La suma de $($t.Name) no coincide: borrarlo de descarga_respaldo y volver a correr el script"
    }
    Write-Host "Extrayendo $($t.Name) en $raiz ..."
    & $tar -xf $t.FullName -C $raiz
    if ($LASTEXITCODE -ne 0) { throw "Falló tar con $($t.Name)" }
    if ($BorrarTars) { Remove-Item $t.FullName }
}

Write-Host ""
Write-Host "Listo. Faltan los entornos de Python (no van en el respaldo):"
Write-Host "  py -3.11 -m venv pipeline\.venv"
Write-Host "  pipeline\.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu132"
Write-Host "  pipeline\.venv\Scripts\python.exe -m pip install ultralytics opencv-python"
Write-Host "  asistente_voz\Instalar.bat   (el asistente de voz; el modelo de voz ya viene en el respaldo)"
Write-Host "Y en Unreal, activar 'Auto Start Server' del MCP o abrir con AbrirUnreal.bat (ver CLAUDE.md)."
