import tempfile
import unittest
from pathlib import Path
from engine import collect

class QueueTests(unittest.TestCase):
    def test_large_batch_and_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / f"{i}.png" for i in range(501)]
            for p in paths:
                p.touch()
            self.assertEqual(list(collect(paths + paths)), [p.resolve() for p in paths])
    def test_unsupported_and_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "test.txt"
            p.touch()
            self.assertEqual(list(collect([p, Path(folder)/"missing.png"])), [])

if __name__ == "__main__":
    unittest.main()
