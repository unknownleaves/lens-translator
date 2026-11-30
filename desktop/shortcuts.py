"""Repair Windows shortcuts without reinstalling Python or AI models."""
from pathlib import Path
import os
import sys
import subprocess
from theme import icon

def repair():
    if sys.platform != "win32":
        return
    root = Path(__file__).resolve().parents[1]
    pythonw = root / ".venv" / "Scripts" / "pythonw.exe"
    if not pythonw.is_file():
        raise RuntimeError("Lens virtual environment is missing pythonw.exe.")
    iconfile = root / "desktop" / "lens.ico"
    icon(256).save(iconfile, sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
    script = r"""
$ErrorActionPreference='Stop'
$w=New-Object -ComObject WScript.Shell
foreach ($folder in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))) {
    $s=$w.CreateShortcut((Join-Path $folder 'Lens.lnk'))
    $s.TargetPath=$env:LENS_SHORTCUT_PYTHON
    $s.Arguments='"'+$env:LENS_SHORTCUT_APP+'"'
    $s.WorkingDirectory=$env:LENS_SHORTCUT_ROOT
    $s.IconLocation=$env:LENS_SHORTCUT_ICON+',0'
    $s.Description='Lens Desktop - Offline Image Translator'
    $s.Save()
}
"""
    env=os.environ.copy()
    env.update(LENS_SHORTCUT_PYTHON=str(pythonw), LENS_SHORTCUT_APP=str(root/"desktop"/"app.py"), LENS_SHORTCUT_ROOT=str(root), LENS_SHORTCUT_ICON=str(iconfile))
    subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],env=env,check=True,capture_output=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))

if __name__ == "__main__":
    repair()
