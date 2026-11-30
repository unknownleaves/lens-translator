# Lens Desktop

See the main [README](../README.md) for installation.

`app.py` starts `server.py` on 127.0.0.1 (ports 8765–8775) and opens the shared Lens interface in an Edge or Chrome app window. The page detects the local server and offers the on-device engine. Translation requests go to `vision.py`, which talks to Ollama on 127.0.0.1:11434.

The server only answers requests addressed to `127.0.0.1`/`localhost`, and API calls must carry an `X-Lens: 1` header, which other websites can't send. Lens quits when its window is closed (unless a translation is still running).
