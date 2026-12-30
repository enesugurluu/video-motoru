"""araclar/ritim.py için birim ve CLI testleri."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ritim


def _sentetik_video(
    kok: Path,
    vid: str,
    sahne_araliklari: list[tuple[float, float]],
    esitleme: dict | None,
    ses: dict | None,
) -> Path:
    klasor = kok / "src" / "videolar" / vid
    klasor.mkdir(parents=True, exist_ok=True)
    sahneler_tsx = "\n".join(f"  <Sahne bas={{{b}}} son={{{s}}} />" for b, s in sahne_araliklari)
    (klasor / "Video.tsx").write_text(
        f"export const Video = () => (\n  <>\n{sahneler_tsx}\n  </>\n);\n",
        encoding="utf-8",
    )
    if esitleme is not None:
        (klasor / "esitleme.json").write_text(json.dumps(esitleme), encoding="utf-8")
    if ses is not None:
        (klasor / "ses.json").write_text(json.dumps(ses), encoding="utf-8")
    return klasor


class TestRitimOlc(unittest.TestCase):
    def test_oneri_ilk_an_yok_ve_gec(self) -> None:
        sahneler = [(0.0, 5.0), (5.0, 10.0), (10.0, 12.0)]
        olaylar = [{"t": t, "efekt": "vurus"} for t in (1.5, 3.0, 4.5, 6.5, 8.5)]

        r_yok = ritim.olc(sahneler, olaylar, 12.0)
        self.assertEqual(r_yok["S"], 10.0)
        self.assertIsNone(r_yok["ilk_an"])
        self.assertEqual(r_yok["an_sayisi"], 0)
        self.assertEqual(r_yok["ifsa_sayisi"], 0)
        self.assertEqual(len(r_yok["oneriler"]), 1)
        self.assertIn("İlk an", r_yok["oneriler"][0])

        olaylar_gec = [{"t": 1.5, "an": "carpma"}, *olaylar[1:]]
        r_gec = ritim.olc(sahneler, olaylar_gec, 12.0)
        self.assertEqual(r_gec["ilk_an"], 1.5)
        self.assertEqual(r_gec["an_sayisi"], 1)
        self.assertEqual(len(r_gec["oneriler"]), 1)
        self.assertIn("1.50", r_gec["oneriler"][0])

    def test_oneri_en_uzun_bosluk(self) -> None:
        sahneler = [(0.0, 6.0), (6.0, 8.0)]
        olaylar = [
            {"t": 0.5, "an": "carpma"},
            {"t": 2.0, "efekt": "vurus"},
            {"t": 5.0, "efekt": "vurus"},
        ]
        r = ritim.olc(sahneler, olaylar, 8.0)
        self.assertEqual(r["bosluk"], [2.0, 5.0])
        self.assertEqual(len(r["oneriler"]), 1)
        self.assertIn("2.00", r["oneriler"][0])
        self.assertIn("5.00", r["oneriler"][0])

    def test_oneri_an_sayisi_az(self) -> None:
        sahneler = [(0.0, 32.0), (32.0, 35.0)]
        olaylar = [{"t": 0.5, "an": "carpma"}] + [{"t": float(t), "efekt": "vurus"} for t in range(2, 32, 2)]
        r = ritim.olc(sahneler, olaylar, 35.0)
        self.assertEqual(r["S"], 32.0)
        self.assertEqual(r["an_sayisi"], 1)
        self.assertEqual(len(r["oneriler"]), 1)
        self.assertIn("An sayısı", r["oneriler"][0])

    def test_oneri_ifsa_birden_fazla(self) -> None:
        sahneler = [(0.0, 10.0), (10.0, 12.0)]
        olaylar = [
            {"t": 0.5, "an": "carpma"},
            {"t": 2.0, "an": "ifsa"},
            {"t": 4.0, "efekt": "vurus"},
            {"t": 6.0, "an": "ifsa"},
            {"t": 8.0, "efekt": "vurus"},
        ]
        r = ritim.olc(sahneler, olaylar, 12.0)
        self.assertEqual(r["ifsa_sayisi"], 2)
        self.assertEqual(len(r["oneriler"]), 1)
        self.assertIn("ifsa", r["oneriler"][0])

    def test_oneri_cikmayan_video(self) -> None:
        sahneler = [(0.0, 10.0), (10.0, 20.0), (20.0, 30.0), (30.0, 33.0)]
        olaylar = [
            {"t": 0.4, "an": "carpma"},
            {"t": 15.0, "an": "ifsa"},
            *({"t": float(t), "efekt": "vurus"} for t in range(2, 30, 2)),
        ]
        r = ritim.olc(sahneler, olaylar, 33.0)
        self.assertEqual(
            set(r.keys()),
            {"S", "ilk_an", "bosluk", "an_sayisi", "ifsa_sayisi", "oneriler"},
        )
        self.assertEqual(r["S"], 30.0)
        self.assertEqual(r["ilk_an"], 0.4)
        self.assertEqual(r["an_sayisi"], 2)
        self.assertEqual(r["ifsa_sayisi"], 1)
        self.assertEqual(r["oneriler"], [])

    def test_tek_sahne(self) -> None:
        sahneler = [(0.0, 10.0)]
        olaylar = [{"t": 0.5, "an": "carpma"}, {"t": 2.0, "efekt": "vurus"}]
        r = ritim.olc(sahneler, olaylar, 10.0)
        self.assertEqual(r["S"], 10.0)
        self.assertEqual(r["bosluk"], [2.0, 10.0])
        self.assertEqual(len(r["oneriler"]), 1)

    def test_kapanis_sahnesi_disarida_kalir(self) -> None:
        sahneler = [(0.0, 4.0), (4.0, 20.0)]
        olaylar = [
            {"t": 0.5, "an": "carpma"},
            {"t": 2.0, "efekt": "vurus"},
            {"t": 5.0, "an": "ifsa"},
            {"t": 6.0, "an": "ifsa"},
        ]
        r = ritim.olc(sahneler, olaylar, 20.0)
        self.assertEqual(r["S"], 4.0)
        self.assertEqual(r["bosluk"], [2.0, 4.0])
        self.assertEqual(r["an_sayisi"], 1)
        self.assertEqual(r["ifsa_sayisi"], 0)
        self.assertEqual(r["oneriler"], [])

        r_sadece_kapanis = ritim.olc(
            sahneler,
            [{"t": 2.0, "efekt": "vurus"}, {"t": 5.0, "an": "carpma"}],
            20.0,
        )
        self.assertIsNone(r_sadece_kapanis["ilk_an"])
        self.assertEqual(r_sadece_kapanis["an_sayisi"], 0)


class TestRitimCli(unittest.TestCase):
    def test_capa_uzatilmis_bolum_ve_oneri_varken_cikis_0(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d)
            capa = [[0, 0], [2.0, 6.0], [4.0, 8.0]]
            ses = {
                "sureSn": 4.0,
                "bpm": 120,
                "tarz": "gerilim",
                "olaylar": [
                    {"t": 0.2, "an": "carpma"},
                    {"t": 0.5, "yazi": "daktilo", "sure": 0.5},
                ],
            }
            es = {"sureSn": 8.0, "capa": capa}
            _sentetik_video(kok, "uzun", [(0, 2), (2, 4)], es, ses)

            # yazi açılımı çevirmeden önce, uzatma esitle.genislet ile yapılır
            cevrilmis = ritim._olaylari_cevir(ses["olaylar"], capa)
            r = ritim.olc([(0.0, 6.0), (6.0, 8.0)], cevrilmis, 8.0)
            beklenen_son_tus = 0.5 + (0.4 / 1.5) * 5.5
            self.assertAlmostEqual(r["bosluk"][0], beklenen_son_tus, places=4)
            self.assertAlmostEqual(r["bosluk"][1], 6.0, places=4)
            self.assertEqual(r["an_sayisi"], 1)
            self.assertEqual(len(r["oneriler"]), 1)

            cikti = io.StringIO()
            with mock.patch.object(ritim, "PROJE_KOKU", kok), contextlib.redirect_stdout(cikti):
                kod = ritim.main(["uzun"])
            self.assertEqual(kod, 0)
            metin = cikti.getvalue()
            self.assertIn("Öneriler:", metin)
            self.assertIn("1.97-6.00 sn", metin)

    def test_oneri_yokken_cli_cikis_0(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d)
            _sentetik_video(
                kok,
                "temiz",
                [(0, 4), (4, 6)],
                {"sureSn": 6.0, "capa": [[0, 0], [6.0, 6.0]]},
                {"sureSn": 6.0, "olaylar": [{"t": 0.4, "an": "carpma"}, {"t": 2.2, "efekt": "vurus"}]},
            )
            cikti = io.StringIO()
            with mock.patch.object(ritim, "PROJE_KOKU", kok), contextlib.redirect_stdout(cikti):
                kod = ritim.main(["temiz"])
            self.assertEqual(kod, 0)
            self.assertIn("Öneri yok.", cikti.getvalue())

    def test_eksik_dosyalar_hata_ve_cikis_1(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d)
            _sentetik_video(kok, "ses_yok", [(0, 4)], {"sureSn": 4.0, "capa": [[0, 0], [4, 4]]}, None)
            _sentetik_video(kok, "es_yok", [(0, 4)], None, {"sureSn": 4.0, "olaylar": []})

            for vid in ("ses_yok", "es_yok"):
                with self.subTest(vid=vid):
                    hata = io.StringIO()
                    with mock.patch.object(ritim, "PROJE_KOKU", kok), contextlib.redirect_stderr(hata):
                        kod = ritim.main([vid])
                    self.assertEqual(kod, 1)
                    self.assertTrue(hata.getvalue().startswith("HATA:"))


if __name__ == "__main__":
    unittest.main()
