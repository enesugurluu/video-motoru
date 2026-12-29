"""Yazı hareketi - ses efekti bağının testleri."""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import storyboard
import yazi_ses as ys
from ses_efekt import EFEKT_ADLARI
from ses_ortak import PROJE_KOKU
from ses_tasarim import _hiza_uygula, _seyrelt


class TestYaziSes(unittest.TestCase):
    def test_turler_ve_sureler_koddakiyle_ayni(self) -> None:
        kod = (PROJE_KOKU / "src/kit/hareketli-yazi.tsx").read_text("utf-8")
        sure = {a: float(b) for a, b in re.findall(r"(\w+): ([\d.]+)", re.search(r"const SURE[^{]*\{([^}]*)\}", kod).group(1))}
        self.assertEqual(sure, ys.SURE)
        self.assertEqual(set(ys.SESLER), storyboard.YAZI_TURLERI)
        self.assertTrue({e for x in ys.SESLER.values() for _, e, _, _ in x} | {"klavye"} <= set(EFEKT_ADLARI))

    def test_acilim(self) -> None:
        duz = {"t": 1.0, "efekt": "vurus"}
        self.assertEqual(ys.ac([duz]), [duz])
        f = ys.ac([{"t": 2.0, "yazi": "fosfor", "sure": 1.0, "db": -1}])
        self.assertEqual(f, [{"t": 2.72, "efekt": "whoosh", "db": -3.0, "hiza": "tepe"}])
        d = ys.ac([{"t": 0, "yazi": "daktilo"}])
        self.assertEqual({x["efekt"] for x in d}, {"klavye"})
        self.assertTrue(8 <= len(d) <= 14 and all(0 <= x["t"] < 1.2 for x in d))

    def test_her_tur_hareketin_icinde_kalir(self) -> None:
        for tur, sure in ys.SURE.items():
            for x in ys.ac([{"t": 5, "yazi": tur}]):
                self.assertTrue(5 <= x["t"] <= 5 + sure, (tur, x))

    def test_hatalar(self) -> None:
        for o in ({"t": 1, "yazi": "yok"}, {"t": 1, "yazi": "fosfor", "efekt": "vurus"}, {"t": 1, "yazi": "fosfor", "sure": 0}):
            with self.subTest(o), self.assertRaises(ValueError):
                ys.ac([o])

    def test_konusma_altinda_onemli_an_kalir(self) -> None:
        katalog = json.loads((PROJE_KOKU / "public/ses/earshot/katalog.json").read_text("utf-8"))
        kalan = lambda tur: [x["efekt"] for x in _seyrelt(_hiza_uygula(ys.ac([{"t": 5, "yazi": tur}]), "earshot", katalog))]
        self.assertEqual(kalan("daktilo"), [])
        self.assertEqual(kalan("sansur"), ["kesik", "vurus"])
        self.assertEqual(kalan("degis"), ["vurus"])
        self.assertEqual(kalan("fidye"), ["damga"])


if __name__ == "__main__":
    unittest.main()
