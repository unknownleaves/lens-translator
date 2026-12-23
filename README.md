# Lens — Image to English Translator

> **Lens is not open source. All rights reserved.** You need the owner's written permission before you use, share or sell it. To ask, [open an issue](https://github.com/unknownleaves/lens-translator/issues). See [LICENSE](LICENSE).

Read the text in any image and get it in English. Lens identifies the language (including close relatives like Spanish/Portuguese or Serbian/Croatian), keeps the original in its own script, and translates it in context.

Lens comes in two forms that share the same interface:

| | **Lens Desktop** (Windows) | **Lens Web** |
| --- | --- | --- |
| Engine | AI model running on your PC (Qwen3-VL via Ollama) | Claude API |
| Cost | Free | Pay-per-use API key |
| Privacy | Images never leave your PC | Images sent to Anthropic |
| Internet | Only for setup and updates | Required |
| Images per batch | Up to 200 | Up to 20 |

The desktop app can also switch to the Claude API in **⚙ Settings** when you want the highest accuracy on a hard image.

## Install Lens Desktop

Open **PowerShell** (Start menu → type "PowerShell") and paste:

```powershell
irm https://raw.githubusercontent.com/unknownleaves/lens-translator/main/Setup-Lens.ps1 | iex
```

The installer sets up Git, Python 3.11 and Ollama if they're missing, installs Lens to `%LOCALAPPDATA%\Lens`, downloads the vision model that suits your PC (8B with 16 GB+ RAM, otherwise 4B), and adds a **Lens** shortcut to the Desktop and Start menu. The first run downloads several GB.

Requirements: Windows 10/11, 8 GB RAM minimum (16 GB+ recommended). A graphics card makes translation much faster but isn't required.

**Updating:** click **Check for updates** in the top bar, or run the install command again.

## Features

- Paste (Ctrl+V), drag-and-drop or browse to add images
- Automatic language detection with a confidence score
- Two-step accuracy mode: reads the text exactly first, then translates it with the image as context
- Long screenshots, webtoons and receipts are split only at blank gaps between lines, never through text
- "Treat as pages of one document" for multi-page letters, so sentences carry across pages
- Natural or close-to-original translation styles
- Translator's notes for idioms, cultural references and doubtful readings
- Copy one translation or all of them

## How it's built

| Path | Purpose |
| --- | --- |
| `index.html`, `styles.css`, `script.js` | The interface (used by both the website and the desktop app) |
| `desktop/app.py` | Desktop launcher: starts the local server and opens Lens in its own window |
| `desktop/server.py` | Local-only web server and translation API (127.0.0.1) |
| `desktop/vision.py` | Local vision pipeline: sizing, tiling, transcription and translation |
| `desktop/updater.py` | Fast-forward updates from this repository |
| `desktop/shortcuts.py` | Desktop and Start menu shortcuts with the Lens icon |
| `Setup-Lens.ps1` | One-step Windows installer |
| `Start-Desktop.ps1` | Fallback launcher |

## Tests

```bash
node --test tests/response.test.cjs
python -m unittest discover -s desktop -p "test_*.py"
```

## Licence

Copyright © 2026 unknownleaves. All rights reserved. Lens is proprietary software. Using, copying, changing, sharing or selling it needs the owner's written permission, and unauthorised use may lead to legal action: see [LICENSE](LICENSE). Third-party components keep their own licences.
