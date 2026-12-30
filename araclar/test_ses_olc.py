"""araclar/ses_olc.py için yapay ses ve görüntü tabanlı birim testleri."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parca
import ses_olc
import yazi_ses
from ses_ortak import ORNEK_HIZI, PROJE_KOKU, wav_yaz

SR = ORNEK_HIZI
FPS = 30


def _yapay_miks(sure_sn: float, tohum: int) -> np.ndarray:
    """Zengin spektrumlu, belirgin ilintili stereo yapay miks üretir."""
    rng = np.random.default_rng(tohum)
    n = int(round(sure_sn * SR))
    t = np.arange(n, dtype=np.float64) / SR
    sol = rng.standard_normal(n) * 0.12
    sag = rng.standard_normal(n) * 0.12
    # Belirgin ton ve darbeler ekle
    ton = 0.08 * np.sin(2.0 * np.pi * 220.0 * t) + 0.05 * np.sin(2.0 * np.pi * 660.0 * t)
    sol += ton
    sag += ton
    return np.clip(np.column_stack([sol, sag]), -0.8, 0.8)


def _kaydir(ses: np.ndarray, saniye: float) -> np.ndarray:
    """Sesi saniye kadar kaydırır: artı = GEÇ (başa sıfır), eksi = ERKEN (baştan kes)."""
    n = ses.shape[0]
    k = int(round(saniye * SR))
    out = np.zeros_like(ses)
    if k == 0:
        return ses.copy()
    if k > 0:
        if k < n:
            out[k:] = ses[: n - k]
    else:
        m = -k
        if m < n:
            out[: n - m] = ses[m:]
    return out


def _yapay_efekt(rng: np.random.Generator, sure_sn: float = 0.18) -> np.ndarray:
    """Geniş bantlı, kısa ve belirgin stereo yapay efekt üretir."""
    n = int(round(sure_sn * SR))
    t = np.arange(n, dtype=np.float64) / SR
    zarf = np.exp(-t / 0.045) * np.minimum(1.0, t / 0.003)
    darbe = (rng.standard_normal(n) * 0.7 + np.sin(2.0 * np.pi * (900.0 - 400.0 * t) * t) * 0.3) * zarf * 0.28
    return np.column_stack([darbe, darbe])


def _duzensiz_hareket_kareleri(sure_sn: float = 30.0) -> tuple[np.ndarray, list[float]]:
    """Düzensiz aralıklı 12 yerel hareket içeren (n, 192, 108) uint8 kareler üretir."""
    zamanlar = [1.2, 2.9, 5.1, 6.4, 8.8, 11.3, 13.0, 15.7, 18.2, 20.9, 24.1, 27.3]
    n_kare = int(round(sure_sn * FPS))
    kareler = np.zeros((n_kare, 192, 108), dtype=np.uint8)
    for idx, t in enumerate(zamanlar):
        f = int(round(t * FPS))
        y0 = (idx % 16) * 12
        # Kalıcı parlaklık değişimi: yalnız f karesinde yerel fark tepe yapar
        kareler[f:, y0 : y0 + 12, 0:36] = 220
    return kareler, zamanlar


class TestSesOlc(unittest.TestCase):
    def test_a_mp4_kaymasi_ve_ffmpeg(self) -> None:
        miks = _yapay_miks(3.0, tohum=42)

        # 0 ms
        r0 = ses_olc.mp4_kaymasi(miks, miks)
        self.assertIsNotNone(r0["kayma_ms"])
        self.assertAlmostEqual(r0["kayma_ms"], 0.0, delta=1.0)
        self.assertGreater(r0["r"], 0.999)
        self.assertEqual(r0["bulgular"], [])

        # +120 ms (ses geç -> artı, hata)
        r_gec = ses_olc.mp4_kaymasi(miks, _kaydir(miks, 0.120))
        self.assertIsNotNone(r_gec["kayma_ms"])
        self.assertAlmostEqual(r_gec["kayma_ms"], 120.0, delta=1.0)
        hatalar = [b for b in r_gec["bulgular"] if b["duzey"] == "hata"]
        self.assertTrue(hatalar)
        self.assertIn("geç", hatalar[0]["metin"])

        # -80 ms (ses erken -> eksi, hata)
        r_erken = ses_olc.mp4_kaymasi(miks, _kaydir(miks, -0.080))
        self.assertIsNotNone(r_erken["kayma_ms"])
        self.assertAlmostEqual(r_erken["kayma_ms"], -80.0, delta=1.0)
        hatalar = [b for b in r_erken["bulgular"] if b["duzey"] == "hata"]
        self.assertTrue(hatalar)
        self.assertIn("erken", hatalar[0]["metin"])

        # Gerçek ffmpeg ile, parca._ses_ekle ayarlarıyla kodlanmış MP4 sesi.
        # Beyaz gürültü AAC'de bozulur; müzik gibi tizleri zayıf bir sinyal kullanılır.
        miks = np.cumsum(np.random.default_rng(5).standard_normal((3 * SR, 2)), axis=0)
        miks -= np.apply_along_axis(lambda s: np.convolve(s, np.ones(2400) / 2400, "same"), 0, miks)
        miks *= 0.5 / np.abs(miks).max()
        ff = str(parca.FF / "ffmpeg.exe")
        with tempfile.TemporaryDirectory() as gecici:
            kok = Path(gecici).resolve()
            wav_yol = kok / "kay_120.wav"
            mp4_yol = kok / "kay_120.mp4"
            wav_yaz(wav_yol, _kaydir(miks, 0.120), sr=SR, bit=16)
            proc = subprocess.run(
                [ff, "-y", "-v", "error", "-i", str(wav_yol), "-c:a", "libfdk_aac", "-b:a", "320k", str(mp4_yol)],
                capture_output=True,
                cwd=parca.FF,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr.decode("utf-8", errors="replace"))
            mp4_ses = ses_olc.mp4_ses_coz(mp4_yol)
            r_ff = ses_olc.mp4_kaymasi(miks, mp4_ses)
            self.assertIsNotNone(r_ff["kayma_ms"])
            self.assertAlmostEqual(r_ff["kayma_ms"], 120.0, delta=1.0)
            self.assertTrue(any(b["duzey"] == "hata" for b in r_ff["bulgular"]))

    def test_b_plan_uyumu(self) -> None:
        rng = np.random.default_rng(7)
        sure_sn = 8.0
        n = int(round(sure_sn * SR))
        t = np.arange(n, dtype=np.float64) / SR

        olaylar = [
            {"t": 1.0, "efekt": "vurus"},
            {"t": 2.0, "efekt": "damga"},
            {"t": 3.0, "efekt": "vurus"},
            {"t": 4.0, "efekt": "kesik"},
            {"t": 5.0, "efekt": "whoosh"},
            {"t": 6.0, "efekt": "damga"},
        ]
        efektler = [_yapay_efekt(rng) for _ in olaylar]

        stem = np.zeros((n, 2), dtype=np.float64)
        for o, ef in zip(olaylar, efektler):
            bas = int(round(o["t"] * SR))
            stem[bas : bas + len(ef)] += ef

        # Efekten yüksek düzeyde perdeli müzik + gürültü altlığı
        perdeli = (
            0.22 * np.sin(2.0 * np.pi * 110.0 * t)
            + 0.16 * np.sin(2.0 * np.pi * 220.0 * t)
            + 0.12 * np.sin(2.0 * np.pi * 330.0 * t)
            + 0.09 * np.sin(2.0 * np.pi * 440.0 * t)
            + 0.07 * np.sin(2.0 * np.pi * 554.37 * t)
        )
        gurultu = rng.standard_normal((n, 2)) * 0.06
        muzik = np.column_stack([perdeli, perdeli]) + gurultu
        miks = muzik + stem

        # 1) Doğru planda hata/uyarı yok
        r_ok = ses_olc.plan_uyumu(stem, miks, olaylar, vid="deneme")
        self.assertEqual(r_ok["bulundu"], len(olaylar))
        self.assertFalse(any(b["duzey"] in ("hata", "uyari") for b in r_ok["bulgular"]))

        # 2) Miks +120 ms kayınca toplu hata ve metinde 120
        r_kay = ses_olc.plan_uyumu(stem, _kaydir(miks, 0.120), olaylar, vid="deneme")
        hatalar = [b for b in r_kay["bulgular"] if b["duzey"] == "hata"]
        self.assertTrue(hatalar)
        self.assertIn("120", hatalar[0]["metin"])
        self.assertIn("geç", hatalar[0]["metin"])

        # 3) Yalnız bir olay (+120 ms) kayınca yalnız o olay uyarılır
        stem_tek = np.zeros((n, 2), dtype=np.float64)
        for i, (o, ef) in enumerate(zip(olaylar, efektler)):
            ek = 0.120 if i == 2 else 0.0
            bas = int(round((o["t"] + ek) * SR))
            stem_tek[bas : bas + len(ef)] += ef
        r_tek = ses_olc.plan_uyumu(stem, muzik + stem_tek, olaylar, vid="deneme")
        self.assertFalse(any(b["duzey"] == "hata" for b in r_tek["bulgular"]))
        uyarilar = [b for b in r_tek["bulgular"] if b["duzey"] == "uyari"]
        self.assertEqual(len(uyarilar), 1)
        self.assertIn("3.00", uyarilar[0]["metin"])
        self.assertIn("vurus", uyarilar[0]["metin"])
        self.assertIn("120", uyarilar[0]["metin"])

    def test_c_baska_miks(self) -> None:
        m1 = _yapay_miks(3.0, tohum=10)
        m2 = _yapay_miks(3.0, tohum=99)
        r = ses_olc.mp4_kaymasi(m1, m2)
        self.assertIsNone(r["kayma_ms"])
        hatalar = [b for b in r["bulgular"] if b["duzey"] == "hata"]
        self.assertEqual(len(hatalar), 1)
        self.assertIn("eski ya da başka miks", hatalar[0]["metin"])

    def test_d_gorsel_uyum(self) -> None:
        kareler, zamanlar = _duzensiz_hareket_kareleri(30.0)
        ev = ses_olc.gorsel_olaylar(kareler)
        self.assertEqual(len(ev), 12)

        olaylar = [{"t": t, "efekt": "vurus"} for t in zamanlar]
        r_ok = ses_olc.gorsel_uyum(ev, olaylar)
        self.assertTrue(r_ok["guvenli"])
        self.assertIsNotNone(r_ok["kayma_ms"])
        self.assertLessEqual(abs(r_ok["kayma_ms"]), 34.0)
        self.assertFalse(any(b["duzey"] == "uyari" for b in r_ok["bulgular"]))

        kaymis = [{"t": t + 0.200, "efekt": "vurus"} for t in zamanlar]
        r_kay = ses_olc.gorsel_uyum(ev, kaymis)
        self.assertTrue(r_kay["guvenli"])
        self.assertAlmostEqual(r_kay["kayma_ms"], 200.0, delta=34.0)
        self.assertTrue(any(b["duzey"] == "uyari" for b in r_kay["bulgular"]))

    def test_e_rastgele_plan_guvenli_orani(self) -> None:
        kareler, _ = _duzensiz_hareket_kareleri(30.0)
        ev = ses_olc.gorsel_olaylar(kareler)
        rng = np.random.default_rng(123)
        guvenli = 0
        for _ in range(200):
            ts = np.sort(rng.uniform(0.5, 29.5, size=12))
            olaylar = [{"t": float(t), "efekt": "vurus"} for t in ts]
            if ses_olc.gorsel_uyum(ev, olaylar)["guvenli"]:
                guvenli += 1
        self.assertLessEqual(guvenli / 200.0, 0.03, msg=f"Rastgele güvenli oranı yüksek: {guvenli}/200")

    def test_f_hareketsiz_ve_sessiz(self) -> None:
        kareler = np.full((90, 192, 108), 64, dtype=np.uint8)
        ev = ses_olc.gorsel_olaylar(kareler)
        olaylar = [{"t": 0.2 * i, "efekt": "vurus"} for i in range(1, 10)]
        rg = ses_olc.gorsel_uyum(ev, olaylar)
        self.assertFalse(rg["guvenli"])
        self.assertTrue(any("karar verilemedi" in b["metin"] for b in rg["bulgular"]))
        self.assertFalse(any(b["duzey"] in ("hata", "uyari") for b in rg["bulgular"]))

        sessiz = np.zeros((SR * 2, 2), dtype=np.float64)
        rm = ses_olc.mp4_kaymasi(sessiz, sessiz)
        self.assertTrue(any(b["duzey"] == "hata" and "Ses sessiz" in b["metin"] for b in rm["bulgular"]))
        rt = ses_olc.teknik_olc(sessiz, kare_sayisi=60)
        self.assertTrue(any(b["duzey"] == "hata" for b in rt["bulgular"]))

    def test_g_yazi_anlari_ve_ornek(self) -> None:
        tsx = """
import React from 'react';
import {Sahne} from '../../kit/bilesen';
import {HareketliYazi} from '../../kit/hareketli-yazi';

const ADIM = 1.5;
const S1 = 2 * ADIM;

export const Video = () => (
  <>
    {/* <HareketliYazi tur="yanki" metin="yorum" bas={1} /> */}
    <p>Kupür'ün yazısı</p>
    // <HareketliYazi tur="fidye" metin="yorum2" bas={2} />
    <Sahne bas={0} son={S1}>
      <HareketliYazi tur="degis" metin={'A>B}C'} bas={0.25} sure={1.1} />
    </Sahne>
    <Sahne bas={S1} son={S1 + 3}>
      <HareketliYazi tur="fosfor" metin="OK" />
      <HareketliYazi tur={dinamik} metin="x" bas={0.2} />
      <HareketliYazi tur="yanki" metin="y" bas={BILINMEYEN} />
    </Sahne>
    <HareketliYazi tur="fidye" metin="disarida" bas={0.5} />
  </>
);
"""
        with tempfile.TemporaryDirectory() as gecici:
            klasor = Path(gecici)
            (klasor / "Video.tsx").write_text(tsx, encoding="utf-8")
            sonuc = ses_olc.yazi_anlari(klasor)
            self.assertEqual(sonuc["okunamayan"], 3)
            self.assertEqual(len(sonuc["yazilar"]), 2)
            self.assertEqual(sonuc["yazilar"][0], {"tur": "degis", "t": 0.25, "sure": 1.1})
            self.assertEqual(
                sonuc["yazilar"][1],
                {"tur": "fosfor", "t": 3.0, "sure": float(yazi_ses.SURE["fosfor"])},
            )

        # ornek videosu: 6 yazının hepsi okunur, ses.json ile fark yok
        ornek_klasor = PROJE_KOKU / "src" / "videolar" / "ornek"
        ornek_yazi = ses_olc.yazi_anlari(ornek_klasor)
        self.assertEqual(ornek_yazi["okunamayan"], 0)
        self.assertEqual(len(ornek_yazi["yazilar"]), 6)

        ornek_ses = json.loads((ornek_klasor / "ses.json").read_text(encoding="utf-8"))
        uyum = ses_olc.yazi_uyumu(ornek_yazi, ornek_ses["olaylar"])
        self.assertEqual(len(uyum["eslesmeler"]), 6)
        self.assertEqual(uyum["bulgular"], [])

    def test_h_an_katmanlari_ve_anT(self) -> None:
        kareler, zamanlar = _duzensiz_hareket_kareleri(30.0)
        n = int(round(30.0 * SR))
        rng = np.random.default_rng(21)

        olaylar = []
        an_stem = np.zeros((n, 2), dtype=np.float64)
        for z in zamanlar:
            # Öncü katman hiza nedeniyle 0.30 sn önce başlar; anT ise görsel an (z) olarak kalır
            t_bas = round(z - 0.30, 3)
            olaylar.append({"t": t_bas, "efekt": "savur", "an": "savurma", "anT": z})
            olaylar.append({"t": round(z - 0.03, 3), "efekt": "darbe", "an": "carpma", "anT": z, "katman": True})
            olaylar.append({"t": round(z - 0.03, 3), "efekt": "alt_dusus", "an": "carpma", "anT": z, "katman": True})
            ef = _yapay_efekt(rng)
            bas = int(round(t_bas * SR))
            an_stem[bas : bas + len(ef)] += ef

        miks = _yapay_miks(30.0, tohum=33) * 0.25 + an_stem
        plan = {
            "video_id": "an-test",
            "veri": {"sureSn": 30.0},
            "olaylar": olaylar,
            "anlar": [{"t": z, "an": "savurma"} for z in zamanlar],
            "kaynak": "earshot",
            "katalog": None,
            "tohum_muzik": np.random.SeedSequence(1),
            "tohum_efekt": np.random.SeedSequence(2),
        }
        efekt_bos = np.zeros((n, 2), dtype=np.float64)

        with tempfile.TemporaryDirectory() as d:
            kok = Path(d)
            with (
                mock.patch.object(ses_olc, "PROJE_KOKU", kok),
                mock.patch.object(ses_olc, "wav_oku", return_value=(miks, SR)),
                mock.patch.object(ses_olc, "mp4_ses_coz", return_value=miks),
                mock.patch.object(ses_olc, "kareleri_oku", return_value=kareler),
                mock.patch.object(ses_olc.ses_tasarim, "plan_oku", return_value=plan),
                mock.patch.object(ses_olc.ses_tasarim, "efekt_kanallari", return_value=(efekt_bos, an_stem)) as fk,
            ):
                rapor, _ = ses_olc.video_olc("an-test")

        fk.assert_called_once()
        # katman: True olayları ne plan_uyumu'na ne gorsel_uyum'a girer (36 yerine 12)
        self.assertEqual(len(rapor["plan_uyumu"]["olaylar"]), 12)
        self.assertEqual(rapor["plan_uyumu"]["bulundu"], 12)
        # gorsel_uyum t yerine anT kullanır: kayma -300 ms değil ~0 ms olur
        self.assertEqual(rapor["gorsel_uyum"]["olay_sayisi"], 12)
        self.assertTrue(rapor["gorsel_uyum"]["guvenli"])
        self.assertLessEqual(abs(rapor["gorsel_uyum"]["kayma_ms"]), 34.0)


if __name__ == "__main__":
    unittest.main()
