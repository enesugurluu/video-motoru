"""araclar/ses_dinle.py ve ses_oneri.py --vurus testleri."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ses_dinle
import ses_oneri
import ses_tasarim
from ses_muzik import muzik_uret
from ses_ortak import wav_yaz

SR = ses_dinle.SR


def _davul(bpm: float, ilk: float, sure: float = 16.0) -> np.ndarray:
    """Vuruşta bas davul, vuruş arasında tiz zil: fazın yarım kaymaya yatkın olduğu durum."""
    rng = np.random.default_rng(3)
    y = np.zeros(int(sure * SR))
    t = np.arange(int(0.12 * SR)) / SR
    bas = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 25)
    zil = rng.normal(size=t.size) * np.exp(-t * 60) * 0.5
    aralik = 60.0 / bpm
    for ses, kayma in ((bas, 0.0), (zil, aralik / 2)):
        for an in np.arange(ilk + kayma, sure - 0.2, aralik):
            i = int(an * SR)
            y[i : i + t.size] += ses
    return (0.5 * y).astype(np.float32)


def _izgara_sapmasi(vuruslar: list[float], bpm: float, ilk: float) -> float:
    aralik = 60.0 / bpm
    fark = (np.asarray(vuruslar) - ilk + aralik / 2) % aralik - aralik / 2
    return float(np.max(np.abs(fark)))


class TestVurus(unittest.TestCase):
    def test_tempo_ve_faz(self) -> None:
        r = ses_dinle.vuruslari_bul(_davul(100, 0.25), 100)
        self.assertTrue(r["belirgin"])
        self.assertAlmostEqual(r["bpm"], 100, delta=0.3)
        self.assertLess(_izgara_sapmasi(r["vuruslar"], 100, 0.25), 0.034)

    def test_yanlis_ipucu_muzigi_ezmez(self) -> None:
        r = ses_dinle.vuruslari_bul(_davul(120, 0.1), 97)
        self.assertAlmostEqual(r["bpm"], 120, delta=0.4)

    def test_motorun_muziginde_uclu_yanilgi_yok(self) -> None:
        # Düz beat_track bu müziği 100 BPM sanıyor
        bolum = [{"bas": 0, "son": 14, "yogunluk": 3}]
        m = muzik_uret(14, 150, "tekno", bolum, [], np.random.default_rng(1), sr=48000)
        with tempfile.TemporaryDirectory() as d:
            wav_yaz(Path(d) / "m.wav", m)
            y = ses_dinle.ses_oku(Path(d) / "m.wav")
        r = ses_dinle.vuruslari_bul(y, 150)
        self.assertAlmostEqual(r["bpm"], 150, delta=0.5)
        self.assertLess(_izgara_sapmasi(r["vuruslar"], 150, 0.0), 0.034)

    def test_vurussuz_ses_belirgin_degil(self) -> None:
        rng = np.random.default_rng(5)
        t = np.arange(16 * SR) / SR
        for ad, y in (
            ("gürültü", 0.1 * rng.normal(size=t.size)),
            ("sabit ton", 0.3 * np.sin(2 * np.pi * 110 * t)),
            ("sessizlik", np.zeros(t.size)),
            ("çok kısa", np.ones(100)),
        ):
            with self.subTest(ad):
                self.assertFalse(ses_dinle.vuruslari_bul(y.astype(np.float32), 100)["belirgin"])


class TestCozumleme(unittest.TestCase):
    def test_guclu_an(self) -> None:
        t = np.arange(12 * SR) / SR
        y = np.where(t < 6, 0.05, 0.5) * np.sin(2 * np.pi * 220 * t)
        r = ses_dinle.guclu_anlar(y.astype(np.float32))
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(r[0]["t"], 6.0, delta=0.1)
        self.assertAlmostEqual(r[0]["db"], 20.0, delta=1.0)

    def test_one_cikan_sozcuk(self) -> None:
        kelimeler = [{"k": "kelime", "b": i * 0.5, "s": i * 0.5 + 0.4} for i in range(12)]
        y = np.zeros(6 * SR)
        for i, k in enumerate(kelimeler):
            t = np.arange(int(0.4 * SR)) / SR
            guc, hz = (0.8, 220) if i == 7 else (0.2, 120 + i % 3)
            y[int(k["b"] * SR) : int(k["b"] * SR) + t.size] = guc * np.sin(2 * np.pi * hz * t)
        r = ses_dinle.one_cikanlar(y.astype(np.float32), kelimeler)
        self.assertIn(3.5, [s["t"] for s in r])
        self.assertEqual(max(r, key=lambda s: s["puan"])["t"], 3.5)


class TestAnOturtma(unittest.TestCase):
    VURUS = [i * 0.6 for i in range(20)]

    def _oner(self, olaylar: list[dict], **ek) -> list[dict]:
        return ses_dinle.an_vurus_onerileri(olaylar, self.VURUS, None, 12.0, **ek)

    def test_yakin_an_vurusa_ve_tam_kareye_gelir(self) -> None:
        r = self._oner([{"t": 2.33, "an": "carpma"}])
        self.assertEqual([(d["sira"], d["yeni"]) for d in r], [(0, 2.4)])

    def test_efekt_yazi_uzak_ve_oturmus_an_kalir(self) -> None:
        self.assertEqual(self._oner([
            {"t": 2.33, "efekt": "vurus"}, {"t": 2.33, "yazi": "fosfor"},
            {"t": 4.5, "an": "carpma"}, {"t": 6.02, "an": "carpma"},
        ]), [])

    def test_sahne_ve_sozcuk_basi_korunur(self) -> None:
        o = [{"t": 2.33, "an": "carpma"}]
        self.assertEqual(self._oner(o, sahne_baslari=[2.33]), [])
        self.assertEqual(self._oner(o, sozcuk_baslari=[2.30]), [])

    def test_an_araligi_bozulmaz(self) -> None:
        # İlki 2.4'e gitse ikinciye 0,6 sn'den yakın düşer
        self.assertEqual(self._oner([{"t": 2.33, "an": "carpma"}, {"t": 2.98, "an": "deklansor"}]), [])

    def test_capa_ile_video_zamani(self) -> None:
        capa = ([0.0, 10.0], [0.0, 20.0])
        r = ses_dinle.an_vurus_onerileri([{"t": 1.165, "an": "carpma"}], self.VURUS, capa, 10.0)
        self.assertEqual(r[0]["yeni"], 1.2)


class TestKomutlar(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.kok = Path(self._tmp.name)
        self._eski = (ses_dinle.PROJE_KOKU, ses_oneri.PROJE_KOKU)
        ses_dinle.PROJE_KOKU = ses_oneri.PROJE_KOKU = self.kok

    def tearDown(self) -> None:
        ses_dinle.PROJE_KOKU, ses_oneri.PROJE_KOKU = self._eski
        self._tmp.cleanup()

    def _video(self, vid: str = "deneme", bpm: float = 100) -> Path:
        klasor = self.kok / "src" / "videolar" / vid
        klasor.mkdir(parents=True)
        (klasor / "Video.tsx").write_text(
            "export const Video = () => (\n  <>\n    <Sahne bas={0} son={6} />\n    <Sahne bas={6} son={12} />\n  </>\n);\n", encoding="utf-8")
        ses = {"id": vid, "sureSn": 12, "bpm": bpm, "tarz": "tekno", "bolumler": [], "olaylar": [{"t": 2.33, "an": "carpma"}]}
        (klasor / "ses.json").write_text(json.dumps(ses), encoding="utf-8")
        (klasor / "esitleme.json").write_text(json.dumps({"sureSn": 12, "capa": [[0, 0], [12, 12]]}), encoding="utf-8")
        return klasor / "ses.json"

    @staticmethod
    def _kos(main, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            kod = main(argv)
        return kod, out.getvalue(), err.getvalue()

    def test_dinle_hazir_muzik_ve_bpm_uyarisi(self) -> None:
        yol = self._video(bpm=140)
        once = yol.read_bytes()
        wav_yaz(self.kok / "public" / "ses" / "muzik" / "deneme.wav", _davul(100, 0.0), sr=SR)
        kod, out, err = self._kos(ses_dinle.main, ["deneme"])
        self.assertEqual(kod, 0, err)
        self.assertIn("UYARI: ses.json bpm 140, müzik 100", out)
        self.assertEqual(yol.read_bytes(), once)
        r = json.loads((self.kok / "cikti" / "denetim" / "deneme" / "dinle.json").read_text(encoding="utf-8"))
        self.assertEqual(r["muzik"]["kaynak"], "dosya")

    def test_oneri_vurus_yalniz_istenince_ve_yazinca(self) -> None:
        yol = self._video()
        kod, out, err = self._kos(ses_oneri.main, ["deneme"])
        self.assertEqual(kod, 0, err)
        self.assertNotIn("vuruşa", out)
        kod, out, err = self._kos(ses_oneri.main, ["deneme", "--vurus"])
        self.assertEqual(kod, 0, err)
        self.assertIn("2.33 -> 2.4", out)
        self.assertIn("-- deneme --vurus --yaz", out)
        self.assertEqual(json.loads(yol.read_text())["olaylar"][0]["t"], 2.33)
        kod, out, err = self._kos(ses_oneri.main, ["deneme", "--vurus", "--yaz"])
        self.assertEqual(kod, 0, err)
        self.assertEqual(json.loads(yol.read_text())["olaylar"][0]["t"], 2.4)
        self.assertIn("npm run parca -- degisen deneme", out)
        self.assertEqual(len(list((self.kok / ".gecici" / "ses-oneri").glob("deneme-*.json"))), 1)

    def test_eski_video_yazilmaz(self) -> None:
        kod, _, err = self._kos(ses_oneri.main, [sorted(ses_tasarim.ESKI_VIDEOLAR)[0], "--vurus", "--yaz"])
        self.assertEqual(kod, 1)
        self.assertIn("değiştirilmez", err)

    def test_olmayan_video(self) -> None:
        kod, _, err = self._kos(ses_dinle.main, ["yok"])
        self.assertEqual(kod, 1)
        self.assertIn("ses.json bulunamadı", err)


if __name__ == "__main__":
    unittest.main()
