# Lens — Image to English Translator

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

Your API key is stored only in your own browser and is sent only to Anthropic. It is never saved in this repository. Each visitor uses their own key.

## Files

| File | Purpose |
| --- | --- |
| `index.html` | Page structure |
| `styles.css` | Look and layout (light and dark mode) |
| `script.js` | Image handling, calls to Claude, and showing results |

## Hosting

The site is plain HTML, CSS and JavaScript with no build step, so it runs on GitHub Pages as-is. Every change pushed to the `main` branch is published automatically within a minute or two.
