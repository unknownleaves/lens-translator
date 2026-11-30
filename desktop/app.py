"""Lens Desktop launcher.

Starts the local Lens server and opens the interface in its own app window
(Microsoft Edge or Chrome "app mode": no tabs or address bar). Lens quits when
that window is closed. Opening Lens again while it's running just brings up
another window on the same server.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server   # noqa: E402
import vision   # noqa: E402

PORTS = range(8765, 8776)
DATA = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Lens"
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def running_instance():
    for port in PORTS:
        try:
            with _opener.open(f"http://127.0.0.1:{port}/api/status", timeout=0.5) as r:
                if json.load(r).get("lens"):
                    return port
        except (OSError, ValueError):
            continue
    return None


def start_server():
    for port in PORTS:
        try:
            server.serve(port)
            return port
        except OSError:
            continue
    raise RuntimeError("No free local port for Lens (8765-8775).")


def find_browser():
    candidates = []
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            candidates += [Path(base) / "Microsoft/Edge/Application/msedge.exe",
                           Path(base) / "Google/Chrome/Application/chrome.exe"]
    for c in candidates:
        if c.is_file():
            return str(c)
    for name in ("msedge", "google-chrome", "chromium", "chromium-browser", "chrome"):
        exe = shutil.which(name)
        if exe:
            return exe
    return None


def open_window(url):
    """Open an app-style window. Returns the browser process, or None if we fell back."""
    exe = find_browser()
    if not exe:
        webbrowser.open(url)
        return None
    profile = DATA / "window-profile"
    profile.mkdir(parents=True, exist_ok=True)
    return subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={profile}",
                             "--window-size=1440,920", "--no-first-run",
                             "--no-default-browser-check", "--disable-features=Translate"])


def repair_shortcuts():
    try:
        import shortcuts
        shortcuts.repair()
    except Exception:  # noqa: BLE001 - shortcuts are a convenience only
        pass


def main():
    port = running_instance()
    if port:
        open_window(f"http://127.0.0.1:{port}/")
        return
    port = start_server()
    threading.Thread(target=vision.start_engine, daemon=True).start()
    threading.Thread(target=repair_shortcuts, daemon=True).start()
    proc = open_window(f"http://127.0.0.1:{port}/")
    # Quit once the window is closed and the page has stopped checking in,
    # but never in the middle of a translation.
    while True:
        time.sleep(2)
        window_gone = proc is None or proc.poll() is not None
        idle = server.seconds_since_ping() > (20 if proc is not None else 90)
        if window_gone and idle and not server.engine_lock.locked():
            break


if __name__ == "__main__":
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("unknownleaves.Lens")
        except Exception:  # noqa: BLE001
            pass
    main()
