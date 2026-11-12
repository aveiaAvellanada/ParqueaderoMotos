# Restaura en un clon nuevo todo lo que no va en git (grabaciones, assets de Unreal, Recursos, dataset, runs),
# desde la Release respaldo-2026-11-12 de GitHub. Necesita `gh` con la sesión iniciada (gh auth login).
#
#   powershell -ExecutionPolicy Bypass -File RestaurarRespaldo.ps1
#   powershell -ExecutionPolicy Bypass -File RestaurarRespaldo.ps1 -Solo grabaciones_reales,unreal_content,recursos,runs
#   powershell -ExecutionPolicy Bypass -File RestaurarRespaldo.ps1 -BorrarTars
#
# -Solo: nombres de los .tar sin extensión (ver las notas de la Release). Sin -Solo, baja todos (~8 GB).
# -BorrarTars: borra cada .tar de descarga_respaldo/ después de extraerlo.
param(
    [string[]]$Solo = @(),
    [switch]$BorrarTars,
    [string]$Tag = "respaldo-2026-11-12",
    [string]$Repo = "aveiaAvellanada/ParqueaderoMotos"
)
$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$descarga = Join-Path $raiz "descarga_respaldo"
New-Item -ItemType Directory -Force $descarga | Out-Null

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw "Falta GitHub CLI (gh): https://cli.github.com" }
if (-not (Get-Command tar -ErrorAction SilentlyContinue)) { throw "Falta tar (viene con Windows 10 y 11)" }

Write-Host "Bajando la Release $Tag a $descarga ..."
$patrones = @("--pattern", "SHA256SUMS.txt")
if ($Solo.Count -gt 0) { foreach ($s in $Solo) { $patrones += @("--pattern", "$s.tar") } }
else { $patrones += @("--pattern", "*.tar") }
& gh release download $Tag --repo $Repo --dir $descarga --skip-existing @patrones
if ($LASTEXITCODE -ne 0) { throw "Falló gh release download" }

$sumas = @{}
foreach ($linea in Get-Content (Join-Path $descarga "SHA256SUMS.txt")) {
    if ($linea -match '^([0-9a-fA-F]{64})\s+\*?(.+)$') { $sumas[$Matches[2].Trim()] = $Matches[1].ToLower() }
}

$tars = Get-ChildItem $descarga -Filter *.tar | Sort-Object Name
if ($Solo.Count -gt 0) { $tars = $tars | Where-Object { $Solo -contains $_.BaseName } }
foreach ($t in $tars) {
    Write-Host "Comprobando $($t.Name) ..."
    $h = (Get-FileHash $t.FullName -Algorithm SHA256).Hash.ToLower()
    if ($sumas.ContainsKey($t.Name) -and $sumas[$t.Name] -ne $h) {
        throw "La suma de $($t.Name) no coincide: borrarlo de descarga_respaldo y volver a correr el script"
    }
    Write-Host "Extrayendo $($t.Name) en $raiz ..."
    & tar -xf $t.FullName -C $raiz
    if ($LASTEXITCODE -ne 0) { throw "Falló tar con $($t.Name)" }
    if ($BorrarTars) { Remove-Item $t.FullName }
}

Write-Host ""
Write-Host "Listo. Falta el entorno de Python (no va en el respaldo):"
Write-Host "  py -3.11 -m venv pipeline\.venv"
Write-Host "  pipeline\.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu132"
Write-Host "  pipeline\.venv\Scripts\python.exe -m pip install ultralytics opencv-python"
Write-Host "Y en Unreal, activar 'Auto Start Server' del MCP o abrir con AbrirUnreal.bat (ver CLAUDE.md)."
