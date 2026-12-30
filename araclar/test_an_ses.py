"""araclar/an_ses.py, yazi_ses/an çakışması ve esitle doğrulaması için birim testleri."""

from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import an_ses
import esitle
import yazi_ses
from ses_ortak import ORNEK_HIZI, PROJE_KOKU, db_to_lin

SR = ORNEK_HIZI


def _sinus(sure_sn: float, frek: float, genlik: float, sr: int = SR) -> np.ndarray:
    n = int(round(sure_sn * sr))
    t = np.arange(n, dtype=np.float64) / sr
    s = genlik * np.sin(2.0 * np.pi * frek * t)
    return np.column_stack([s, s])


class TestAnAc(unittest.TestCase):
    def test_her_turun_katmanlari_ve_tarif_uyumu(self) -> None:
        tarif = json.loads((PROJE_KOKU / "araclar/earshot_tarif.json").read_text(encoding="utf-8"))["efektler"]
        for tur, katmanlar in an_ses.AN_SESLER.items():
            onculer = [k for k in katmanlar if k[4]]
            self.assertEqual(len(onculer), 1, msg=f"{tur} tek öncü katmana sahip olmalı")
            for _, efekt, _, _, _ in katmanlar:
                self.assertIn(efekt, tarif, msg=f"{tur} -> {efekt} tarifte yok")

        # carpma
        c = an_ses.ac([{"t": 2.38, "an": "carpma"}])
        self.assertEqual([x["efekt"] for x in c], ["catirti", "darbe", "alt_dusus"])
        self.assertEqual([x["db"] for x in c], [1.5, 3.0, 1.0])
        self.assertTrue(all(x["hiza"] == "tepe" and x["an"] == "carpma" and x["anT"] == 2.38 for x in c))
        self.assertNotIn("katman", c[0])
        self.assertTrue(c[1]["katman"] and c[2]["katman"])

        # savurma (yon=1 ve yon=-1)
        s1 = an_ses.ac([{"t": 5.0, "an": "savurma"}])
        s2 = an_ses.ac([{"t": 5.0, "an": "savurma", "yon": -1}])
        self.assertEqual(len(s1), 1)
        self.assertEqual(s1[0]["efekt"], "savur")
        self.assertEqual(s1[0]["db"], -1.0)
        self.assertEqual(s1[0]["hiza"], "tepe")
        self.assertNotIn("katman", s1[0])
        self.assertEqual(s1[0]["pan"], [0.8, -0.8])
        self.assertEqual(s2[0]["pan"], [-0.8, 0.8])

        # ifsa
        ifsa = an_ses.ac([{"t": 10.0, "an": "ifsa"}])
        self.assertEqual([x["efekt"] for x in ifsa], ["gerilim", "braam", "catirti", "alt_dusus"])
        self.assertEqual([x["t"] for x in ifsa], [9.95, 10.0, 10.0, 10.0])
        self.assertEqual([x["db"] for x in ifsa], [-3.0, -2.0, 0.5, 2.0])
        self.assertIn("hiza", ifsa[0])
        self.assertNotIn("hiza", ifsa[1])
        self.assertIn("hiza", ifsa[2])
        self.assertIn("hiza", ifsa[3])
        self.assertEqual([bool(x.get("katman")) for x in ifsa], [True, True, False, True])
        self.assertTrue(all(x["anT"] == 10.0 for x in ifsa))

        # deklansor
        dek = an_ses.ac([{"t": 4.0, "an": "deklansor"}])
        self.assertEqual([x["efekt"] for x in dek], ["deklansor", "catirti"])
        self.assertEqual([x["db"] for x in dek], [0.0, -10.0])
        self.assertEqual([bool(x.get("katman")) for x in dek], [False, True])

        # yarik
        yar = an_ses.ac([{"t": 6.0, "an": "yarik"}])
        self.assertEqual([x["efekt"] for x in yar], ["yirt", "catirti", "darbe"])
        self.assertEqual([x["db"] for x in yar], [3.0, 0.0, 3.0])
        self.assertEqual([bool(x.get("katman")) for x in yar], [False, True, True])

        # nabiz
        nab = an_ses.ac([{"t": 8.0, "an": "nabiz"}])
        self.assertEqual([x["efekt"] for x in nab], ["kalp", "tok", "tok"])
        self.assertEqual([x["t"] for x in nab], [8.0, 8.0, 8.28])
        self.assertEqual([x["db"] for x in nab], [0.0, -8.0, -8.0])
        self.assertNotIn("hiza", nab[0])
        self.assertEqual(nab[1]["hiza"], "tepe")
        self.assertEqual(nab[2]["hiza"], "tepe")
        self.assertEqual([bool(x.get("katman")) for x in nab], [False, True, True])
        self.assertTrue(all(x["anT"] == 8.0 for x in nab))

    def test_guc_ve_siradan_olaylar(self) -> None:
        duz = {"t": 1.0, "efekt": "vurus", "db": -2.0}
        sonuc = an_ses.ac([duz, {"t": 3.0, "an": "carpma", "guc": 0.5}])
        self.assertEqual(sonuc[0], duz)
        ek = 20.0 * math.log10(0.5)
        for kat, taban in zip(sonuc[1:], (1.5, 3.0, 1.0)):
            self.assertAlmostEqual(kat["db"], taban + ek, places=6)


class TestAnDogrula(unittest.TestCase):
    def test_gecerli_olaylar_gecer(self) -> None:
        olaylar = [
            {"t": 0.0, "an": "carpma", "guc": 0.3, "renk": "sari"},
            {"t": 0.6, "an": "savurma", "yon": -1.0, "guc": 1.5, "renk": "mavi"},
            {"t": 1.5, "an": "ifsa"},
            {"t": 2.1, "an": "deklansor"},
            {"t": 2.7, "an": "yarik", "renk": "nane"},
            {"t": 3.3, "an": "nabiz"},
            {"t": 0.2, "efekt": "vurus"},
        ]
        an_ses.dogrula(olaylar, 10.0)

    def test_bilinmeyen_tur_ve_alanlar(self) -> None:
        with self.assertRaises(ValueError) as cm:
            an_ses.dogrula([{"t": 1.0, "efekt": "vurus"}, {"t": 3.0, "an": "patlama"}], 10.0)
        msg = str(cm.exception)
        self.assertIn("#1", msg)
        self.assertIn("patlama", msg)
        self.assertIn("carpma", msg)

        for kotu in (
            {"t": 1.0, "an": 123},
            {"t": 1.0, "an": True},
            {"t": 1.0, "an": "carpma", "efekt": "vurus"},
            {"t": 1.0, "an": "carpma", "yazi": "fosfor"},
            {"t": 1.0, "an": "carpma", "hiza": "tepe"},
            {"t": 1.0, "an": "carpma", "db": -1.0},
            {"t": 1.0, "an": "carpma", "sure": 1.0},
            {"t": 1.0, "an": "carpma", "bilinmeyen": 1},
        ):
            with self.subTest(kotu=kotu), self.assertRaises(ValueError):
                an_ses.dogrula([kotu], 10.0)

    def test_t_guc_yon_renk_hatalari(self) -> None:
        for kotu in (
            {"an": "carpma"},
            {"t": "1", "an": "carpma"},
            {"t": True, "an": "carpma"},
            {"t": float("nan"), "an": "carpma"},
            {"t": float("inf"), "an": "carpma"},
            {"t": -0.01, "an": "carpma"},
            {"t": 10.01, "an": "carpma"},
            {"t": 1.0, "an": "carpma", "guc": 0.29},
            {"t": 1.0, "an": "carpma", "guc": 1.51},
            {"t": 1.0, "an": "carpma", "guc": True},
            {"t": 1.0, "an": "carpma", "guc": float("nan")},
            {"t": 1.0, "an": "carpma", "yon": 1},
            {"t": 1.0, "an": "savurma", "yon": 0},
            {"t": 1.0, "an": "savurma", "yon": 2},
            {"t": 1.0, "an": "savurma", "yon": True},
            {"t": 1.0, "an": "savurma", "yon": "1"},
            {"t": 1.0, "an": "carpma", "renk": "mor"},
            {"t": 1.0, "an": "carpma", "renk": 1},
        ):
            with self.subTest(kotu=kotu), self.assertRaises(ValueError):
                an_ses.dogrula([kotu], 10.0)

        # Ham t, cevir uygulanmadan önce denetlenmeli (np.interp aralık dışını uca çeker)
        with self.assertRaises(ValueError):
            an_ses.dogrula([{"t": 12.0, "an": "carpma"}], 10.0, cevir=lambda t: min(10.0, max(0.0, t)))

    def test_ifsa_ve_aralik_video_zamaninda(self) -> None:
        with self.assertRaises(ValueError):
            an_ses.dogrula([{"t": 1.49, "an": "ifsa"}], 10.0)

        # Daraltılan bölümde ifsa 1.5 sn altına düşerse reddedilir
        with self.assertRaises(ValueError):
            an_ses.dogrula([{"t": 2.0, "an": "ifsa"}], 10.0, cevir=lambda t: t * 0.5)

        # Sırasız listede dosya sıra numaralarını bildirir
        with self.assertRaises(ValueError) as cm:
            an_ses.dogrula(
                [
                    {"t": 0.5, "efekt": "vurus"},
                    {"t": 2.4, "an": "yarik"},
                    {"t": 2.0, "an": "carpma"},
                ],
                10.0,
            )
        self.assertIn("#2", str(cm.exception))
        self.assertIn("#1", str(cm.exception))

        # Daraltılan bölümde 0.6 sn altına düşen aralık yakalanır
        with self.assertRaises(ValueError):
            an_ses.dogrula(
                [{"t": 2.0, "an": "carpma"}, {"t": 3.0, "an": "yarik"}],
                10.0,
                cevir=lambda t: t * 0.5,
            )


class TestMuzikIsle(unittest.TestCase):
    def test_carpma_kazanc_siniri_ve_rampalar(self) -> None:
        n = 3 * SR
        duz = np.ones((n, 2), dtype=np.float64)
        y = an_ses.muzik_isle(duz, [{"t": 1.0, "an": "carpma"}], sr=SR)

        # Andan önce 0 dB
        self.assertTrue(np.allclose(y[:SR], 1.0))
        # Hiçbir yerde -6 dB altına inmez
        self.assertGreaterEqual(float(y.min()), db_to_lin(-6.0) - 1e-9)
        # 4 ms sonra -6 dB, 0.254 sn sonra -3 dB, 0.504 sn sonra 0 dB
        self.assertAlmostEqual(float(y[int(round(1.004 * SR)), 0]), db_to_lin(-6.0), places=4)
        self.assertAlmostEqual(float(y[int(round(1.254 * SR)), 0]), db_to_lin(-3.0), places=4)
        self.assertAlmostEqual(float(y[int(round(1.504 * SR)), 0]), 1.0, places=4)

        # Değişmeyen türler müziğe dokunmaz
        y_degismez = an_ses.muzik_isle(
            duz,
            [
                {"t": 0.5, "an": "savurma"},
                {"t": 1.2, "an": "deklansor"},
                {"t": 1.9, "an": "yarik"},
                {"t": 2.5, "an": "nabiz"},
            ],
            sr=SR,
        )
        self.assertTrue(np.array_equal(y_degismez, duz))

    def test_ifsa_bas_incelmesi_cakisma_ve_baslangic(self) -> None:
        # 70 Hz bas sinyali ifsa hazırlığında zayıflar, 1500 Hz neredeyse değişmez
        bas = _sinus(3.5, 70.0, 0.5)
        tiz = _sinus(3.5, 1500.0, 0.5)
        y_bas = an_ses.muzik_isle(bas, [{"t": 2.0, "an": "ifsa"}], sr=SR)
        y_tiz = an_ses.muzik_isle(tiz, [{"t": 2.0, "an": "ifsa"}], sr=SR)

        rms = lambda a: float(np.sqrt(np.mean(a * a)))
        # Hazırlık öncesi (0.1..0.4 sn) değişmez
        self.assertAlmostEqual(rms(y_bas[int(0.1 * SR) : int(0.4 * SR)]), rms(bas[int(0.1 * SR) : int(0.4 * SR)]), places=4)
        # Hazırlık sonu (1.8..1.98 sn): 70 Hz en az 10 dB incelir, 1500 Hz < 1 dB değişir
        bas_fark_db = 20.0 * math.log10(rms(y_bas[int(1.8 * SR) : int(1.98 * SR)]) / rms(bas[int(1.8 * SR) : int(1.98 * SR)]))
        tiz_fark_db = 20.0 * math.log10(rms(y_tiz[int(1.8 * SR) : int(1.98 * SR)]) / rms(tiz[int(1.8 * SR) : int(1.98 * SR)]))
        self.assertLess(bas_fark_db, -10.0)
        self.assertGreater(tiz_fark_db, -1.0)
        # Geri dönüş sonrası (2.7..3.2 sn) bas tam geri gelir
        self.assertAlmostEqual(rms(y_bas[int(2.7 * SR) : int(3.2 * SR)]), rms(bas[int(2.7 * SR) : int(3.2 * SR)]), places=3)

        # Çakışan anlarda kazanç üst üste binip -6 dB'nin altına düşmez
        duz = np.ones((2 * SR, 2), dtype=np.float64)
        y_cak = an_ses.muzik_isle(duz, [{"t": 0.5, "an": "carpma"}, {"t": 0.7, "an": "carpma"}], sr=SR)
        self.assertGreaterEqual(float(y_cak.min()), db_to_lin(-6.0) - 1e-9)
        self.assertAlmostEqual(float(y_cak[int(round(0.704 * SR)), 0]), db_to_lin(-6.0), places=4)

        # Videonun başındaki an (t=0 ve t<1.5 ifsa) taşmadan çalışır
        y_bas0 = an_ses.muzik_isle(duz, [{"t": 0.0, "an": "carpma"}], sr=SR)
        self.assertAlmostEqual(float(y_bas0[int(round(0.004 * SR)), 0]), db_to_lin(-6.0), places=4)
        y_ifsa0 = an_ses.muzik_isle(bas[: 2 * SR], [{"t": 0.5, "an": "ifsa"}], sr=SR)
        self.assertEqual(y_ifsa0.shape, (2 * SR, 2))
        self.assertTrue(np.all(np.isfinite(y_ifsa0)))


class TestOneCikma(unittest.TestCase):
    def test_iki_bant_sessiz_muzik_guc_ve_esiksiz_tur(self) -> None:
        sure = 2.5
        n = int(round(sure * SR))
        muzik = _sinus(sure, 1000.0, 0.05)

        # 1) 1000 Hz +12 dB -> iki bantta da yeterli
        an_iyi = np.zeros((n, 2), dtype=np.float64)
        a0, a1 = int(round(1.47 * SR)), int(round(1.57 * SR))
        an_iyi[a0:a1] = _sinus(0.10, 1000.0, 0.20)[: a1 - a0]
        r_iyi = an_ses.one_cikma(an_iyi, muzik, [{"t": 1.5, "an": "carpma"}], sr=SR)[0]
        self.assertTrue(r_iyi["yeterli"])
        self.assertAlmostEqual(r_iyi["tam_db"], 12.04, delta=0.5)
        self.assertAlmostEqual(r_iyi["telefon_db"], 12.04, delta=0.5)

        # 2) Yalnız 60 Hz -> tam bant yeterli, 180 Hz üstü (telefon) yetersiz
        an_bas = np.zeros((n, 2), dtype=np.float64)
        an_bas[a0:a1] = _sinus(0.10, 60.0, 0.20)[: a1 - a0]
        r_bas = an_ses.one_cikma(an_bas, muzik, [{"t": 1.5, "an": "carpma"}], sr=SR)[0]
        self.assertGreater(r_bas["tam_db"], 6.0)
        self.assertLess(r_bas["telefon_db"], 0.0)
        self.assertFalse(r_bas["yeterli"])

        # 3) Sessiz müzik -> -45 dBFS tabanı kullanılır
        sessiz_muzik = np.zeros((n, 2), dtype=np.float64)
        an_orta = np.zeros((n, 2), dtype=np.float64)
        an_orta[a0:a1] = _sinus(0.10, 1000.0, db_to_lin(-35.0) * math.sqrt(2.0))[: a1 - a0]
        r_ses = an_ses.one_cikma(an_orta, sessiz_muzik, [{"t": 1.5, "an": "carpma"}], sr=SR)[0]
        self.assertAlmostEqual(r_ses["tam_db"], 10.0, delta=0.5)
        self.assertTrue(r_ses["yeterli"])

        # 4) Ön pencere sessiz ama bütün müzik güçlü -> bütün müzik referans alınır
        delik_muzik = _sinus(sure, 1000.0, 0.10)
        delik_muzik[int(0.4 * SR) : int(1.3 * SR)] = 0.0
        r_delik = an_ses.one_cikma(an_iyi, delik_muzik, [{"t": 1.5, "an": "carpma"}], sr=SR)[0]
        self.assertLess(r_delik["tam_db"], 12.0)

        # 5) guc < 1 eşiği düşürür, guc > 1 eşiği 6 dB'de tutar
        an_3db = np.zeros((n, 2), dtype=np.float64)
        an_3db[a0:a1] = _sinus(0.10, 1000.0, 0.05 * db_to_lin(3.0))[: a1 - a0]
        self.assertFalse(an_ses.one_cikma(an_3db, muzik, [{"t": 1.5, "an": "carpma", "guc": 1.0}], sr=SR)[0]["yeterli"])
        self.assertTrue(an_ses.one_cikma(an_3db, muzik, [{"t": 1.5, "an": "carpma", "guc": 0.5}], sr=SR)[0]["yeterli"])
        self.assertFalse(an_ses.one_cikma(an_3db, muzik, [{"t": 1.5, "an": "carpma", "guc": 1.5}], sr=SR)[0]["yeterli"])

        # 6) Eşiksiz türler hep yeterli=True döner
        bos = np.zeros((n, 2), dtype=np.float64)
        for tur in ("savurma", "deklansor", "nabiz"):
            r_t = an_ses.one_cikma(bos, muzik, [{"t": 1.5, "an": tur}], sr=SR)[0]
            self.assertTrue(r_t["yeterli"], msg=tur)


class TestYaziVeEsitleEntegrasyon(unittest.TestCase):
    def test_yazi_ile_an_birlikte_red(self) -> None:
        with self.assertRaises(ValueError):
            yazi_ses.ac([{"t": 1.0, "yazi": "fosfor", "an": "carpma"}])

    def test_esitle_gecersiz_anda_dosya_yazmadan_durur(self) -> None:
        for senaryo, olaylar, capa in (
            ("bilinmeyen_tur", [{"t": 1.0, "an": "patlama"}], [[0, 0], [10, 10]]),
            ("daralan_aralik", [{"t": 2.0, "an": "carpma"}, {"t": 2.8, "an": "yarik"}], [[0, 0], [10, 5]]),
        ):
            with self.subTest(senaryo=senaryo), tempfile.TemporaryDirectory() as d:
                kok = Path(d)
                vid_kl = kok / "src/videolar/deneme"
                ses_kl = kok / "seslendirme"
                vid_kl.mkdir(parents=True)
                ses_kl.mkdir(parents=True)

                sure_son = capa[-1][1]
                (vid_kl / "ses.json").write_text(
                    json.dumps({
                        "sureSn": 10.0,
                        "bpm": 120,
                        "tarz": "gerilim",
                        "bolumler": [{"bas": 0, "son": 10, "yogunluk": 0.5}],
                        "olaylar": olaylar,
                    }),
                    encoding="utf-8",
                )
                (vid_kl / "esitleme.json").write_text(
                    json.dumps({"sureSn": sure_son, "capa": capa, "bosluk": []}),
                    encoding="utf-8",
                )
                (ses_kl / "deneme.zaman.json").write_text(
                    json.dumps({"kelimeler": [{"k": "test", "b": 0.1, "s": 0.4}]}),
                    encoding="utf-8",
                )

                with (
                    mock.patch.object(esitle, "PROJE_KOKU", kok),
                    mock.patch.object(sys, "argv", ["esitle.py", "deneme"]),
                    mock.patch.object(esitle.subprocess, "run", side_effect=AssertionError("ffmpeg çalışmamalı")),
                ):
                    with self.assertRaises(SystemExit) as cm:
                        esitle.main()
                self.assertIn("HATA:", str(cm.exception))
                self.assertFalse((vid_kl / "ses.esit.json").exists())
                self.assertFalse((ses_kl / "deneme.wav").exists())


if __name__ == "__main__":
    unittest.main()
