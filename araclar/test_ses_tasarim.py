"""ses_tasarim.py Earshot ve kütüphane efekt kaynağı birim testleri."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ses_tasarim as st
from ses_ortak import ORNEK_HIZI, db_to_lin, wav_yaz


def _darbe_wav_yaz(
    yol: Path,
    sure_sn: float,
    tepe_sn: float,
    genlik: float = 0.6,
    bas_genlik: float = 0.0,
    sr: int = ORNEK_HIZI,
) -> None:
    """Belirli saniyede kesin tepe içeren 48 kHz stereo 16-bit WAV yazar."""
    n = int(round(sure_sn * sr))
    veri = np.zeros((n, 2), dtype=np.float64)
    if bas_genlik > 0.0:
        veri[: min(n, 32)] = bas_genlik
    idx = min(n - 1, max(0, int(round(tepe_sn * sr))))
    veri[idx] = genlik
    wav_yaz(yol, veri, sr=sr, bit=16)


def _katalog_yaz(klasor: Path, efektler: dict[str, Any]) -> None:
    """Yapay Earshot katalog.json dosyası yazar."""
    veri = {
        "surum": "1.0.0",
        "commit": "613c86743cc912c1dbbbf7a8c54ac472184b5b05",
        "efektler": efektler,
    }
    (klasor / "katalog.json").write_text(json.dumps(veri), encoding="utf-8")


def _tepe_sn(sinyal: np.ndarray, sr: int = ORNEK_HIZI) -> float:
    """Stereo sinyalde mutlak en yüksek örneğin zamanını (saniye) döndürür."""
    return float(np.argmax(np.abs(sinyal).max(axis=1))) / float(sr)


class TestEarshotMiks(unittest.TestCase):
    def setUp(self) -> None:
        self._gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self._gecici.name)
        self.earshot = self.kok / "earshot"
        self.kutuphane = self.kok / "kutuphane"
        self.earshot.mkdir()
        self.kutuphane.mkdir()

        st._onbellek.clear()
        st._earshot_onbellek.clear()

        self._yama_earshot = mock.patch.object(st, "EARSHOT_KLASORU", self.earshot)
        self._yama_kutuphane = mock.patch.object(st, "KUTUPHANE", self.kutuphane)
        self._yama_earshot.start()
        self._yama_kutuphane.start()

        # Yapay Earshot WAV'ları ve kataloğu
        _darbe_wav_yaz(self.earshot / "whoosh-1.wav", sure_sn=0.80, tepe_sn=0.40, genlik=0.4)
        _darbe_wav_yaz(self.earshot / "kesik-1.wav", sure_sn=0.20, tepe_sn=0.05, genlik=0.5, bas_genlik=0.1)
        _darbe_wav_yaz(self.earshot / "kesik-2.wav", sure_sn=0.20, tepe_sn=0.11, genlik=0.7, bas_genlik=0.1)
        _darbe_wav_yaz(self.earshot / "riser-1.wav", sure_sn=1.60, tepe_sn=1.40, genlik=0.6)
        _darbe_wav_yaz(self.earshot / "vurus-1.wav", sure_sn=0.30, tepe_sn=0.01, genlik=0.5, bas_genlik=0.2)

        self.katalog_efektler: dict[str, Any] = {
            "whoosh": {
                "ses": "whoosh",
                "hedefTepeSn": 0.25,
                "varyantlar": [
                    {"dosya": "whoosh-1.wav", "tohum": 0, "tepeSn": 0.40, "kazancDb": 2.0, "sha256": "0"}
                ],
            },
            "kesik": {
                "ses": "cut",
                "hedefTepeSn": None,
                "varyantlar": [
                    {"dosya": "kesik-1.wav", "tohum": 0, "tepeSn": 0.05, "kazancDb": 0.0, "sha256": "1"},
                    {"dosya": "kesik-2.wav", "tohum": 1, "tepeSn": 0.11, "kazancDb": 0.0, "sha256": "2"},
                ],
            },
            "riser": {
                "ses": "riser",
                "hedefTepeSn": 1.50,
                "varyantlar": [
                    {"dosya": "riser-1.wav", "tohum": 0, "tepeSn": 1.40, "kazancDb": 0.0, "sha256": "3"}
                ],
            },
            "vurus": {
                "ses": "hit",
                "hedefTepeSn": None,
                "varyantlar": [
                    {"dosya": "vurus-1.wav", "tohum": 0, "tepeSn": 0.01, "kazancDb": 0.0, "sha256": "4"}
                ],
            },
        }
        _katalog_yaz(self.earshot, self.katalog_efektler)

    def tearDown(self) -> None:
        self._yama_earshot.stop()
        self._yama_kutuphane.stop()
        st._onbellek.clear()
        st._earshot_onbellek.clear()
        self._gecici.cleanup()

    def test_tepe_hizali_ses_dogru_anda_oturur(self) -> None:
        toplam = 3 * ORNEK_HIZI
        olaylar = [{"t": 1.0, "efekt": "whoosh", "db": 0.0}]
        kanal = st._olaylari_yerlestir(
            toplam, olaylar, np.random.SeedSequence(1), efekt_kaynak="earshot", video_id="vid1"
        )
        self.assertAlmostEqual(_tepe_sn(kanal), 1.25, delta=0.001)
        beklenen_tepe = 0.4 * db_to_lin(2.0) * db_to_lin(-1.5)
        self.assertAlmostEqual(float(np.abs(kanal).max()), beklenen_tepe, delta=0.005)

    def test_baslangic_hizali_ses_t_aninda_baslar(self) -> None:
        toplam = 2 * ORNEK_HIZI
        olaylar = [{"t": 0.80, "efekt": "vurus", "db": 0.0}]
        kanal = st._olaylari_yerlestir(
            toplam, olaylar, np.random.SeedSequence(2), efekt_kaynak="earshot", video_id="vid1"
        )
        ilk_ornek = int(np.argmax(np.abs(kanal).max(axis=1) > 1e-4))
        self.assertAlmostEqual(ilk_ornek / ORNEK_HIZI, 0.80, delta=0.001)
        self.assertAlmostEqual(_tepe_sn(kanal), 0.81, delta=0.001)

    def test_sifir_civari_tepe_hizali_ses_kirpilir_ve_tepe_korunur(self) -> None:
        toplam = 2 * ORNEK_HIZI
        # bas_sn = 0.02 + 0.25 - 0.40 = -0.13 < 0; baştan kırpılır, tepe 0.27 sn'de kalır
        olaylar = [{"t": 0.02, "efekt": "whoosh", "db": 0.0}]
        kanal = st._olaylari_yerlestir(
            toplam, olaylar, np.random.SeedSequence(3), efekt_kaynak="earshot", video_id="vid1"
        )
        self.assertAlmostEqual(_tepe_sn(kanal), 0.27, delta=0.001)

    def test_art_arda_ayni_efekt_farkli_varyant_secer(self) -> None:
        toplam = 3 * ORNEK_HIZI
        olaylar = [
            {"t": 0.50, "efekt": "kesik", "db": 0.0},
            {"t": 1.50, "efekt": "kesik", "db": 0.0},
        ]
        kanal = st._olaylari_yerlestir(
            toplam, olaylar, np.random.SeedSequence(4), efekt_kaynak="earshot", video_id="vid1"
        )
        ilk_parca = kanal[int(0.50 * ORNEK_HIZI) : int(0.80 * ORNEK_HIZI)]
        ikinci_parca = kanal[int(1.50 * ORNEK_HIZI) : int(1.80 * ORNEK_HIZI)]
        self.assertNotAlmostEqual(_tepe_sn(ilk_parca), _tepe_sn(ikinci_parca), delta=0.01)

    def test_ayni_girdi_ayni_cikti(self) -> None:
        toplam = 3 * ORNEK_HIZI
        olaylar = [
            {"t": 0.50, "efekt": "kesik", "db": -1.0},
            {"t": 1.20, "efekt": "whoosh", "db": 0.0},
            {"t": 1.80, "efekt": "tik", "db": -2.0},
        ]
        a = st._olaylari_yerlestir(
            toplam, olaylar, np.random.SeedSequence(99), efekt_kaynak="earshot", video_id="vid-det"
        )
        b = st._olaylari_yerlestir(
            toplam, olaylar, np.random.SeedSequence(99), efekt_kaynak="earshot", video_id="vid-det"
        )
        self.assertTrue(np.array_equal(a, b))

    def test_hiza_tepe_riser_ayni_andaki_vurusla_seyreltmeden_sag_cikar(self) -> None:
        katalog = st._earshot_katalog_oku()
        olaylar = [
            {"t": 3.0, "efekt": "riser", "db": 0.0, "hiza": "tepe"},
            {"t": 3.0, "efekt": "vurus", "db": 0.0},
        ]
        hizali = st._hiza_uygula(olaylar, "earshot", katalog)
        seyrek = st._seyrelt(hizali)
        self.assertEqual([o["efekt"] for o in seyrek], ["riser", "vurus"])
        self.assertAlmostEqual(float(seyrek[0]["t"]), 1.5, places=6)

        # İkinci kez kaydırılmamalı: yalnız riser yerleştirildiğinde tepe 3.0 sn'de oturmalı
        kanal = st._olaylari_yerlestir(
            5 * ORNEK_HIZI,
            [seyrek[0]],
            np.random.SeedSequence(5),
            efekt_kaynak="earshot",
            video_id="vid-r",
            katalog=katalog,
        )
        self.assertAlmostEqual(_tepe_sn(kanal), 3.0, delta=0.001)

    def test_hatalar(self) -> None:
        toplam = 2 * ORNEK_HIZI
        tohum = np.random.SeedSequence(6)

        # Geçersiz kaynak
        with self.assertRaises(ValueError) as cm:
            st._olaylari_yerlestir(toplam, [], tohum, efekt_kaynak="bilinmeyen")
        self.assertIn("kutuphane", str(cm.exception))
        self.assertIn("earshot", str(cm.exception))

        # Kütüphanede hiza: tepe
        with self.assertRaises(ValueError):
            st._olaylari_yerlestir(
                toplam,
                [{"t": 1.0, "efekt": "riser", "hiza": "tepe"}],
                tohum,
                efekt_kaynak="kutuphane",
            )

        # Geçersiz hiza değeri
        with self.assertRaises(ValueError):
            st._olaylari_yerlestir(
                toplam,
                [{"t": 1.0, "efekt": "riser", "hiza": "son"}],
                tohum,
                efekt_kaynak="earshot",
            )

        # hedefTepeSn'si null olan efekte hiza: tepe
        with self.assertRaises(ValueError):
            st._olaylari_yerlestir(
                toplam,
                [{"t": 1.0, "efekt": "vurus", "hiza": "tepe"}],
                tohum,
                efekt_kaynak="earshot",
            )

        # Eksik WAV
        (self.earshot / "vurus-1.wav").unlink()
        st._earshot_onbellek.clear()
        with self.assertRaises(FileNotFoundError) as cm_wav:
            st._olaylari_yerlestir(
                toplam,
                [{"t": 0.5, "efekt": "vurus"}],
                tohum,
                efekt_kaynak="earshot",
            )
        self.assertIn("npm run efekt", str(cm_wav.exception))

        # Eksik katalog
        (self.earshot / "katalog.json").unlink()
        with self.assertRaises(FileNotFoundError) as cm_kat:
            st._olaylari_yerlestir(
                toplam,
                [{"t": 0.5, "efekt": "kesik"}],
                tohum,
                efekt_kaynak="earshot",
            )
        self.assertIn("npm run efekt", str(cm_kat.exception))

    def test_earshot_kipinde_kutuphane_okunmaz(self) -> None:
        # Kütüphaneye bozuk dosyalar koy; okunsaydı wav_oku hata verirdi
        (self.kutuphane / "kesik.wav").write_bytes(b"BOZUK_WAV_VERISI")
        (self.kutuphane / "tik.wav").write_bytes(b"BOZUK_WAV_VERISI")

        toplam = 2 * ORNEK_HIZI
        olaylar = [
            {"t": 0.3, "efekt": "kesik", "db": 0.0},
            {"t": 0.9, "efekt": "tik", "db": 0.0},  # Katalogda yok -> efekt_uret
        ]
        with mock.patch.object(st, "_efekt_al", side_effect=AssertionError("_efekt_al çağrılmamalı")):
            kanal = st._olaylari_yerlestir(
                toplam, olaylar, np.random.SeedSequence(7), efekt_kaynak="earshot", video_id="vid-k"
            )
        self.assertGreater(float(np.abs(kanal).max()), 0.01)

    def _main_calistir(self, vid: str) -> tuple[int, int, str, Path]:
        """Kaynak alanı olmayan bir ses.json ile main'i çalıştırır: (kod, _efekt_al çağrısı, konsol, çıktı)."""
        vid_klasor = self.kok / "src" / "videolar" / vid
        vid_klasor.mkdir(parents=True)
        ses_json = {
            "sureSn": 1.5,
            "bpm": 120,
            "tarz": "gerilim",
            "olaylar": [{"t": 0.4, "efekt": "tik", "db": 0.0}],
        }
        (vid_klasor / "ses.json").write_text(json.dumps(ses_json), encoding="utf-8")
        cikti = self.kok / "ozel" / f"{vid}.wav"
        t = np.arange(int(round(1.5 * ORNEK_HIZI)), dtype=np.float64) / ORNEK_HIZI
        sahte_muzik = np.column_stack([0.1 * np.sin(2.0 * np.pi * 440.0 * t)] * 2)
        buf = io.StringIO()
        with (
            mock.patch.object(st, "PROJE_KOKU", self.kok),
            mock.patch.object(st, "MUZIK_KLASORU", self.kok / "muzik"),
            mock.patch.object(st, "muzik_uret", return_value=sahte_muzik),
            mock.patch.object(st, "_efekt_al", wraps=st._efekt_al) as sarmal,
            contextlib.redirect_stdout(buf),
        ):
            kod = st.main([vid, "--cikti", str(cikti)])
        return kod, sarmal.call_count, buf.getvalue(), cikti

    def test_yeni_videoda_varsayilan_earshot(self) -> None:
        kod, eski_cagri, konsol, cikti = self._main_calistir("yeni-video")
        self.assertEqual((kod, eski_cagri), (0, 0))
        self.assertIn("Efekt kaynağı: earshot", konsol)
        self.assertTrue(cikti.is_file())

    def test_eski_videoda_varsayilan_kutuphane(self) -> None:
        self.assertEqual(len(st.ESKI_VIDEOLAR), 10)
        kod, eski_cagri, konsol, cikti = self._main_calistir("tablo")
        self.assertEqual((kod, eski_cagri), (0, 1))
        self.assertIn("Efekt kaynağı: kutuphane (ElevenLabs; ücretsiz planda ticari hak yok)", konsol)
        self.assertTrue(cikti.is_file())


    def test_olcum_hedef_disindaysa_eski_miks_korunur(self) -> None:
        cikti = self.kok / "ozel" / "kisik.wav"
        cikti.parent.mkdir(parents=True)
        cikti.write_bytes(b"ESKI_MIKS")
        kisik = lambda x, sr=ORNEK_HIZI: np.asarray(x) * 0.0 + 1e-4
        with (
            mock.patch.object(st, "_master_isle", side_effect=kisik),
            mock.patch.object(sys, "stderr", io.StringIO()) as err,
        ):
            kod, _, _, yol = self._main_calistir("kisik")
        self.assertEqual(kod, 1)
        self.assertEqual(yol, cikti)
        self.assertEqual(cikti.read_bytes(), b"ESKI_MIKS")
        self.assertEqual(list(cikti.parent.glob("*.tmp")), [])
        self.assertIn("hedef dışında", err.getvalue())

class TestKancaSesi(unittest.TestCase):
    def test_yalniz_ilk_sahnenin_efektleri_degisir(self) -> None:
        eski = [{"t": 0.1, "efekt": "vurus"}, {"t": 2.4, "efekt": "kesik"}, {"t": 5, "yazi": "fosfor"}]
        yeni = [{"t": 1, "efekt": "damga"}]
        self.assertEqual(st.kancayi_uygula(eski, yeni, 2.4), yeni + eski[1:])
        self.assertEqual(len(eski), 3)

    def test_ilk_sahne_disindaki_efekt_reddedilir(self) -> None:
        with self.assertRaisesRegex(ValueError, "dışında"):
            st.kancayi_uygula([], [{"t": 2.4, "efekt": "damga"}], 2.4)

    def test_plan_kancayla_ve_kancasiz(self) -> None:
        asil = st.plan_oku("ornek", False)["olaylar"]
        kanca = st.plan_oku("ornek", False, kanca="soru")["olaylar"]
        self.assertEqual([o for o in asil if o["t"] >= 2.4], [o for o in kanca if o["t"] >= 2.4])
        self.assertNotEqual(asil, kanca)
        with self.assertRaisesRegex(ValueError, "Olanlar: harita, soru"):
            st.plan_oku("ornek", False, kanca="yok")


class TestMasterOlcum(unittest.TestCase):
    def _olcum_say(self, sinyal: np.ndarray) -> tuple[np.ndarray, int, int, int]:
        with (
            mock.patch.object(st, "lufs_olc", wraps=st.lufs_olc) as lufs_m,
            mock.patch.object(st, "true_peak_db", wraps=st.true_peak_db) as tp_m,
            mock.patch.object(st, "_ileri_bakisli_sinirlayici", wraps=st._ileri_bakisli_sinirlayici) as sinir_m,
        ):
            cikti = st._master_isle(sinyal, sr=ORNEK_HIZI)
        tur = sum(1 for c in sinir_m.call_args_list if c.kwargs.get("tavan_dbtp") == -1.40)
        return cikti, tur, lufs_m.call_count, tp_m.call_count

    def test_lufs_ve_tp_tekrar_olculmez(self) -> None:
        t = np.arange(ORNEK_HIZI, dtype=np.float64) / ORNEK_HIZI
        # Tek turda yakınsayan düz sinyal
        duz = np.column_stack([0.2 * np.sin(2.0 * np.pi * 440.0 * t)] * 2)
        _, tur_duz, lufs_duz, tp_duz = self._olcum_say(duz)
        self.assertEqual(tur_duz, 1)
        self.assertEqual(lufs_duz, tur_duz + 2)
        self.assertEqual(tp_duz, tur_duz)

        # Yüksek tepe faktörlü sinyal: sınırlayıcı birden çok tur zorlar
        darbeli = np.zeros((ORNEK_HIZI, 2), dtype=np.float64)
        darbe_n = int(0.002 * ORNEK_HIZI)
        darbe = np.sin(2.0 * np.pi * 500.0 * np.arange(darbe_n, dtype=np.float64) / ORNEK_HIZI)
        for an in (0.1, 0.3, 0.5, 0.7, 0.9):
            bas = int(an * ORNEK_HIZI)
            darbeli[bas : bas + darbe_n, 0] = darbe
            darbeli[bas : bas + darbe_n, 1] = darbe
        cikti, tur_darbe, lufs_darbe, tp_darbe = self._olcum_say(darbeli)
        self.assertGreaterEqual(tur_darbe, 2)
        self.assertEqual(lufs_darbe, tur_darbe + 2)
        self.assertEqual(tp_darbe, tur_darbe)
        self.assertTrue(np.all(np.isfinite(cikti)))


class TestAnSesi(unittest.TestCase):
    def setUp(self) -> None:
        self._gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self._gecici.name)
        self.earshot = self.kok / "earshot"
        self.earshot.mkdir()
        st._onbellek.clear()
        st._earshot_onbellek.clear()
        self._yama_earshot = mock.patch.object(st, "EARSHOT_KLASORU", self.earshot)
        self._yama_earshot.start()

        # Yapay an sesleri (üretilmemiş gerçek kayıtlara bağlı değil)
        t = np.arange(int(round(0.60 * ORNEK_HIZI)), dtype=np.float64) / ORNEK_HIZI
        ton = 0.4 * np.sin(2.0 * np.pi * 600.0 * t)
        wav_yaz(self.earshot / "savur-1.wav", np.column_stack([ton, ton]), sr=ORNEK_HIZI, bit=16)
        _darbe_wav_yaz(self.earshot / "catirti-1.wav", sure_sn=0.20, tepe_sn=0.03, genlik=0.6)
        _darbe_wav_yaz(self.earshot / "darbe-1.wav", sure_sn=0.20, tepe_sn=0.03, genlik=0.5)
        _darbe_wav_yaz(self.earshot / "alt_dusus-1.wav", sure_sn=0.20, tepe_sn=0.03, genlik=0.4)
        _darbe_wav_yaz(self.earshot / "vurus-1.wav", sure_sn=0.20, tepe_sn=0.01, genlik=0.5, bas_genlik=0.2)

        _katalog_yaz(
            self.earshot,
            {
                "savur": {
                    "ses": "whoosh_fast/reverse",
                    "hedefTepeSn": 0.30,
                    "varyantlar": [{"dosya": "savur-1.wav", "tohum": 0, "tepeSn": 0.30, "kazancDb": 0.0, "sha256": "0"}],
                },
                "catirti": {
                    "ses": "door/slam",
                    "hedefTepeSn": 0.03,
                    "varyantlar": [{"dosya": "catirti-1.wav", "tohum": 0, "tepeSn": 0.03, "kazancDb": 0.0, "sha256": "1"}],
                },
                "darbe": {
                    "ses": "impact/punch",
                    "hedefTepeSn": 0.03,
                    "varyantlar": [{"dosya": "darbe-1.wav", "tohum": 0, "tepeSn": 0.03, "kazancDb": 0.0, "sha256": "2"}],
                },
                "alt_dusus": {
                    "ses": "sub_drop/punch",
                    "hedefTepeSn": 0.03,
                    "varyantlar": [{"dosya": "alt_dusus-1.wav", "tohum": 0, "tepeSn": 0.03, "kazancDb": 0.0, "sha256": "3"}],
                },
                "vurus": {
                    "ses": "boom/deep",
                    "hedefTepeSn": None,
                    "varyantlar": [{"dosya": "vurus-1.wav", "tohum": 0, "tepeSn": 0.01, "kazancDb": 0.0, "sha256": "4"}],
                },
            },
        )

    def tearDown(self) -> None:
        self._yama_earshot.stop()
        st._onbellek.clear()
        st._earshot_onbellek.clear()
        self._gecici.cleanup()

    def test_seyrelt_an_yokken_ayni_an_varken_yakini_atar(self) -> None:
        ansiz = [
            {"t": 1.0, "efekt": "vurus", "db": 0.0},
            {"t": 1.3, "efekt": "whoosh", "db": 0.0},
            {"t": 2.5, "efekt": "damga", "db": 0.0},
            {"t": 2.7, "efekt": "pop", "db": 0.0},
        ]
        s_ansiz = st._seyrelt(ansiz)
        self.assertEqual([(o["t"], o["efekt"], o["db"]) for o in s_ansiz], [(1.0, "vurus", -2.0), (2.5, "damga", -2.0)])

        katalog = st._earshot_katalog_oku()
        karisik = [
            {"t": 2.0, "efekt": "catirti", "db": 0.0, "hiza": "tepe", "an": "carpma", "anT": 2.0},
            {"t": 2.0, "efekt": "darbe", "db": -1.0, "hiza": "tepe", "an": "carpma", "anT": 2.0, "katman": True},
            {"t": 2.5, "efekt": "vurus", "db": 0.0},   # anT=2.0'a 0.5 sn -> atılır
            {"t": 3.2, "efekt": "vurus", "db": 0.0},   # anT=2.0'a 1.2 sn -> kalır
        ]
        seyrek = st._seyrelt(st._hiza_uygula(karisik, "earshot", katalog))
        self.assertEqual([o["efekt"] for o in seyrek], ["catirti", "darbe", "vurus"])
        self.assertEqual([o["db"] for o in seyrek], [0.0, -1.0, -2.0])
        self.assertAlmostEqual(seyrek[2]["t"], 3.2)

    def test_savurma_pan_yonu(self) -> None:
        toplam = 2 * ORNEK_HIZI
        rms = lambda a: float(np.sqrt(np.mean(a * a)))
        for yon, bas_sag in ((1, True), (-1, False)):
            with self.subTest(yon=yon):
                olay = [{"t": 1.0, "efekt": "savur", "db": -1.0, "hiza": "tepe", "an": "savurma", "anT": 1.0,
                         "pan": [0.8, -0.8] if yon == 1 else [-0.8, 0.8]}]
                kanal = st._olaylari_yerlestir(
                    toplam, olay, np.random.SeedSequence(11), efekt_kaynak="earshot", video_id="v"
                )
                bas_bol = kanal[int(0.72 * ORNEK_HIZI) : int(0.82 * ORNEK_HIZI)]
                son_bol = kanal[int(1.18 * ORNEK_HIZI) : int(1.28 * ORNEK_HIZI)]
                if bas_sag:
                    self.assertGreater(rms(bas_bol[:, 1]), rms(bas_bol[:, 0]))
                    self.assertGreater(rms(son_bol[:, 0]), rms(son_bol[:, 1]))
                else:
                    self.assertGreater(rms(bas_bol[:, 0]), rms(bas_bol[:, 1]))
                    self.assertGreater(rms(son_bol[:, 1]), rms(son_bol[:, 0]))

    def test_seslendirme_ducking_an_kanali(self) -> None:
        n = ORNEK_HIZI
        t = np.arange(n, dtype=np.float64) / ORNEK_HIZI
        ses = np.column_stack([0.3 * np.sin(2.0 * np.pi * 400.0 * t)] * 2)
        ton = np.column_stack([0.2 * np.sin(2.0 * np.pi * 800.0 * t)] * 2)

        iki = st._seslendirme_ducking_uygula(ton, ton, ses, sr=ORNEK_HIZI)
        self.assertEqual(len(iki), 2)

        uc = st._seslendirme_ducking_uygula(ton, ton, ses, sr=ORNEK_HIZI, an_kanali=ton)
        self.assertEqual(len(uc), 3)
        _, ef_cik, an_cik = uc
        rms = lambda a: float(np.sqrt(np.mean(a * a)))
        dilim = slice(int(0.3 * ORNEK_HIZI), int(0.9 * ORNEK_HIZI))
        an_kisma_db = -20.0 * np.log10(rms(an_cik[dilim]) / rms(ton[dilim]))
        ef_kisma_db = -20.0 * np.log10(rms(ef_cik[dilim]) / rms(ton[dilim]))
        self.assertGreater(an_kisma_db, 2.0)
        self.assertLessEqual(an_kisma_db, 3.0 + 1e-6)
        self.assertGreater(ef_kisma_db, 6.0)

    def test_kutuphane_kaynakla_an_ve_esit_eskimesi(self) -> None:
        vid_kl = self.kok / "src/videolar/deneme"
        vid_kl.mkdir(parents=True)

        # 1) kutuphane + an -> hata
        (vid_kl / "ses.json").write_text(
            json.dumps({
                "sureSn": 5.0,
                "bpm": 120,
                "tarz": "gerilim",
                "efektKaynak": "kutuphane",
                "olaylar": [{"t": 1.0, "an": "carpma"}],
            }),
            encoding="utf-8",
        )
        with mock.patch.object(st, "PROJE_KOKU", self.kok):
            with self.assertRaisesRegex(ValueError, "earshot"):
                st.plan_oku("deneme", False)

        # 2) Güncel ve eskimiş ses.esit.json denetimi (uzatılan bölümde genislet kuralıyla t=5.5 -> 5.5)
        (vid_kl / "esitleme.json").write_text(
            json.dumps({"sureSn": 12.0, "capa": [[0, 0], [5, 5], [10, 12]]}),
            encoding="utf-8",
        )
        (vid_kl / "ses.json").write_text(
            json.dumps({
                "sureSn": 10.0,
                "bpm": 120,
                "tarz": "gerilim",
                "olaylar": [{"t": 5.5, "an": "carpma", "guc": 1.0}],
            }),
            encoding="utf-8",
        )
        (vid_kl / "ses.esit.json").write_text(
            json.dumps({
                "sureSn": 12.0,
                "bpm": 120,
                "tarz": "gerilim",
                "olaylar": [{"t": 5.5, "an": "carpma", "guc": 1.0}],
            }),
            encoding="utf-8",
        )
        with mock.patch.object(st, "PROJE_KOKU", self.kok):
            plan = st.plan_oku("deneme", False)
            self.assertEqual(plan["video_id"], "deneme")
            self.assertEqual(len(plan["anlar"]), 1)
            ef, an_k = st.efekt_kanallari(plan, int(round(12.0 * ORNEK_HIZI)))
            self.assertIsNotNone(an_k)
            self.assertEqual(float(np.abs(ef).max()), 0.0)
            self.assertGreater(float(np.abs(an_k).max()), 0.0)

            # Zaman > 2 ms kayınca eskimiş hatası
            (vid_kl / "ses.json").write_text(
                json.dumps({
                    "sureSn": 10.0,
                    "bpm": 120,
                    "tarz": "gerilim",
                    "olaylar": [{"t": 5.51, "an": "carpma", "guc": 1.0}],
                }),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "esitle.py"):
                st.plan_oku("deneme", False)

            # İki dosyada da an yokken esitleme.json okunmaz
            (vid_kl / "esitleme.json").unlink()
            for ad in ("ses.json", "ses.esit.json"):
                (vid_kl / ad).write_text(
                    json.dumps({
                        "sureSn": 5.0,
                        "bpm": 120,
                        "tarz": "gerilim",
                        "olaylar": [{"t": 1.0, "efekt": "vurus"}],
                    }),
                    encoding="utf-8",
                )
            plan_ansiz = st.plan_oku("deneme", False)
            self.assertEqual(plan_ansiz["anlar"], [])
            _, an_yok = st.efekt_kanallari(plan_ansiz, int(round(5.0 * ORNEK_HIZI)))
            self.assertIsNone(an_yok)


if __name__ == "__main__":
    unittest.main()
