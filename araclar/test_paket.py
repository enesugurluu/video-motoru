"""araclar/parca.py paket önbelleği için birim testleri."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parca


def _proje_kur(kok: Path) -> None:
    (kok / "src").mkdir(parents=True, exist_ok=True)
    (kok / "src/index.ts").write_text("export const a = 1;\n", "utf-8")
    (kok / "public/doku").mkdir(parents=True, exist_ok=True)
    (kok / "public/doku/kagit.txt").write_text("doku", "utf-8")
    (kok / "public/ses/miks").mkdir(parents=True, exist_ok=True)
    (kok / "public/ses/miks/ornek.wav").write_bytes(b"RIFF1")
    (kok / "remotion.config.ts").write_text("// ayar\n", "utf-8")
    (kok / "package.json").write_text('{"name":"test"}\n', "utf-8")


def _sahte_bundle(*args: object) -> None:
    out_dir: Path | None = None
    for a in args:
        s = str(a)
        if s.startswith("--out-dir="):
            out_dir = Path(s.split("=", 1)[1])
    assert out_dir is not None
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text("<!doctype html>", "utf-8")


class TestPaketOnbellegi(unittest.TestCase):
    def test_ozet_icerik_degisince_degisir_public_ses_etkilemez(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d).resolve()
            _proje_kur(kok)
            h0 = parca._kaynak_ozeti(kok)

            (kok / "public/ses/miks/ornek.wav").write_bytes(b"RIFF2-degisti")
            (kok / "public/ses/yeni.wav").write_bytes(b"yeni")
            self.assertEqual(parca._kaynak_ozeti(kok), h0)

            (kok / "src/index.ts").write_text("export const a = 2;\n", "utf-8")
            h1 = parca._kaynak_ozeti(kok)
            self.assertNotEqual(h1, h0)

            # public/ kökü dışındaki ses klasörü özete girer.
            (kok / "src/ses").mkdir()
            (kok / "src/ses/kural.ts").write_text("export const s = 1;\n", "utf-8")
            h2 = parca._kaynak_ozeti(kok)
            self.assertNotEqual(h2, h1)

            (kok / "public/doku/kagit.txt").write_text("doku2", "utf-8")
            h3 = parca._kaynak_ozeti(kok)
            self.assertNotEqual(h3, h2)

            (kok / "remotion.config.ts").write_text("// ayar 2\n", "utf-8")
            self.assertNotEqual(parca._kaynak_ozeti(kok), h3)

    def test_src_yoksa_hata(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(parca.ParcaHata):
                parca.paketi_al(Path(d).resolve())

    @unittest.skipUnless(sys.platform == "win32", "Windows dizin bağlantısı gerekir")
    def test_dizin_baglantisi_degisikligi_gorulur(self) -> None:
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            kok, dis = Path(d1).resolve(), Path(d2).resolve()
            _proje_kur(kok)
            (dis / "sahne.tsx").write_text("export const s = 1;\n", "utf-8")
            bag = kok / "src/bagli"
            subprocess.run(["cmd", "/c", "mklink", "/J", str(bag), str(dis)], check=True, capture_output=True)
            try:
                h1 = parca._kaynak_ozeti(kok)
                (dis / "sahne.tsx").write_text("export const s = 2;\n", "utf-8")
                h2 = parca._kaynak_ozeti(kok)
                self.assertNotEqual(h1, h2)
            finally:
                if bag.exists():
                    os.rmdir(bag)

    def test_ikinci_cagri_uretim_yapmaz(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d).resolve()
            _proje_kur(kok)
            cagrilar: list[tuple[object, ...]] = []

            def _taklit(*args: object) -> None:
                cagrilar.append(args)
                for a in args:
                    s = str(a)
                    if s.startswith("--public-dir="):
                        pub = Path(s.split("=", 1)[1])
                        self.assertTrue((pub / "doku/kagit.txt").is_file())
                        self.assertFalse((pub / "ses").exists())
                _sahte_bundle(*args)

            with mock.patch.object(parca, "_remotion", side_effect=_taklit):
                p1 = parca.paketi_al(kok)
                p2 = parca.paketi_al(kok)

            self.assertEqual(p1, p2)
            self.assertEqual(len(cagrilar), 1)
            self.assertTrue((p1 / "index.html").is_file())

    def test_paketleme_sirasinda_kaynak_degisimi(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d).resolve()
            _proje_kur(kok)
            sayac = 0

            def _bir_kez_degistir(*args: object) -> None:
                nonlocal sayac
                sayac += 1
                if sayac == 1:
                    (kok / "src/index.ts").write_text("export const a = 2;\n", "utf-8")
                _sahte_bundle(*args)

            with mock.patch.object(parca, "_remotion", side_effect=_bir_kez_degistir):
                p = parca.paketi_al(kok)

            self.assertEqual(sayac, 2)
            self.assertEqual(p.name, parca._kaynak_ozeti(kok)[:16])
            self.assertTrue((p / "index.html").is_file())
            self.assertEqual(list((kok / ".gecici/paket").glob(".yeni-*")), [])

        with tempfile.TemporaryDirectory() as d:
            kok = Path(d).resolve()
            _proje_kur(kok)
            sayac = 0

            def _hep_degistir(*args: object) -> None:
                nonlocal sayac
                sayac += 1
                (kok / "src/index.ts").write_text(f"export const a = {sayac + 10};\n", "utf-8")
                _sahte_bundle(*args)

            with mock.patch.object(parca, "_remotion", side_effect=_hep_degistir):
                with self.assertRaises(parca.ParcaHata):
                    parca.paketi_al(kok)

            self.assertEqual(sayac, 2)
            self.assertEqual(list((kok / ".gecici/paket").glob(".yeni-*")), [])

    def test_bozuk_klasor_yenilenir(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d).resolve()
            _proje_kur(kok)
            ozet = parca._kaynak_ozeti(kok)[:16]
            bozuk = kok / ".gecici/paket" / ozet
            bozuk.mkdir(parents=True)
            (bozuk / "artik.txt").write_text("yarim", "utf-8")

            with mock.patch.object(parca, "_remotion", side_effect=_sahte_bundle) as m:
                p = parca.paketi_al(kok)

            self.assertEqual(p, bozuk)
            self.assertEqual(m.call_count, 1)
            self.assertTrue((p / "index.html").is_file())
            self.assertFalse((p / "artik.txt").exists())

    def test_eski_paket_ve_yarim_klasorler_silinir_yeniler_kalir(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d).resolve()
            _proje_kur(kok)
            onbellek = kok / ".gecici/paket"
            onbellek.mkdir(parents=True)

            simdi = time.time()
            eski_t = simdi - 90000
            taze_t = simdi - 3600

            eski_paket = onbellek / "0000000000000001"
            eski_yeni = onbellek / ".yeni-eski"
            eski_sil = onbellek / ".sil-1-eski"
            taze_paket = onbellek / "0000000000000002"
            taze_yeni = onbellek / ".yeni-taze"

            for kl, t in (
                (eski_paket, eski_t),
                (eski_yeni, eski_t),
                (eski_sil, eski_t),
                (taze_paket, taze_t),
                (taze_yeni, taze_t),
            ):
                kl.mkdir()
                (kl / "dosya.txt").write_text("x", "utf-8")
                os.utime(kl, (t, t))

            with mock.patch.object(parca, "_remotion", side_effect=_sahte_bundle):
                p = parca.paketi_al(kok)

            self.assertFalse(eski_paket.exists())
            self.assertFalse(eski_yeni.exists())
            self.assertFalse(eski_sil.exists())
            self.assertTrue(taze_paket.is_dir())
            self.assertTrue(taze_yeni.is_dir())
            self.assertTrue((p / "index.html").is_file())


if __name__ == "__main__":
    unittest.main()
