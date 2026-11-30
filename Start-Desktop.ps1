# Launches Lens Desktop (local vision model via Ollama - no API key).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$Python = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
if (!(Test-Path $Python)) { $Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe' }
if (!(Test-Path $Python)) {
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show('Lens is not set up yet. Run Setup-Lens.ps1 first.', 'Lens') | Out-Null
    exit 1
}
$ModelFile = Join-Path $PSScriptRoot '.lens-model'
if (!$env:LENS_MODEL -and (Test-Path $ModelFile)) { $env:LENS_MODEL = (Get-Content $ModelFile -Raw).Trim() }
$env:OLLAMA_HOST = '127.0.0.1:11434'
& $Python (Join-Path $PSScriptRoot 'desktop\app.py')
