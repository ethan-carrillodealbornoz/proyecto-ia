<#
.SYNOPSIS
    Genera el ejecutable de Jarvis Pro con PyInstaller (onefile).

.DESCRIPTION
    Empaqueta src/jarvis_pro/main.py en dist\JarvisPro.exe incluyendo:
      - El frontend local de la consola IA (web/) como datos empaquetados en
        jarvis_pro/ai_console/web (lo resuelve console_window._resolve_web_dir()
        via sys._MEIPASS).
      - Los binarios nativos de pywinpty (_winpty.pyd, conpty.dll, winpty.dll)
        junto a winpty-agent.exe y OpenConsole.exe dentro de winpty/, porque
        _winpty.pyd carga conpty.dll/winpty.dll desde SU propio directorio
        (LoadLibraryExA) y winpty.dll busca winpty-agent.exe a su lado.

    Uso (desde la raiz del repositorio):
        .\build_exe.ps1              # build final --windowed
        .\build_exe.ps1 -Console    # build de depuracion con consola (--check visible)

.NOTES
    Requiere el .venv local del repositorio (Python + PyInstaller + deps).
    PowerShell 5.1+.
#>

[CmdletBinding()]
param(
    # Build con consola adjunta: util para depurar y para probar `--check`.
    [switch]$Console,

    # Nombre del ejecutable (por defecto JarvisPro).
    [string]$Name = "JarvisPro"
)

$ErrorActionPreference = "Stop"

$Root       = $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$Entry      = Join-Path $Root "src\jarvis_pro\main.py"
$WebDir     = Join-Path $Root "src\jarvis_pro\ai_console\web"
$DistPath   = Join-Path $Root "dist"
$WorkPath   = Join-Path $Root "build"

if (-not (Test-Path -LiteralPath $VenvPython)) {
    throw "No existe el .venv local: $VenvPython"
}
if (-not (Test-Path -LiteralPath $Entry)) {
    throw "No existe el punto de entrada: $Entry"
}
if (-not (Test-Path -LiteralPath $WebDir)) {
    throw "No existe el frontend: $WebDir"
}

# Ruta del paquete winpty dentro del .venv (los binarios van junto al .pyd).
$WinptyDir = (& $VenvPython -c "import winpty, os; print(os.path.dirname(winpty.__file__))") |
    Select-Object -Last 1
if (-not $WinptyDir -or -not (Test-Path -LiteralPath $WinptyDir)) {
    throw "No se pudo resolver la ruta del paquete winpty."
}
foreach ($bin in @("winpty-agent.exe", "OpenConsole.exe", "conpty.dll", "winpty.dll")) {
    if (-not (Test-Path -LiteralPath (Join-Path $WinptyDir $bin))) {
        throw "Falta $bin en $WinptyDir"
    }
}

$modeFlag = if ($Console) { "--console" } else { "--windowed" }

$pyArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--onefile",
    $modeFlag,
    "--name", $Name,
    "--distpath", $DistPath,
    "--workpath", $WorkPath,
    "--specpath", $Root,
    # Frontend local de la consola IA (CSP 'self', sin CDN).
    "--add-data", "$WebDir;jarvis_pro\ai_console\web",
    # Binarios nativos de pywinpty: .pyd + .dll -> winpty/ (junto al .pyd).
    "--collect-binaries", "winpty",
    # Agentes que winpty.dll busca en su propio directorio.
    "--add-binary", "$WinptyDir\winpty-agent.exe;winpty",
    "--add-binary", "$WinptyDir\OpenConsole.exe;winpty",
    $Entry
)

Write-Host "==> PyInstaller ($modeFlag, onefile) -> $Name"
& $VenvPython @pyArgs
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller fallo con codigo $LASTEXITCODE"
}

$Exe = Join-Path $DistPath "$Name.exe"
if (-not (Test-Path -LiteralPath $Exe)) {
    throw "No se encontro el ejecutable esperado: $Exe"
}

$sizeMb = [math]::Round((Get-Item -LiteralPath $Exe).Length / 1MB, 1)
Write-Host "==> OK: $Exe ($sizeMb MB)"