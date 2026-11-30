$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:Path = "C:\Program Files\Tesseract-OCR;$env:Path"
$env:TESSDATA_PREFIX = Join-Path $PSScriptRoot 'desktop\tessdata'
& .\.venv\Scripts\python.exe desktop/app.py
if ($LASTEXITCODE -ne 0) { throw "Lens exited with $LASTEXITCODE" }
