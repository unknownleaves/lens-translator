# Run from the repository root. Requires Python 3.
param([int]$Port = 8765)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Command py -ErrorAction SilentlyContinue) {
    $python = 'py'
    $prefix = @('-3')
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $python = 'python'
    $prefix = @()
} else {
    throw 'Install Python 3 from python.org or winget install Python.Python.3.13, then reopen PowerShell.'
}
Write-Host "Open http://127.0.0.1:$Port in your browser. Press Ctrl+C to stop."
& $python @prefix -m http.server $Port --bind 127.0.0.1
if ($LASTEXITCODE -ne 0) { throw "Server exited with code $LASTEXITCODE" }
