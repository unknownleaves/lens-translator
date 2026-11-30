"""Local image translation engine. No cloud calls during inference."""
from pathlib import Path
import os
os.environ.setdefault("OMP_THREAD_LIMIT", "2")
LANGUAGES = {"Spanish": ("spa", "es"), "French": ("fra", "fr"), "German": ("deu", "de"), "Italian": ("ita", "it"), "Portuguese": ("por", "pt"), "English": ("eng", "en"), "Arabic": ("ara", "ar"), "Russian": ("rus", "ru"), "Japanese": ("jpn", "ja"), "Chinese (simplified)": ("chi_sim", "zh"), "Hebrew": ("heb", "he"), "Korean": ("kor", "ko")}
EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
def collect(paths):
    seen = set()
    for path in paths:
        p = Path(path).resolve()
        if p.suffix.lower() in EXTENSIONS and p.is_file() and p not in seen:
            seen.add(p)
            yield p

def prepare_language(language, download=False):
    import pytesseract
    import argostranslate.package as package
    import argostranslate.translate as translate
    ocr, code = LANGUAGES[language]
    if ocr not in pytesseract.get_languages():
        raise RuntimeError(f"Missing Tesseract language data: {ocr}. See desktop README.")
    if code == "en":
        return ocr, lambda text: text
    def find():
        languages = translate.get_installed_languages()
        source = next((x for x in languages if x.code == code), None)
        target = next((x for x in languages if x.code == "en"), None)
        return source.get_translation(target) if source and target else None
    model = find()
    if model is None and download:
        package.update_package_index()
        candidate = next((p for p in package.get_available_packages() if p.from_code == code and p.to_code == "en"), None)
        if candidate is None:
            raise RuntimeError("No direct English translation package is available for this language.")
        package.install_from_path(candidate.download())
        model = find()
    if model is None:
        raise RuntimeError("Translation pack not installed. Select Download language pack first.")
    return ocr, model.translate

def translate_image(path, ocr, translate):
    import pytesseract
    from PIL import Image, ImageOps
    if Path(path).stat().st_size > 100 * 1024 * 1024:
        raise ValueError("File exceeds 100 MB safety limit.")
    with Image.open(path) as source:
        if source.width * source.height > 40_000_000:
            raise ValueError("Image exceeds 40 megapixels; split or resize it.")
        image = ImageOps.exif_transpose(source).convert("RGB")
        text = ""
        errors = []
        for attempt in range(3):
            try:
                if attempt == 0:
                    candidate, mode = image, 3
                elif attempt == 1:
                    candidate, mode = ImageOps.autocontrast(ImageOps.grayscale(image)), 11
                else:
                    candidate = ImageOps.autocontrast(ImageOps.grayscale(image))
                    if candidate.width * candidate.height <= 10_000_000:
                        candidate = candidate.resize((candidate.width * 2, candidate.height * 2), Image.Resampling.LANCZOS)
                    mode = 6
                text = pytesseract.image_to_string(candidate, lang=ocr, config=f"--psm {mode}", timeout=60).strip()
                if text:
                    break
            except RuntimeError as exc:
                errors.append(str(exc))
        if not text:
            raise ValueError("OCR failed: " + ("; ".join(errors) if errors else "No readable text after three attempts. Try cropping to the text."))
    try:
        english = translate(text)
        if not isinstance(english, str) or not english.strip():
            raise ValueError("Empty translation")
    except Exception as exc:
        raise RuntimeError(f"Translation failed after OCR succeeded: {exc}") from exc
    return text, english
