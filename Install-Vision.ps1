param([ValidateSet('qwen3-vl:8b-instruct','qwen3-vl:4b-instruct')][string]$Model = 'qwen3-vl:8b-instruct')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if (!$ollama) {
    winget install --id Ollama.Ollama -e --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw 'Ollama installation failed.' }
    $env:Path += ";$env:LOCALAPPDATA\Programs\Ollama"
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
}
if (!$ollama) { throw 'Reopen PowerShell and rerun Install-Vision.ps1.' }
if (!(Test-Path .\.venv\Scripts\python.exe)) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 is required.' }
}
& .\.venv\Scripts\python.exe -m pip install Pillow==11.3.0
if ($LASTEXITCODE -ne 0) { throw 'Pillow setup failed.' }
try { Invoke-RestMethod http://127.0.0.1:11434/api/version -TimeoutSec 3 | Out-Null } catch {
    Start-Process -FilePath $ollama.Source -ArgumentList 'serve' -WindowStyle Hidden
    $ready = $false
    for ($i=0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        try { Invoke-RestMethod http://127.0.0.1:11434/api/version -TimeoutSec 2 | Out-Null; $ready = $true; break } catch {}
    }
    if (!$ready) { throw 'Ollama server did not start.' }
}
$env:OLLAMA_HOST = '127.0.0.1:11434'
& $ollama.Source pull $Model
if ($LASTEXITCODE -ne 0) { throw 'Model download failed.' }
& .\.venv\Scripts\python.exe -m compileall -q desktop
if ($LASTEXITCODE -ne 0) { throw 'Syntax checks failed.' }
$env:LENS_MODEL = $Model
& .\.venv\Scripts\python.exe desktop/app.py
