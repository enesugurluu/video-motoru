"""araclar/gorsel_denetle.py için sentetik ölçüm birim testleri (Remotion gerektirmez)."""

from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gorsel_denetle as gd

FPS = 30
IMG_W, IMG_H = 324, 576


def _yazi(
    metin: str = "DENEME",
    x: float = 120.0,
    y: float = 360.0,
    w: float = 400.0,
    h: float = 100.0,
    punto: float = 72.0,
    renk: str = "rgb(244, 239, 230)",
    op: float = 1.0,
    blok: str = "div:0/div:1",
    muaf: bool = False,
    kirpik: bool = False,
) -> dict:
    d: dict = {
        "metin": metin,
        "x": x,
        "y": y,
        "w": w,
        "h": h,
        "punto": punto,
        "renk": renk,
        "op": op,
        "blok": blok,
        "muaf": muaf,
    }
    if kirpik:
        d["kirpik"] = True
    return d


def _dondurulmus_kutu(
    cx: float, cy: float, w: float, h: float, aci_der: float
) -> list[list[float]]:
    r = math.radians(aci_der)
    ca, sa = math.cos(r), math.sin(r)
    ux, uy = ca * w * 0.5, sa * w * 0.5
    vx, vy = -sa * h * 0.5, ca * h * 0.5
    return [
        [cx - ux - vx, cy - uy - vy],
        [cx + ux - vx, cy + uy - vy],
        [cx + ux + vx, cy + uy + vy],
        [cx - ux + vx, cy - uy + vy],
    ]


def _duz_kare(rgb: tuple[int, int, int]) -> np.ndarray:
    arr = np.empty((IMG_H, IMG_W, 3), dtype=np.uint8)
    arr[:, :] = rgb
    return arr


def _yaz(img: np.ndarray, y: dict) -> None:
    """Yazının kutusuna kendi renginde şeritler çizer (harf yerine)."""
    k = IMG_W / gd.EN
    x1, x2 = int(y["x"] * k), int((y["x"] + y["w"]) * k)
    y1, y2 = int((y["y"] + y["h"] * 0.25) * k), int((y["y"] + y["h"] * 0.75) * k)
    for x in range(x1, x2, 6):
        img[y1:y2, x : x + 3] = gd.renk_coz(y["renk"])[:3]


def _olcum_dizisi(
    kare_nolar: list[int],
    yazilar: list[dict] | None = None,
    levhalar: list[dict] | None = None,
    zeminler: list[dict] | None = None,
) -> list[dict]:
    return [
        {
            "kare": k,
            "yazilar": list(yazilar or []),
            "levhalar": list(levhalar or []),
            "zeminler": list(zeminler or []),
        }
        for k in kare_nolar
    ]


class TestTasma(unittest.TestCase):
    def test_tasma_yakalar(self) -> None:
        levha = {"koseler": [[100, 300], [500, 300], [500, 440], [100, 440]], "renk": "#E9FF43", "blok": "div:0/l1"}
        # Yazı merkez (320, 370) levhada, %95 içeride, sağdan 20 px taşıyor
        y = _yazi("TAŞAN", x=120, y=330, w=400, h=80)
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[y], levhalar=[levha])
        b = gd.kural_tasma(olcumler, fps=FPS)
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0]["tur"], "tasma")
        self.assertEqual(b[0]["seviye"], "hata")

    def test_tasma_donuk_levhada_sigan_yazi_susar(self) -> None:
        # -12° dönük 800x240 levha içinde aynı açıda 720x160 yazı: AABB şişer ama eksende sığar
        aci = -12.0
        levha = {"koseler": _dondurulmus_kutu(540, 600, 800, 240, aci), "renk": "#E9FF43", "blok": "div:0/l2"}
        r = math.radians(abs(aci))
        aabb_w = 720 * math.cos(r) + 160 * math.sin(r)
        aabb_h = 720 * math.sin(r) + 160 * math.cos(r)
        y = _yazi("SIĞAR", x=540 - aabb_w / 2, y=600 - aabb_h / 2, w=aabb_w, h=aabb_h)
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[y], levhalar=[levha])
        self.assertEqual(gd.kural_tasma(olcumler, fps=FPS), [])

    def test_tasma_donuk_levhada_tasan_yazi_yakalar(self) -> None:
        aci = -12.0
        levha = {"koseler": _dondurulmus_kutu(540, 600, 600, 200, aci), "renk": "#E9FF43", "blok": "div:0/l3"}
        r = math.radians(abs(aci))
        aabb_w = 660 * math.cos(r) + 120 * math.sin(r)
        aabb_h = 660 * math.sin(r) + 120 * math.cos(r)
        y = _yazi("TAŞAR", x=540 - aabb_w / 2, y=600 - aabb_h / 2, w=aabb_w, h=aabb_h)
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[y], levhalar=[levha])
        b = gd.kural_tasma(olcumler, fps=FPS)
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0]["seviye"], "hata")


class TestEkran(unittest.TestCase):
    def test_ekran_kenar_hata_ve_guvenli_uyari_yakalar(self) -> None:
        y_hata = _yazi("KENAR", x=8, y=400, w=300, h=80, blok="div:0/a")
        y_uyari = _yazi("GUVENLI", x=30, y=400, w=300, h=80, blok="div:0/b")
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[y_hata, y_uyari])
        b = gd.kural_ekran(olcumler, fps=FPS)
        seviyeler = {x["metin"]: x["seviye"] for x in b}
        self.assertEqual(seviyeler, {"KENAR": "hata", "GUVENLI": "uyari"})

    def test_ekran_guvenli_ve_muaf_susar(self) -> None:
        y_iyi = _yazi("TAMAM", x=100, y=300, w=700, h=120, blok="div:0/a")
        y_muaf = _yazi("MUAF", x=-50, y=10, w=200, h=80, blok="div:0/b", muaf=True)
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[y_iyi, y_muaf])
        self.assertEqual(gd.kural_ekran(olcumler, fps=FPS), [])


class TestGuvenliAlan(unittest.TestCase):
    def test_temel_ts_den_okunur(self) -> None:
        sol, sag, ust, alt = gd.GUVENLI
        self.assertTrue(0 < sol < sag < gd.EN and 0 < ust < alt < gd.BOY, gd.GUVENLI)
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "temel.ts"
            yol.write_text("export const GUVENLI = {sol: 10, sag: 20.5, ust: 30, alt: 40} as const;\n", "utf-8")
            self.assertEqual(gd._guvenli_oku(yol), (10.0, 20.5, 30.0, 40.0))

    def test_eksik_tanim_hata(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "temel.ts"
            yol.write_text("export const GUVENLI = {sol: 84, sag: 940} as const;\n", "utf-8")
            with self.assertRaises(RuntimeError):
                gd._guvenli_oku(yol)


class TestBinme(unittest.TestCase):
    def test_binme_yakalar(self) -> None:
        y1 = _yazi("ÜST", x=100, y=400, w=400, h=120, blok="div:0/a")
        y2 = _yazi("ALT", x=150, y=450, w=400, h=120, blok="div:0/b")
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[y1, y2])
        b = gd.kural_binme(olcumler, fps=FPS)
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0]["tur"], "binme")
        self.assertEqual(b[0]["seviye"], "hata")

    def test_binme_ayri_ve_kirpik_susar(self) -> None:
        y1 = _yazi("BİR", x=100, y=300, w=400, h=100, blok="div:0/a")
        y2 = _yazi("İKİ", x=100, y=450, w=400, h=100, blok="div:0/b")
        y3 = _yazi("KIRPIK", x=100, y=300, w=400, h=100, blok="div:0/c", kirpik=True)
        y4 = _yazi("SOLUK", x=100, y=300, w=400, h=100, blok="div:0/d", op=0.4)
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[y1, y2, y3, y4])
        self.assertEqual(gd.kural_binme(olcumler, fps=FPS), [])


class TestPunto(unittest.TestCase):
    def test_punto_hata_ve_uyari_yakalar(self) -> None:
        y_h = _yazi("MİNİK", punto=22.0, blok="div:0/a")
        y_u = _yazi("KÜÇÜK", punto=30.0, blok="div:0/b")
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[y_h, y_u])
        b = gd.kural_punto(olcumler, fps=FPS)
        self.assertEqual({x["metin"]: x["seviye"] for x in b}, {"MİNİK": "hata", "KÜÇÜK": "uyari"})

    def test_punto_yeterli_son_sahne_ve_muaf_susar(self) -> None:
        y_iyi = _yazi("BÜYÜK", punto=48.0, blok="div:0/a")
        y_muaf = _yazi("MUAF", punto=18.0, blok="div:0/b", muaf=True)
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[y_iyi, y_muaf])
        self.assertEqual(gd.kural_punto(olcumler, fps=FPS), [])

        y_kaynak = _yazi("Kaynak: X", punto=22.0, blok="div:0/imza")
        olcum_imza = _olcum_dizisi([100, 105, 110, 115, 120], yazilar=[y_kaynak])
        self.assertEqual(gd.kural_punto(olcum_imza, fps=FPS, son_sahne=(90, 150)), [])


class TestKontrast(unittest.TestCase):
    def test_kontrast_dusuk_yakalar(self) -> None:
        # Kâğıt üzerinde çok açık gri yazı (kontrast < 2.2)
        y = _yazi("SOLUK", x=120, y=400, w=400, h=100, renk="rgb(210, 205, 198)")
        kare_nolar = [0, 5, 10, 15, 20]
        olcumler = _olcum_dizisi(kare_nolar, yazilar=[y])
        kareler = {k: _duz_kare((244, 239, 230)) for k in kare_nolar}
        b = gd.kural_kontrast(olcumler, kareler, fps=FPS)
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0]["tur"], "kontrast")
        self.assertEqual(b[0]["seviye"], "uyari")

    def test_kontrast_yuksek_ve_muaf_susar(self) -> None:
        y_iyi = _yazi("NET", x=120, y=400, w=400, h=100, renk="rgb(11, 11, 13)", blok="div:0/a")
        y_muaf = _yazi("MUAF", x=120, y=600, w=400, h=100, renk="rgb(235, 230, 222)", blok="div:0/b", muaf=True)
        kare_nolar = [0, 5, 10, 15, 20]
        olcumler = _olcum_dizisi(kare_nolar, yazilar=[y_iyi, y_muaf])
        kareler = {k: _duz_kare((244, 239, 230)) for k in kare_nolar}
        self.assertEqual(gd.kural_kontrast(olcumler, kareler, fps=FPS), [])


class TestKose(unittest.TestCase):
    def test_kose_farkli_renkte_bosluk_yakalar(self) -> None:
        # 2° dönük sarı zemin -> köşelerde >18 px boşluk; karede köşe siyah
        zemin = {
            "koseler": _dondurulmus_kutu(540, 960, 1080, 1920, 2.0),
            "renk": "rgb(233, 255, 67)",
            "clip": False,
            "blok": "div:0/z1",
        }
        kare_nolar = [0, 5, 10, 15, 20]
        olcumler = _olcum_dizisi(kare_nolar, zeminler=[zemin])
        img = _duz_kare((233, 255, 67))
        img[:20, :20] = (11, 11, 13)
        img[:20, -20:] = (11, 11, 13)
        img[-20:, :20] = (11, 11, 13)
        img[-20:, -20:] = (11, 11, 13)
        kareler = {k: img for k in kare_nolar}
        b = gd.kural_kose(olcumler, kareler, fps=FPS)
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0]["tur"], "kose")
        self.assertEqual(b[0]["seviye"], "hata")

    def test_kose_clipli_belirsiz_uyari_verir(self) -> None:
        zemin = {
            "koseler": _dondurulmus_kutu(540, 960, 1080, 1920, 2.0),
            "renk": "rgb(233, 255, 67)",
            "clip": True,
            "blok": "div:0/z2",
        }
        kare_nolar = [0, 5, 10, 15, 20]
        olcumler = _olcum_dizisi(kare_nolar, zeminler=[zemin])
        img = _duz_kare((11, 11, 13))
        kareler = {k: img for k in kare_nolar}
        b = gd.kural_kose(olcumler, kareler, fps=FPS)
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0]["seviye"], "uyari")

    def test_kose_ayni_renk_veya_tam_kaplayan_susar(self) -> None:
        # Köşe açıkta ama arkadaki sahne de aynı sarı renk -> kusur değil
        z_ayni = {
            "koseler": _dondurulmus_kutu(540, 960, 1080, 1920, 2.0),
            "renk": "rgb(233, 255, 67)",
            "clip": False,
            "blok": "div:0/z1",
        }
        # Yeterince büyük dönük zemin -> tüm köşeler kapalı
        z_buyuk = {
            "koseler": _dondurulmus_kutu(540, 960, 1260, 2100, 2.0),
            "renk": "rgb(255, 58, 32)",
            "clip": False,
            "blok": "div:0/z2",
        }
        kare_nolar = [0, 5, 10, 15, 20]
        olcumler = _olcum_dizisi(kare_nolar, zeminler=[z_ayni, z_buyuk])
        kareler = {k: _duz_kare((233, 255, 67)) for k in kare_nolar}
        self.assertEqual(gd.kural_kose(olcumler, kareler, fps=FPS), [])


class TestBos(unittest.TestCase):
    def test_bos_uzun_tek_renk_yakalar(self) -> None:
        kare_nolar = list(range(0, 35, 5))  # 0..30 = 1.0 sn > 0.7 sn
        olcumler = _olcum_dizisi(kare_nolar)
        kareler = {k: _duz_kare((11, 11, 13)) for k in kare_nolar}
        b = gd.kural_bos(olcumler, kareler, fps=FPS)
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0]["tur"], "bos")
        self.assertEqual(b[0]["seviye"], "uyari")

    def test_bos_kisa_veya_grafikli_susar(self) -> None:
        # 0.5 sn -> 0.7 sn'den kısa
        k_kisa = [0, 5, 10, 15]
        self.assertEqual(
            gd.kural_bos(_olcum_dizisi(k_kisa), {k: _duz_kare((11, 11, 13)) for k in k_kisa}, fps=FPS),
            [],
        )
        # 1.0 sn yazısız ama belirgin iki renkli grafik var
        k_uzun = list(range(0, 35, 5))
        grafik = _duz_kare((11, 11, 13))
        grafik[150:420, 40:280] = (233, 255, 67)
        self.assertEqual(
            gd.kural_bos(_olcum_dizisi(k_uzun), {k: grafik for k in k_uzun}, fps=FPS),
            [],
        )


class TestDonuk(unittest.TestCase):
    def test_donuk_uzun_sabit_yakalar(self) -> None:
        kare_nolar = list(range(0, 95, 5))  # 0..90 = 3.0 sn > 2.5 sn
        olcumler = _olcum_dizisi(kare_nolar)
        sabit = _duz_kare((20, 20, 25))
        sabit[100:250, 60:260] = (255, 58, 32)
        kareler = {k: sabit for k in kare_nolar}
        b = gd.kural_donuk(olcumler, kareler, fps=FPS, son_sahne=(120, 180))
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0]["tur"], "donuk")
        self.assertEqual(b[0]["seviye"], "uyari")

    def test_donuk_hareketli_ve_son_sahne_susar(self) -> None:
        kare_nolar = list(range(0, 95, 5))
        olcumler = _olcum_dizisi(kare_nolar)
        # Hareketli blok
        hareketli: dict[int, np.ndarray] = {}
        for i, k in enumerate(kare_nolar):
            im = _duz_kare((20, 20, 25))
            x = 10 + (i * 14) % 200
            im[120:260, x : x + 90] = (233, 255, 67)
            hareketli[k] = im
        self.assertEqual(gd.kural_donuk(olcumler, hareketli, fps=FPS), [])

        # Sabit ama son sahnede (imza) -> muaf
        sabit = _duz_kare((20, 20, 25))
        self.assertEqual(
            gd.kural_donuk(olcumler, {k: sabit for k in kare_nolar}, fps=FPS, son_sahne=(0, 120)),
            [],
        )


class TestYanlisAlarm(unittest.TestCase):
    """Gerçek videolarda görülmüş yanlış uyarılar ve kaçırılmış kusurlar."""

    KARE = [0, 5, 10, 15, 20]
    KAGIT = "rgb(244, 239, 230)"

    def _denetle(self, yazilar, img, **ek):
        return gd.denetle(_olcum_dizisi(self.KARE, yazilar=yazilar, **ek), {k: img for k in self.KARE}, fps=FPS)

    def test_alt_alta_satirlarin_satir_payi_binme_degil(self) -> None:
        a = _yazi("KUVÖZLER,", x=100, y=400, w=700, h=196, punto=180, blok="div:0/a")
        b = _yazi("GERÇEK", x=100, y=550, w=500, h=196, punto=180, blok="div:0/b")
        self.assertEqual(gd.kural_binme(_olcum_dizisi(self.KARE, yazilar=[a, b]), fps=FPS), [])
        b["y"] = 470
        self.assertEqual(len(gd.kural_binme(_olcum_dizisi(self.KARE, yazilar=[a, b]), fps=FPS)), 1)

    def test_levha_kenarina_yapisik_yazi_uyari(self) -> None:
        levha = {"koseler": [[100, 300], [520, 300], [520, 440], [100, 440]], "renk": self.KAGIT, "blok": "div:0/l"}
        y = _yazi("GERÇEK", x=118, y=316, w=400, h=108, punto=100)
        b = gd.kural_tasma(_olcum_dizisi(self.KARE, yazilar=[y], levhalar=[levha]), fps=FPS)
        self.assertEqual([x["seviye"] for x in b], ["uyari"])
        y["w"] = 380
        self.assertEqual(gd.kural_tasma(_olcum_dizisi(self.KARE, yazilar=[y], levhalar=[levha]), fps=FPS), [])

    def test_arkadan_gecen_baska_nesnenin_levhasi_sayilmaz(self) -> None:
        levha = {"koseler": [[100, 300], [500, 300], [500, 440], [100, 440]], "renk": self.KAGIT, "blok": "div:0/div:5/svg:0/rect:1"}
        y = _yazi("ONAYLI", x=120, y=330, w=400, h=80, blok="div:0/div:6/svg:0/text:8")
        self.assertEqual(gd.kural_tasma(_olcum_dizisi(self.KARE, yazilar=[y], levhalar=[levha]), fps=FPS), [])

    def test_buyuyen_vurgu_tasma_degil(self) -> None:
        y = _yazi("VURGU", x=120, y=330, w=400, h=80, blok="div:0/b")
        olcumler = []
        for i, k in enumerate(self.KARE):
            sag = 430 + i * 12
            lv = {"koseler": [[100, 300], [sag, 300], [sag, 440], [100, 440]], "renk": self.KAGIT, "blok": "div:0/l"}
            olcumler += _olcum_dizisi([k], yazilar=[y], levhalar=[lv])
        self.assertEqual(gd.kural_tasma(olcumler, fps=FPS), [])

    def test_zeminle_ayni_renkte_levha_atilir(self) -> None:
        img = _duz_kare((11, 11, 13))
        y = _yazi("YENİDEN.", x=120, y=330, w=400, h=80, punto=70)
        _yaz(img, y)
        koseler = [[100, 300], [500, 300], [500, 440], [100, 440]]
        lv = {"koseler": koseler, "renk": "rgb(11, 11, 13)", "blok": "div:0/l"}
        self.assertEqual([b for b in self._denetle([y], img, levhalar=[lv]) if b["tur"] == "tasma"], [])
        img2 = _duz_kare((255, 58, 32))
        img2[90:132, 30:150] = (11, 11, 13)
        _yaz(img2, y)
        self.assertEqual([b["tur"] for b in self._denetle([y], img2, levhalar=[lv]) if b["seviye"] == "hata"], ["tasma"])

    def test_ustu_ortulu_yazi_ve_kucuk_numara_susar(self) -> None:
        img = _duz_kare((47, 85, 255))
        gizli = _yazi("GİZLİ KALAN", x=-60, y=800, w=600, h=200, punto=180, blok="div:0/g")
        numara = _yazi("08", x=300, y=1000, w=27, h=31, punto=22, blok="div:0/n")
        _yaz(img, numara)
        self.assertEqual(self._denetle([gizli, numara], img), [])

    def test_uzaktaki_ayni_tabela_dekordur(self) -> None:
        img = _duz_kare((11, 11, 13))
        yakin = _yazi("KUVÖZ", x=200, y=800, w=200, h=60, punto=48, blok="div:0/y")
        uzak = _yazi("KUVÖZ", x=600, y=800, w=70, h=18, punto=15, blok="div:0/u")
        _yaz(img, yakin)
        _yaz(img, uzak)
        self.assertEqual(self._denetle([yakin, uzak], img), [])
        self.assertEqual([b["tur"] for b in self._denetle([uzak], img)], ["punto"])

    def test_baska_anda_tam_okunan_yazi_uyari_hic_okunmayan_hata(self) -> None:
        dis = _yazi("BAŞLIK", x=-80, y=300, w=500, h=120, blok="div:0/a")
        tam = _yazi("BAŞLIK", x=100, y=300, w=500, h=120, blok="div:0/a")
        olcumler = _olcum_dizisi([0, 5, 10, 15, 20], yazilar=[dis]) + _olcum_dizisi([25, 30, 35, 40], yazilar=[tam])
        self.assertEqual([b["seviye"] for b in gd.kural_ekran(olcumler, fps=FPS)], ["uyari"])
        self.assertEqual([b["seviye"] for b in gd.kural_ekran(olcumler[:5], fps=FPS)], ["hata"])

    def test_belirsiz_clipte_koseye_kadar_gorunen_zemin_hata(self) -> None:
        quad = _dondurulmus_kutu(540, 960, 1080, 1920, 2.0)
        img = np.asarray(Image.new("RGB", (IMG_W, IMG_H), (11, 11, 13))).copy()
        from PIL import ImageDraw

        tuval = Image.fromarray(img)
        ImageDraw.Draw(tuval).polygon([(x * 0.3, y * 0.3) for x, y in quad], fill=(233, 255, 67))
        zemin = {"koseler": quad, "renk": "rgb(233, 255, 67)", "clip": True, "blok": "div:0/z"}
        b = gd.kural_kose(_olcum_dizisi(self.KARE, zeminler=[zemin]), {k: np.asarray(tuval) for k in self.KARE}, fps=FPS)
        self.assertEqual([x["seviye"] for x in b], ["hata"])


class TestKalicilikVeCikti(unittest.TestCase):
    def test_kisa_giris_animasyonu_kaliciliktan_elenir(self) -> None:
        # 0.33 sn (kare 0, 5, 10) taşan yazı giriş animasyonudur; sonra düzelir
        y_giris = _yazi("GİRİŞ", x=-40, y=300, w=500, h=120, blok="div:0/a")
        y_normal = _yazi("GİRİŞ", x=100, y=300, w=500, h=120, blok="div:0/a")
        olcumler = [
            {"kare": 0, "yazilar": [y_giris], "levhalar": [], "zeminler": []},
            {"kare": 5, "yazilar": [y_giris], "levhalar": [], "zeminler": []},
            {"kare": 10, "yazilar": [y_giris], "levhalar": [], "zeminler": []},
            {"kare": 15, "yazilar": [y_normal], "levhalar": [], "zeminler": []},
            {"kare": 20, "yazilar": [y_normal], "levhalar": [], "zeminler": []},
        ]
        self.assertEqual(gd.kural_ekran(olcumler, fps=FPS), [])

    def test_denetle_rapor_ve_tabela(self) -> None:
        kare_nolar = [0, 5, 10, 15, 20]
        y_hata = _yazi("TAŞAN", x=5, y=360, w=400, h=100, punto=48.0, renk="rgb(11, 11, 13)", blok="div:0/a")
        y_uyari = _yazi("KÜÇÜK", x=120, y=600, w=300, h=60, punto=30.0, renk="rgb(11, 11, 13)", blok="div:0/b")
        olcumler = _olcum_dizisi(kare_nolar, yazilar=[y_hata, y_uyari])
        img = _duz_kare((244, 239, 230))
        _yaz(img, y_hata)
        _yaz(img, y_uyari)
        kareler = {k: img for k in kare_nolar}

        bulgular = gd.denetle(olcumler, kareler, fps=FPS)
        self.assertGreaterEqual(len(bulgular), 2)
        self.assertEqual(bulgular[0]["seviye"], "hata")
        for b in bulgular:
            self.assertEqual(
                set(b.keys()),
                {"tur", "seviye", "bas", "son", "metin", "aciklama", "kare", "kutu"},
            )

        rapor = gd.rapor_metni("deneme", bulgular, toplam_kare=25, fps=FPS)
        self.assertIn("## Hatalar", rapor)
        self.assertIn("## Uyarılar", rapor)

        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "tabela.jpg"
            gd.tabela_olustur(kareler, bulgular, yol, fps=FPS, toplam_kare=25)
            self.assertTrue(yol.is_file())
            with Image.open(yol) as im:
                self.assertGreater(im.width, 100)
                self.assertGreater(im.height, 100)


if __name__ == "__main__":
    unittest.main()
