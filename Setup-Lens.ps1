# Lens one-step installer for Windows.
# Run in PowerShell (no admin needed):
#   irm https://raw.githubusercontent.com/unknownleaves/lens-translator/chatgpt/desktop-offline/Setup-Lens.ps1 | iex
# Installs Git, Python 3.11 and Ollama (via winget) if missing, downloads Lens,
# downloads a local vision model, and adds "Lens" shortcuts to the Desktop and Start menu.
# Safe to re-run: it repairs or updates an existing install.

$ErrorActionPreference = 'Stop'
$Repo    = 'https://github.com/unknownleaves/lens-translator.git'
$Branch  = 'chatgpt/desktop-offline'
$Install = Join-Path $env:LOCALAPPDATA 'Lens'

function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Winget-Install($id) {
    if (!(Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "winget is missing. Install 'App Installer' from the Microsoft Store, then run this again."
    }
    winget install --id $id -e --scope user --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) {
        # Some packages don't offer a per-user scope; retry with the default.
        winget install --id $id -e --accept-package-agreements --accept-source-agreements
    }
    Refresh-Path
}
function Find-Python {
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'),
        'C:\Program Files\Python311\python.exe'
    )
    foreach ($c in $candidates) { if (Test-Path $c) { return $c } }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $p = & py -3.11 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $p) { return $p.Trim() }
    }
    return $null
}
function Find-Ollama {
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $c = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
    if (Test-Path $c) { return $c }
    return $null
}

Write-Host "Lens installer - offline image translator" -ForegroundColor Green
Write-Host "Install folder: $Install"

# 1. Git
Step 'Checking Git'
if (!(Get-Command git -ErrorAction SilentlyContinue)) { Winget-Install 'Git.Git' }
if (!(Get-Command git -ErrorAction SilentlyContinue)) {
    $g = 'C:\Program Files\Git\cmd'
    if (Test-Path $g) { $env:Path += ";$g" } else { throw 'Git install did not complete. Close PowerShell, reopen it and run this again.' }
}

# 2. Python 3.11 (with Tkinter for the window)
Step 'Checking Python 3.11'
$Python = Find-Python
if (!$Python) { Winget-Install 'Python.Python.3.11'; $Python = Find-Python }
if (!$Python) { throw 'Python 3.11 install did not complete. Close PowerShell, reopen it and run this again.' }
Write-Host "Using $Python"

# 3. Ollama (runs the AI model locally)
Step 'Checking Ollama'
$Ollama = Find-Ollama
if (!$Ollama) { Winget-Install 'Ollama.Ollama'; $Ollama = Find-Ollama }
if (!$Ollama) { throw 'Ollama install did not complete. Close PowerShell, reopen it and run this again.' }

# 4. Download or update Lens
Step 'Downloading Lens'
if (Test-Path (Join-Path $Install '.git')) {
    git -C $Install fetch --no-tags origin $Branch
    git -C $Install checkout $Branch
    git -C $Install merge --ff-only "origin/$Branch"
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Could not fast-forward; keeping the current version.' }
} else {
    if (Test-Path $Install) { Remove-Item $Install -Recurse -Force }
    git clone --branch $Branch --single-branch $Repo $Install
    if ($LASTEXITCODE -ne 0) { throw 'Download from GitHub failed. Check your internet connection.' }
}

# 5. Python environment
Step 'Setting up Python environment'
$Venv = Join-Path $Install '.venv\Scripts\python.exe'
if (!(Test-Path $Venv)) {
    & $Python -m venv (Join-Path $Install '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
}
& $Venv -m pip install --disable-pip-version-check -q Pillow==11.3.0
if ($LASTEXITCODE -ne 0) { throw 'Installing Pillow failed.' }
& $Venv -c "import tkinter"
if ($LASTEXITCODE -ne 0) { throw 'Python is missing Tkinter. Reinstall Python 3.11 with the "tcl/tk" option ticked.' }

# 6. Pick a model that fits this PC and download it
Step 'Choosing the AI model'
$ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
$Model = if ($ramGB -ge 16) { 'qwen3-vl:8b-instruct' } else { 'qwen3-vl:4b-instruct' }
Write-Host "This PC has about $ramGB GB of memory -> using $Model"
Set-Content -Path (Join-Path $Install '.lens-model') -Value $Model -Encoding ascii

$env:OLLAMA_HOST = '127.0.0.1:11434'
try { Invoke-RestMethod http://127.0.0.1:11434/api/version -TimeoutSec 3 | Out-Null } catch {
    Start-Process -FilePath $Ollama -ArgumentList 'serve' -WindowStyle Hidden
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        try { Invoke-RestMethod http://127.0.0.1:11434/api/version -TimeoutSec 2 | Out-Null; $ready = $true; break } catch {}
    }
    if (!$ready) { throw 'Ollama did not start. Open the Ollama app once, then run this again.' }
}
Step "Downloading $Model (several GB - this can take a while the first time)"
& $Ollama pull $Model
if ($LASTEXITCODE -ne 0) { throw 'Model download failed. Check your internet connection and run this again.' }

# 7. Shortcuts
Step 'Creating shortcuts'
$Launcher = Join-Path $Install 'Start-Desktop.ps1'
$shell = New-Object -ComObject WScript.Shell
$targets = @(
    (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Lens.lnk'),
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'Lens.lnk')
)
foreach ($lnk in $targets) {
    $s = $shell.CreateShortcut($lnk)
    $s.TargetPath = 'powershell.exe'
    $s.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Launcher`""
    $s.WorkingDirectory = $Install
    $s.Description = 'Lens - offline image translator'
    $s.Save()
}

Write-Host "`nDone! Open Lens from the Desktop or Start menu shortcut." -ForegroundColor Green
Start-Process powershell.exe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Launcher`""
