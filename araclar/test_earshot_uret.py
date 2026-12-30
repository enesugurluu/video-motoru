"""earshot_uret modülü için Earshot gerektirmeyen birim testleri."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import earshot_uret as eu
from ses_ortak import ORNEK_HIZI, db_to_lin, lin_to_db, wav_yaz


def _sinus(sure_sn: float, frek: float = 440.0, genlik: float = 0.25, sr: int = ORNEK_HIZI) -> np.ndarray:
    """Stereo sinüs dalgası üretir."""
    n = int(round(sure_sn * sr))
    t = np.arange(n, dtype=np.float64) / sr
    s = genlik * np.sin(2.0 * np.pi * frek * t)
    return np.column_stack([s, s])


class TestIsle(unittest.TestCase):
    def test_earshot_ice_aktarilmaz(self) -> None:
        self.assertNotIn("earshot", sys.modules)

    def test_bas_sessizligi_kirpilir(self) -> None:
        sr = ORNEK_HIZI
        sessiz = np.zeros((int(0.35 * sr), 2), dtype=np.float64)
        ses = _sinus(0.45, frek=500.0, genlik=0.3, sr=sr)
        ham = np.vstack([sessiz, ses])
        tarif = {"hedefLufs": -18.0, "hedefTepeSn": None, "enCokSn": 0.8}

        sonuc, tepe_sn, kazanc_db = eu.isle(ham, tarif, sr)
        self.assertLess(sonuc.shape[0], int(0.50 * sr))
        self.assertGreater(sonuc.shape[0], int(0.43 * sr))
        self.assertGreaterEqual(tepe_sn, 0.0)
        self.assertGreaterEqual(kazanc_db, 0.0)
        self.assertLessEqual(kazanc_db, 6.0)

    def test_tepe_hizali_konum_ve_sinir(self) -> None:
        sr = ORNEK_HIZI
        n = int(2.0 * sr)
        t = np.arange(n, dtype=np.float64) / sr
        tepe_idx = int(1.0 * sr)
        # 0.1s'den itibaren duyulur taban, 1.0s'de keskin tepe
        zarf = np.where(t >= 0.1, 0.12, 0.0) + 0.78 * np.exp(-0.5 * ((t - 1.0) / 0.025) ** 2)
        dalga = np.sin(2.0 * np.pi * 600.0 * t) * zarf
        # Kesin tepe örneğini sabitle
        dalga[tepe_idx] = 0.95
        ham = np.column_stack([dalga, dalga])
        tarif = {
            "hedefLufs": -21.5,
            "hedefTepeSn": 0.23,
            "tepeOncesiSn": 0.25,
            "tepeSonrasiSn": 0.50,
        }

        sonuc, tepe_sn, _ = eu.isle(ham, tarif, sr)
        beklenen_sn = 0.25
        self.assertLessEqual(abs(tepe_sn - beklenen_sn), 1.0 / sr + 1e-6)
        self.assertLessEqual(tepe_sn, tarif["tepeOncesiSn"] + 1e-6)
        self.assertLessEqual(sonuc.shape[0], int(round(0.75 * sr)) + 1)

        # Duyulur başlangıç tepeOncesiSn'den daha yakınsa başlangıçtan önceye taşmaz
        kisa_on = ham[int(0.90 * sr) :].copy()
        _, tepe_sn_kisa, _ = eu.isle(kisa_on, tarif, sr)
        self.assertLessEqual(tepe_sn_kisa, tarif["tepeOncesiSn"] + 1e-6)
        self.assertLessEqual(abs(tepe_sn_kisa - 0.10), 1.0 / sr + 1e-6)

    def test_gurluk_tepe_ve_kazanc_sinirlari(self) -> None:
        sr = ORNEK_HIZI
        # 1) Normal ses: kazancDb = 0, anlik_lufs hedefe ±0.3 dB
        tarif_normal = {"hedefLufs": -20.0, "hedefTepeSn": None, "enCokSn": 1.0}
        sonuc, _, kazanc = eu.isle(_sinus(0.6, 800.0, 0.2, sr), tarif_normal, sr)
        olculen = eu.anlik_lufs(sonuc, sr)
        self.assertAlmostEqual(olculen + kazanc, -20.0, delta=0.3)
        self.assertLessEqual(lin_to_db(float(np.max(np.abs(sonuc)))), -1.0 + 1e-6)
        self.assertEqual(kazanc, 0.0)

        # 2) Yüksek tepe faktörlü darbe: tepe -1 dBFS'ye oturur, kalan kazancDb (0..6) ile tamamlanır
        darbe = _sinus(0.6, 700.0, 0.14, sr)
        darbe[int(0.2 * sr)] = 0.9
        tarif_yuksek = {"hedefLufs": -14.0, "hedefTepeSn": None, "enCokSn": 1.0}
        sonuc2, _, kazanc2 = eu.isle(darbe, tarif_yuksek, sr)
        olculen2 = eu.anlik_lufs(sonuc2, sr)
        self.assertLessEqual(lin_to_db(float(np.max(np.abs(sonuc2)))), -1.0 + 1e-6)
        self.assertGreater(kazanc2, 0.0)
        self.assertLess(kazanc2, 6.0)
        self.assertAlmostEqual(olculen2 + kazanc2, -14.0, delta=0.3)

        # 3) Aşırı yüksek hedef: kazancDb 6.0 ile sınırlanır
        tarif_asiri = {"hedefLufs": -2.0, "hedefTepeSn": None, "enCokSn": 1.0}
        sonuc3, _, kazanc3 = eu.isle(darbe, tarif_asiri, sr)
        self.assertLessEqual(lin_to_db(float(np.max(np.abs(sonuc3)))), -1.0 + 1e-6)
        self.assertEqual(kazanc3, 6.0)

    def test_kisa_ses_calisir(self) -> None:
        sr = ORNEK_HIZI
        kisa = _sinus(0.1, frek=1000.0, genlik=0.3, sr=sr)
        tarif = {"hedefLufs": -18.0, "hedefTepeSn": None, "enCokSn": 0.8}

        sonuc, tepe_sn, kazanc = eu.isle(kisa, tarif, sr)
        self.assertEqual(sonuc.shape[1], 2)
        self.assertGreater(sonuc.shape[0], 0)
        self.assertLessEqual(lin_to_db(float(np.max(np.abs(sonuc)))), -1.0 + 1e-6)
        self.assertAlmostEqual(eu.anlik_lufs(sonuc, sr) + kazanc, -18.0, delta=0.3)
        self.assertGreaterEqual(tepe_sn, 0.0)


class TestTarifVeDenetle(unittest.TestCase):
    def test_tarif_dosyasi_gecerli(self) -> None:
        tarif = eu.tarif_oku(eu.TARIF_YOLU)
        self.assertEqual(tarif["surum"], "1.0.0")
        self.assertEqual(tarif["commit"], "613c86743cc912c1dbbbf7a8c54ac472184b5b05")
        efektler = tarif["efektler"]
        self.assertEqual(len(efektler), 20)
        self.assertEqual(
            set(efektler.keys()),
            {
                "kesik", "vurus", "damga", "whoosh", "whoosh_uzun", "para", "riser", "dusus", "uyari", "fren",
                "catirti", "darbe", "alt_dusus", "braam", "savur", "gerilim", "deklansor", "yirt", "kalp", "tok",
            },
        )
        toplam_varyant = sum(len(e["tohumlar"]) for e in efektler.values())
        self.assertEqual(toplam_varyant, 57)
        for ad, ef in efektler.items():
            with self.subTest(ad):
                if ef["hedefTepeSn"] is None:
                    self.assertIn("enCokSn", ef)
                else:
                    self.assertIn("tepeOncesiSn", ef)
                    self.assertIn("tepeSonrasiSn", ef)

    def test_denetle_sorunlari_yakalar(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp)
            tarif_yolu = kok / "tarif.json"
            cikti = kok / "cikti"
            cikti.mkdir()

            tarif = {
                "surum": "1.0.0",
                "commit": "abc",
                "efektler": {
                    "kesik": {
                        "ses": "hit/drop",
                        "tohumlar": [0],
                        "hedefLufs": -16.8,
                        "hedefTepeSn": None,
                        "enCokSn": 0.8,
                    }
                },
            }
            tarif_yolu.write_text(json.dumps(tarif), encoding="utf-8")

            wav_yolu = cikti / "kesik-1.wav"
            wav_yaz(wav_yolu, _sinus(0.2, 440.0, db_to_lin(-6.0)), ORNEK_HIZI, bit=16)
            sha = hashlib.sha256(wav_yolu.read_bytes()).hexdigest()

            katalog = {
                "surum": "1.0.0",
                "commit": "abc",
                "efektler": {
                    "kesik": {
                        "ses": "hit/drop",
                        "hedefTepeSn": None,
                        "varyantlar": [
                            {
                                "dosya": "kesik-1.wav",
                                "tohum": 0,
                                "tepeSn": 0.05,
                                "kazancDb": 0.0,
                                "sha256": sha,
                            }
                        ],
                    }
                },
            }
            katalog_yolu = cikti / "katalog.json"
            katalog_yolu.write_text(json.dumps(katalog), encoding="utf-8")

            # Temiz durum
            self.assertEqual(eu.denetle(tarif_yolu, cikti), [])
            self.assertEqual(eu.main(["--denetle", "--tarif", str(tarif_yolu), "--cikti", str(cikti)]), 0)

            # 1) Bozuk sha256
            katalog["efektler"]["kesik"]["varyantlar"][0]["sha256"] = "0" * 64
            katalog_yolu.write_text(json.dumps(katalog), encoding="utf-8")
            self.assertTrue(any("sha256" in s for s in eu.denetle(tarif_yolu, cikti)))
            self.assertEqual(eu.main(["--denetle", "--tarif", str(tarif_yolu), "--cikti", str(cikti)]), 1)

            # 2) Eksik dosya
            katalog["efektler"]["kesik"]["varyantlar"][0]["sha256"] = sha
            katalog_yolu.write_text(json.dumps(katalog), encoding="utf-8")
            wav_yolu.unlink()
            self.assertTrue(any("eksik dosya" in s for s in eu.denetle(tarif_yolu, cikti)))

            # 3) Tarif-katalog uyuşmazlığı (ses, tohum, hedefTepeSn)
            wav_yaz(wav_yolu, _sinus(0.2, 440.0, db_to_lin(-6.0)), ORNEK_HIZI, bit=16)
            katalog["efektler"]["kesik"]["ses"] = "boom/deep"
            katalog["efektler"]["kesik"]["hedefTepeSn"] = 0.23
            katalog["efektler"]["kesik"]["varyantlar"][0]["tohum"] = 9
            katalog["efektler"]["kesik"]["varyantlar"][0]["sha256"] = hashlib.sha256(wav_yolu.read_bytes()).hexdigest()
            katalog_yolu.write_text(json.dumps(katalog), encoding="utf-8")
            sorunlar = "\n".join(eu.denetle(tarif_yolu, cikti))
            self.assertIn("ses uyuşmuyor", sorunlar)
            self.assertIn("hedefTepeSn uyuşmuyor", sorunlar)
            self.assertIn("tohumlar uyuşmuyor", sorunlar)


if __name__ == "__main__":
    unittest.main()
