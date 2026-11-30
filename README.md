# Lens — Image to English Translator

## Lens Desktop for Windows (free, offline, no API key)

Open **PowerShell** (Start menu → type "PowerShell") and paste:

```powershell
irm https://raw.githubusercontent.com/unknownleaves/lens-translator/chatgpt/desktop-offline/Setup-Lens.ps1 | iex
```

This installs everything it needs (Git, Python 3.11, Ollama and a local AI vision model), puts Lens in `%LOCALAPPDATA%\Lens`, and adds a **Lens** shortcut to your Desktop and Start menu. The first run downloads several GB. After that, translation runs entirely on your PC. Updates: click **Check for updates** in the app, or run the same command again.

Needs Windows 10/11 and at least 8 GB of RAM (16 GB+ uses the larger, more accurate model).

---

## Web version (uses an Anthropic API key)

Translate text in any image into English. Lens uses Claude's vision model to read the text directly from the image, identify the language (including closely related ones), and translate it in context.

## Features

- Paste (Ctrl+V), drag-and-drop, or browse to add up to 20 images
- Automatic language detection with a confidence score
- Original text kept in its own script (right-to-left scripts supported)
- Natural or close-to-original translation styles
- "Treat as pages of one document" mode for multi-page letters or long screenshots
- Translator's notes for idioms, cultural references and unclear text
- Copy one translation or all of them at once

## Using it

1. Open the site.
2. Click **⚙ Settings** and paste your Anthropic API key (get one at https://console.anthropic.com).
3. Add images and press **Translate**.

Your API key is sent to Anthropic. Optional persistence stores it unencrypted in browser localStorage; do not enable on shared devices. It is never saved in this repository. Each visitor uses their own key.

## Files

| File | Purpose |
| --- | --- |
| `index.html` | Page structure |
| `styles.css` | Look and layout (light and dark mode) |
| `script.js` | Image handling, calls to Claude, and showing results |

## Hosting

The site is plain HTML, CSS and JavaScript with no build step, so it runs on GitHub Pages as-is. Every change pushed to the `main` branch is published automatically within a minute or two.

## Windows local testing

Clone this branch, install Python 3, and run `powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\Start-Lens.ps1` from the repository root. Open http://127.0.0.1:8765. No administrator rights are required. Stop the server with Ctrl+C.

## Regression tests

With Node.js 22 or newer, run `node --check script.js` and `node --test tests/response.test.cjs` from the repository root.

## Remaining work

Move API credentials behind a local or authenticated backend; verify available model IDs against Anthropic; add browser integration tests, cancellation, retry-only-failed behavior and performance benchmarks. Browser direct API access remains enabled for compatibility. Live translation requires a valid API key and incurs provider charges. No native executable is built.
