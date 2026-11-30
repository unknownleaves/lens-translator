$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Check-Native { if ($LASTEXITCODE -ne 0) { throw "Command failed: $LASTEXITCODE" } }
if (!(Get-Command py -ErrorAction SilentlyContinue)) { throw 'Install Python 3.11 (winget install --id Python.Python.3.11 -e), then reopen PowerShell.' }
& py -3.11 --version
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Python 3.11 runtime missing. Installing required runtime...'
    winget install --id Python.Python.3.11 -e --accept-package-agreements --accept-source-agreements
    Check-Native
    & py -3.11 --version
    if ($LASTEXITCODE -ne 0) { throw 'Python installation requires a new PowerShell session. Reopen PowerShell and rerun Install-Desktop.ps1.' }
}
$Tess = 'C:\Program Files\Tesseract-OCR\tesseract.exe'
if (!(Test-Path $Tess)) {
    winget install --id UB-Mannheim.TesseractOCR -e --accept-package-agreements --accept-source-agreements
    Check-Native
}
if (!(Test-Path $Tess)) { throw 'Tesseract not found at expected path. Install it in C:\Program Files\Tesseract-OCR.' }
$env:Path = "$(Split-Path $Tess);$env:Path"
py -3.11 -m venv .venv
Check-Native
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $Python -m pip install -r desktop/requirements.txt
Check-Native
$Data = Join-Path $PSScriptRoot 'desktop\tessdata'
New-Item -ItemType Directory -Force $Data | Out-Null
foreach ($Lang in @('eng','spa','fra','deu','ita','por','ara','rus','jpn','chi_sim','heb','kor')) {
    $Target = Join-Path $Data "$Lang.traineddata"
    if (!(Test-Path $Target)) {
        Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$Lang.traineddata" -OutFile "$Target.tmp"
        Move-Item "$Target.tmp" $Target -Force
    }
}
$env:TESSDATA_PREFIX = $Data
& $Python -m unittest discover -s desktop -p 'test_*.py'
Check-Native
& $Python desktop/app.py
Check-Native
