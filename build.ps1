#Requires -Version 5.1
<#
.SYNOPSIS
    Build a self-contained TileSage Windows app with PyInstaller.

.DESCRIPTION
    Produces dist\TileSage\TileSage.exe - a "onedir" bundle: the exe plus an
    _internal folder containing Python, your code and every dependency. The
    target machine needs no Python install. Distribute by zipping dist\TileSage.

.EXAMPLE
    .\build.ps1
#>

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
Set-Location $root

# Run a native command; judge success by exit code (don't let stderr progress
# text trip $ErrorActionPreference = "Stop").
function Invoke-Native([scriptblock]$Command, [string]$What) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { & $Command } finally { $ErrorActionPreference = $previous }
    if ($LASTEXITCODE -ne 0) { throw "$What failed (exit $LASTEXITCODE)" }
}

# 1. Gate on the test suite.
Write-Host "[build] running tests..." -ForegroundColor Cyan
Invoke-Native { uv run python -m unittest discover -s tests } "tests"
Write-Host "[build] tests passed" -ForegroundColor Green

# 2. Clean previous output.
foreach ($d in @("build", "dist", ".build")) {
    $p = Join-Path $root $d
    if (Test-Path $p) { Remove-Item $p -Recurse -Force }
}

# 3. Bundle with PyInstaller (uses TileSage.spec).
Write-Host "[build] running PyInstaller (first build can take a few minutes)..." -ForegroundColor Cyan
Invoke-Native { uv run --extra dev pyinstaller --noconfirm TileSage.spec } "pyinstaller"

# 4. Report.
$out = Join-Path $root "dist\TileSage"
$exe = Join-Path $out "TileSage.exe"
if (Test-Path $exe) {
    Write-Host "[build] done -> $exe" -ForegroundColor Green
    Write-Host "[build] zip and distribute the whole folder: $out" -ForegroundColor Green
}
else {
    throw "build finished but $exe was not found"
}
