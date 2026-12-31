"""araclar/esitle.py girdi ve bosluk denetimleri."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import esitle


class TestBosluk(unittest.TestCase):
    def test_gecerli(self) -> None:
        esitle.bosluk_dogrula([[0, 0.3], [4, 0.5]], 10)
        esitle.bosluk_dogrula([], 1)

    def test_hatalar(self) -> None:
        for bosluk in ([[9, 0.3]], [[4, 0.3], [2, 0.3]], [[2, 0.3], [2, 0.1]], [[1, 0]], [[-1, 0.2]], [[1.5, 0.2]], [[1]]):
            with self.subTest(bosluk=bosluk):
                with self.assertRaises(SystemExit):
                    esitle.bosluk_dogrula(bosluk, 10)


class TestGirdi(unittest.TestCase):
    def test_sira_ve_wav_korumasi(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d)
            (kok / "seslendirme").mkdir()
            with self.assertRaises(SystemExit):
                esitle.seslendirme_girdisi("v", kok)
            (kok / "seslendirme/v.wav").write_bytes(b"x")
            with self.assertRaises(SystemExit) as cm:
                esitle.seslendirme_girdisi("v", kok)
            self.assertIn(".flac", str(cm.exception))
            (kok / "seslendirme/v.flac").write_bytes(b"x")
            self.assertEqual(esitle.seslendirme_girdisi("v", kok).name, "v.flac")
            (kok / "seslendirme/v.mp3").write_bytes(b"x")
            self.assertEqual(esitle.seslendirme_girdisi("v", kok).name, "v.mp3")


if __name__ == "__main__":
    unittest.main()
