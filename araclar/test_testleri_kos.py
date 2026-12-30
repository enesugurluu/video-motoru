"""araclar/testleri_kos.py paralel test çalıştırıcı birim testleri."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import testleri_kos as tk


class TestTestleriKos(unittest.TestCase):
    def setUp(self) -> None:
        self._g = tempfile.TemporaryDirectory(prefix="testleri_kos_")
        self.addCleanup(self._g.cleanup)
        self.kok = Path(self._g.name)
        self.araclar = self.kok / "araclar"
        self.araclar.mkdir()

    def _yaz(self, ad: str, icerik: str) -> Path:
        yol = self.araclar / ad
        yol.write_text(icerik, encoding="utf-8")
        return yol

    def _calistir(self, kok: Path | None = None, sure: float = 180) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            kod = tk.kos(self.kok if kok is None else kok, sure=sure)
        return kod, out.getvalue(), err.getvalue()

    def test_gecen_py_ve_mjs(self) -> None:
        self._yaz(
            "test_iyi.py",
            "import os, unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_a(self): self.assertEqual(os.environ.get('NO_COLOR'), '1')\n"
            "    def test_b(self): self.assertEqual(2 + 2, 4)\n",
        )
        self._yaz(
            "test_iyi.mjs",
            "import test from 'node:test';\n"
            "import assert from 'node:assert/strict';\n"
            "test('bir', () => { assert.equal(process.env.NO_COLOR, '1'); });\n"
            "test('iki', () => { assert.equal(1 + 1, 2); });\n",
        )
        # test_ ile başlamayan dosya yok sayılmalı
        self._yaz("yardimci.py", "raise RuntimeError('çalışmamalı')\n")

        kod, cikti, _ = self._calistir()
        self.assertEqual(kod, 0, cikti)
        self.assertIn("GEÇTİ  araclar/test_iyi.py", cikti)
        self.assertIn("GEÇTİ  araclar/test_iyi.mjs", cikti)
        son_satir = cikti.strip().splitlines()[-1]
        self.assertIn("2 dosya", son_satir)
        self.assertIn("4 test", son_satir)

    def test_kalan_py(self) -> None:
        self._yaz(
            "test_iyi.py",
            "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): self.assertTrue(True)\n",
        )
        self._yaz(
            "test_kotu.py",
            "import unittest\nclass T(unittest.TestCase):\n    def test_hata(self): self.fail('ozel_hata_iz')\n",
        )

        kod, cikti, _ = self._calistir()
        self.assertEqual(kod, 1)
        self.assertIn("GEÇTİ  araclar/test_iyi.py", cikti)
        self.assertIn("KALDI  araclar/test_kotu.py", cikti)
        self.assertIn("ozel_hata_iz", cikti)
        son_satir = cikti.strip().splitlines()[-1]
        self.assertIn("2 dosya", son_satir)
        self.assertIn("2 test", son_satir)

    def test_sifir_test_py(self) -> None:
        self._yaz(
            "test_bos.py",
            "import unittest\nclass T(unittest.TestCase):\n    pass\n",
        )

        kod, cikti, _ = self._calistir()
        self.assertEqual(kod, 1)
        self.assertIn("KALDI  araclar/test_bos.py", cikti)
        self.assertIn("0 test", cikti)

    def test_test_dosyasi_yok(self) -> None:
        self._yaz("yardimci.py", "x = 1\n")
        kod, _, hata = self._calistir()
        self.assertEqual(kod, 1)
        self.assertIn("HATA", hata)

        # araclar klasörü hiç yokken de 1 döner
        kod2, _, _ = self._calistir(self.kok / "yok")
        self.assertEqual(kod2, 1)

    def test_zaman_asimi(self) -> None:
        self._yaz(
            "test_hizli.py",
            "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): self.assertTrue(True)\n",
        )
        self._yaz(
            "test_yavas.py",
            "import time, unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_bekle(self):\n"
            "        print('yarim_kalan_cikti', flush=True)\n"
            "        time.sleep(10)\n",
        )

        kod, cikti, _ = self._calistir(sure=1)
        self.assertEqual(kod, 1)
        self.assertIn("GEÇTİ  araclar/test_hizli.py", cikti)
        self.assertIn("KALDI  araclar/test_yavas.py", cikti)
        self.assertIn("zaman aşımı", cikti)
        self.assertIn("yarim_kalan_cikti", cikti)


if __name__ == "__main__":
    unittest.main()
