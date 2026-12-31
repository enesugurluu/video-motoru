"""araclar/esitle.py girdi ve bosluk denetimleri."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import esitle


class TestBosluk(unittest.TestCase):
    def test_gecerli(self) -> None:
        esitle.bosluk_dogrula([[0, 0.3], [4, 0.5]], 10)
        esitle.bosluk_dogrula([], 1)

    def test_hatalar(self) -> None:
        for bosluk in ([[9, 0.3]], [[4, 0.3], [2, 0.3]], [[2, 0.3], [2, 0.1]], [[1, 0]], [[-1, 0.2]], [[1.5, 0.2]], [[1]],
                       [[True, 0.2]], [[0, float("nan")]], [[0, float("inf")]]):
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


class TestWavKorumasi(unittest.TestCase):
    """Hata olursa eski wav aynen kalır, geçici dosya kalmaz."""

    def _kos(self, kel_son: float = 1.0, **yamalar) -> str:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d)
            ses, klasor = kok / "seslendirme", kok / "src/videolar/v"
            ses.mkdir()
            klasor.mkdir(parents=True)
            (klasor / "esitleme.json").write_text(json.dumps({"capa": [[0, 0], [5, 5]], "sureSn": 5}), "utf-8")
            (klasor / "ses.json").write_text(json.dumps({"sureSn": 5, "bpm": 100, "olaylar": []}), "utf-8")
            (ses / "v.zaman.json").write_text(json.dumps({"kelimeler": [{"k": "a", "b": 0, "s": kel_son}]}), "utf-8")
            (ses / "v.mp3").write_bytes(b"kayit")
            (ses / "v.wav").write_bytes(b"ESKI")

            def ffmpeg(komut, **_):
                esitle.wav_yaz(Path(komut[-1]), esitle.np.zeros((4800, 1)), sr=48000, bit=16)

            with (mock.patch.object(esitle, "PROJE_KOKU", kok), mock.patch.object(sys, "argv", ["esitle.py", "v"]),
                  mock.patch.object(esitle, "seslendirme_girdisi", return_value=ses / "v.mp3"),
                  mock.patch.object(esitle.subprocess, "run", side_effect=yamalar.get("run", ffmpeg)),
                  mock.patch.object(esitle.os, "replace", side_effect=yamalar.get("replace")),
                  self.assertRaises((SystemExit, PermissionError)) as cm):
                esitle.main()
            self.assertEqual((ses / "v.wav").read_bytes(), b"ESKI")
            self.assertEqual(list(ses.glob("*.tmp")), [])
            return str(cm.exception)

    def test_konusma_sigmazsa(self) -> None:
        self.assertIn("v.wav değişmedi", self._kos(kel_son=4.9))

    def test_ffmpeg_duserse(self) -> None:
        self.assertIn("v.mp3 okunamadı", self._kos(run=subprocess.CalledProcessError(1, "ffmpeg")))

    def test_wav_baska_programda_aciksa(self) -> None:
        self._kos(replace=PermissionError("açık"))


if __name__ == "__main__":
    unittest.main()
