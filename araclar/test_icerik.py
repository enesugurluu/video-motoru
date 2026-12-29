"""İçerik klasörü aracının testleri (geçici klasörde gerçek dizin bağlantısıyla)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import icerik as ic


@unittest.skipUnless(sys.platform == "win32", "dizin bağlantısı Windows'a özgü")
class TestIcerik(unittest.TestCase):
    def setUp(self) -> None:
        self._g = tempfile.TemporaryDirectory()
        self.addCleanup(self._g.cleanup)
        self.kok, self.dis = Path(self._g.name).resolve() / "motor", Path(self._g.name).resolve() / "içerik"
        for yol in ("cikti/a.mp4", "seslendirme/a.mp3", "src/videolar/a/Video.tsx", "src/videolar/ornek/Video.tsx", "src/kit/temel.ts", "public/arsiv/x.jpg", "arsiv/ham/x.png"):
            (self.kok / yol).parent.mkdir(parents=True, exist_ok=True)
            (self.kok / yol).write_text(yol, "utf-8")

    def test_tasir_ve_baglar(self) -> None:
        ic.bagla(self.dis, self.kok)
        for eski, yeni in (("cikti/a.mp4", "cikti/a.mp4"), ("src/videolar/a/Video.tsx", "videolar/a/Video.tsx"), ("public/arsiv/x.jpg", "arsiv/islenmis/x.jpg"), ("arsiv/ham/x.png", "arsiv/ham/x.png")):
            self.assertEqual((self.kok / eski).read_text("utf-8"), eski)
            self.assertEqual((self.dis / yeni).read_text("utf-8"), eski)
        self.assertFalse(os.path.isjunction(self.kok / "src/videolar/ornek"))
        self.assertFalse(os.path.isjunction(self.kok / "src/kit"))
        self.assertEqual(ic.icerik_koku(self.kok), self.dis)
        self.assertEqual(ic.bagla(self.dis, self.kok), [])

    def test_yeni_video_icerige_acilir(self) -> None:
        self.assertFalse(os.path.isjunction(ic.yeni("once", self.kok)))
        ic.bagla(self.dis, self.kok)
        ic.yeni("lunapark", self.kok)
        self.assertTrue((self.dis / "videolar/lunapark/Video.tsx").is_file())
        self.assertTrue((self.dis / "videolar/once/Video.tsx").is_file())
        for ad in ("lunapark", "Ğ", "../x", "ornek"):
            with self.subTest(ad), self.assertRaises(ic.IcerikHata):
                ic.yeni(ad, self.kok)

    def test_ortak_kod_baglanir(self) -> None:
        (self.dis / "kod/sim").mkdir(parents=True)
        (self.dis / "kod/sim/x.ts").write_text("x", "utf-8")
        ic.bagla(self.dis, self.kok)
        self.assertEqual((self.kok / "src/sim/x.ts").read_text("utf-8"), "x")

    def test_cakismada_hicbir_seye_dokunmaz(self) -> None:
        (self.dis / "seslendirme").mkdir(parents=True)
        (self.dis / "seslendirme/a.mp3").write_text("başka", "utf-8")
        with self.assertRaises(ic.IcerikHata):
            ic.bagla(self.dis, self.kok)
        self.assertEqual((self.kok / "cikti/a.mp4").read_text("utf-8"), "cikti/a.mp4")
        self.assertFalse(os.path.isjunction(self.kok / "cikti"))
        self.assertFalse((self.dis / "cikti").exists())

    def test_motorun_icine_ya_da_baska_yere_baglanmaz(self) -> None:
        with self.assertRaises(ic.IcerikHata):
            ic.bagla(self.kok / "icerik", self.kok)
        ic.bagla(self.dis, self.kok)
        with self.assertRaises(ic.IcerikHata):
            ic.bagla(self.dis.with_name("baska"), self.kok)


if __name__ == "__main__":
    unittest.main()
