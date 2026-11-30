"""Local web server for Lens Desktop.

Serves the Lens interface (index.html / styles.css / script.js from the repo root)
and a small JSON API that runs translations on the local vision model.
Listens on 127.0.0.1 only.
"""
import base64
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

import updater
import vision

ROOT = Path(__file__).resolve().parents[1]
STATIC = {"/": "index.html", "/index.html": "index.html", "/styles.css": "styles.css",
          "/script.js": "script.js", "/favicon.svg": "desktop/lens.svg"}
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}
MAX_BODY = 120 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 60_000_000

engine_lock = threading.Lock()   # the local model handles one job at a time
last_ping = time.monotonic()
progress = {"message": ""}


class Handler(BaseHTTPRequestHandler):
    server_version = "Lens"

    def log_message(self, *args):
        pass

    # ---- safety: only answer pages served from this machine -------------
    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _send(self, code, payload, ctype="application/json; charset=utf-8"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        global last_ping
        if not self._host_ok():
            return self._send(403, {"error": "Forbidden"})
        path = self.path.split("?")[0]
        last_ping = time.monotonic()
        if path in STATIC:
            f = ROOT / STATIC[path]
            if f.is_file():
                return self._send(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"))
            return self._send(404, {"error": "Not found"})
        if path == "/api/status":
            running = _engine_up()
            models = vision.installed_models() if running else []
            return self._send(200, {"lens": True, "engine": running, "models": models,
                                    "supported": list(vision.MODELS), "busy": engine_lock.locked(),
                                    "progress": progress["message"]})
        if path == "/api/ping":
            return self._send(200, {"ok": True})
        if path == "/api/update/check":
            try:
                current, latest = updater.check()
                return self._send(200, {"current": current, "latest": latest, "available": current != latest})
            except Exception as e:  # noqa: BLE001 - report any git problem to the UI
                return self._send(200, {"error": str(e)})
        return self._send(404, {"error": "Not found"})

    def do_POST(self):
        # The custom header can't be sent cross-site without a CORS preflight,
        # which this server never approves, so other websites can't call the API.
        if not self._host_ok() or self.headers.get("X-Lens") != "1":
            return self._send(403, {"error": "Forbidden"})
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            return self._send(413, {"error": "Request too large. Use fewer or smaller images."})
        try:
            body = json.loads(self.rfile.read(length))
        except ValueError:
            return self._send(400, {"error": "Bad request"})
        path = self.path.split("?")[0]
        if path == "/api/translate":
            return self._translate(body)
        if path == "/api/update/apply":
            try:
                updater.apply(body.get("expected", ""))
                return self._send(200, {"ok": True})
            except Exception as e:  # noqa: BLE001
                return self._send(200, {"error": str(e)})
        return self._send(404, {"error": "Not found"})

    def _translate(self, body):
        try:
            imgs = []
            for item in body.get("images", [])[:20]:
                raw = base64.b64decode(item["data"], validate=True)
                im = Image.open(io.BytesIO(raw))
                im.load()
                imgs.append(im)
            if not imgs:
                return self._send(400, {"error": "No images received."})
        except Exception:  # noqa: BLE001
            return self._send(400, {"error": "Couldn't read that image."})

        model = body.get("model") or (vision.installed_models() or [vision.MODELS[0]])[0]
        if not _engine_up() and not vision.start_engine():
            return self._send(503, {"error": "The local AI engine (Ollama) isn't running. Open Ollama, then try again."})
        with engine_lock:
            try:
                result = vision.translate_images(
                    imgs, model, style=body.get("style", "natural"),
                    quality=body.get("quality", "best"), combine=bool(body.get("combine")),
                    progress=lambda m: progress.update(message=m))
                return self._send(200, result)
            except Exception as e:  # noqa: BLE001
                return self._send(500, {"error": str(e)})
            finally:
                progress["message"] = ""


def _engine_up():
    try:
        vision.engine_status()
        return True
    except (OSError, ValueError):
        return False


def serve(port):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def seconds_since_ping():
    return time.monotonic() - last_ping
