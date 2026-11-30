import sys
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vision  # noqa: E402


def striped(w, h, pitch=60, bar=30):
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    for y in range(40, h, pitch):
        d.rectangle((40, y, w - 40, y + bar), fill="black")
    return im


class VisionTests(unittest.TestCase):
    def test_fit_limits_size(self):
        im = vision.fit(Image.new("RGB", (6000, 4000)))
        self.assertLessEqual(max(im.size), vision.MAX_EDGE)
        self.assertLessEqual(im.width * im.height, vision.MAX_PIXELS * 1.01)

    def test_normal_image_is_one_tile(self):
        self.assertEqual(len(vision.tiles(striped(1000, 1400))), 1)

    def test_tall_image_cuts_only_in_gaps(self):
        im = striped(800, 5000)
        step = int(800 * vision.TILE_ASPECT)
        top = 0
        while im.height - top > step * 1.25:
            cut = vision.quiet_row(im, top + step, int(step * 0.18))
            self.assertGreaterEqual((cut - 40) % 60, 30, f"cut at {cut} goes through text")
            top = cut
        self.assertGreater(len(vision.tiles(im)), 1)

    def test_chunks_keep_paragraphs(self):
        text = "\n\n".join(["x" * 900] * 6)
        chunks = vision._chunks(text)
        self.assertGreater(len(chunks), 1)
        self.assertEqual("\n\n".join(chunks), text)

    def test_merge_detection(self):
        det = vision._merge_detection([
            {"has_text": True, "language": "Korean", "language_native": "한국어", "language_code": "KO",
             "script": "Hangul", "confidence": 0.9, "other_languages": ["English"], "original_text": "안녕하세요 여러분"},
            {"has_text": True, "language": "Korean", "language_native": "한국어", "language_code": "ko",
             "script": "Hangul", "confidence": 0.7, "other_languages": [], "original_text": "네"},
            {"has_text": False, "original_text": ""},
        ])
        self.assertEqual(det["language"], "Korean")
        self.assertEqual(det["language_code"], "ko")
        self.assertAlmostEqual(det["confidence"], 0.8)
        self.assertEqual(det["other_languages"], ["English"])

    def test_no_text(self):
        self.assertIsNone(vision._merge_detection([{"has_text": False, "original_text": ""}]))


if __name__ == "__main__":
    unittest.main()
