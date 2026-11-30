"""Repair Windows shortcuts without reinstalling Python or AI models."""
from pathlib import Path
import os
import sys
import subprocess
from PIL import Image, ImageDraw


def icon(size=256):
    # Matches desktop/lens.svg: dark rounded square, orange half-filled ring.
    s = 4  # supersample for smooth edges
    im = Image.new("RGBA", (256 * s, 256 * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 256 * s - 1, 256 * s - 1), radius=56 * s, fill="#1d1b16")
    box = (56 * s, 56 * s, 200 * s, 200 * s)
    d.pieslice(box, -90, 90, fill="#fb7a3c")
    d.ellipse(box, outline="#fb7a3c", width=20 * s)
    return im.resize((size, size), Image.Resampling.LANCZOS)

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
    $s.Description='Lens - offline image translator'
    $s.Save()
}
"""
    env=os.environ.copy()
    env.update(LENS_SHORTCUT_PYTHON=str(pythonw), LENS_SHORTCUT_APP=str(root/"desktop"/"app.py"), LENS_SHORTCUT_ROOT=str(root), LENS_SHORTCUT_ICON=str(iconfile))
    subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],env=env,check=True,capture_output=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))

if __name__ == "__main__":
    repair()
