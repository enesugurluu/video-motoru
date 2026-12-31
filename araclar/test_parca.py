"""araclar/parca.py için birim ve bütünleştirme testleri."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gorsel_denetle
import parca
import storyboard
from ses_ortak import PROJE_KOKU, wav_yaz


class TestKanca(unittest.TestCase):
    def _oku(self, kod: str) -> list[str]:
        with tempfile.TemporaryDirectory() as d:
            kl = Path(d) / "src/videolar/v"
            kl.mkdir(parents=True)
            (kl / "kancalar.tsx").write_text(kod, "utf-8")
            with mock.patch.object(parca, "PROJE_KOKU", Path(d)):
                return parca.kancalari_oku("v")

    def test_adlar_sirayla_okunur(self) -> None:
        kod = "const X = {\n  yok: 1,\n};\nexport const KANCALAR: Record<string, Kanca> = {\n  soru: {Icerik: A},\n  'ters-kose': {\n    Icerik: B,\n    zemin: R.mavi,\n  },\n};\n"
        self.assertEqual(self._oku(kod), ["soru", "ters-kose"])

    def test_gecersiz_ad_ve_eksik_tablo(self) -> None:
        with self.assertRaisesRegex(parca.ParcaHata, "Kanca adında"):
            self._oku("export const KANCALAR = {\n  Soru_1: {Icerik: A},\n};\n")
        with self.assertRaisesRegex(parca.ParcaHata, "okunamadı"):
            self._oku("export const Baska = 1;\n")
        with self.assertRaisesRegex(parca.ParcaHata, "Kanca dosyası yok"):
            parca.kancalari_oku("boyle-video-yok")

    def test_ornek_videonun_kancalari(self) -> None:
        self.assertEqual(parca.kancalari_oku("ornek"), ["harita", "soru"])


def _kare_uret(f: int, boyut: tuple[int, int] = (270, 480), varyant: int = 0) -> Image.Image:
    """Kare numarasına ve varyanta göre belirgin ama yumuşak değişen görüntü üretir."""
    w, h = boyut
    arr = np.empty((h, w, 3), dtype=np.uint8)
    r = (30 + (f * 3 + varyant * 90)) % 256
    g = (60 + (f * 2 + varyant * 50)) % 256
    b = (200 - (f * 2 + varyant * 70)) % 256
    arr[:, :, 0] = r
    arr[:, :, 1] = g
    arr[:, :, 2] = b
    x = int((f * 3) % max(1, w - 70))
    y = int((f * 4) % max(1, h - 90))
    arr[y : y + 90, x : x + 70] = (255 - r, 255 - g, 255 - b)
    if varyant:
        arr[20:110, 20 : w - 20] = (250, 220, 40)
    return Image.fromarray(arr, mode="RGB")


def _png_ve_iz_yaz(
    klasor: Path,
    bas: int,
    son: int,
    boyut: tuple[int, int] = (270, 480),
    varyant: int = 0,
    siyah: bool = False,
) -> tuple[Path, list[Path]]:
    png_kl = klasor / "png"
    iz_kl = klasor / "iz"
    png_kl.mkdir(parents=True, exist_ok=True)
    iz_kl.mkdir(parents=True, exist_ok=True)
    jpegs: list[Path] = []
    for idx, f in enumerate(range(bas, son)):
        im = Image.new("RGB", boyut, (0, 0, 0)) if siyah else _kare_uret(f, boyut, varyant)
        im.save(png_kl / f"{idx:05d}.png")
        jp = iz_kl / f"{f:05d}.jpg"
        im.save(jp, format="JPEG", quality=88)
        jpegs.append(jp)
    return png_kl, jpegs


def _mp4_kodla(png_kl: Path, cikti: Path, wav: Path | None = None) -> None:
    args: list[object] = ["-framerate", "30", "-i", (png_kl / "%05d.png").resolve()]
    if wav is not None:
        args += ["-i", wav.resolve(), "-map", "0:v", "-map", "1:a"]
    else:
        args += ["-map", "0:v"]
    args += [
        "-c:v", "libx264", "-crf", "16", "-g", "60", "-bf", "3",
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
    ]
    if wav is not None:
        args += ["-c:a", "aac", "-b:a", "192k"]
    args += ["-movflags", "+faststart", cikti.resolve()]
    parca._ff(*args)


class TestIfadeVeSahneler(unittest.TestCase):
    def test_ifade_coz_gecerli(self) -> None:
        adlar = {"T": 60 / 90, "SURE_SN": 50 * (60 / 90)}
        self.assertAlmostEqual(parca.ifade_coz("4 * T", adlar), 8 / 3)
        self.assertAlmostEqual(parca.ifade_coz("SURE_SN - 3 * T + 1.5", adlar), 50 * (60 / 90) - 2.0 + 1.5)
        self.assertAlmostEqual(parca.ifade_coz("-3 + (2 * 5) / 4"), -0.5)

    def test_ifade_coz_guvensiz_red(self) -> None:
        for kotu in (
            "__import__('os').system('echo hi')",
            "eval('1+1')",
            "2 ** 10",
            "5 // 2",
            "True + 1",
            "BILINMEYEN * 2",
            "1 / 0",
            "1 +",
            "[1, 2]",
        ):
            with self.subTest(ifade=kotu):
                with self.assertRaises(parca.ParcaHata):
                    parca.ifade_coz(kotu, {"T": 1.0})

    def test_tum_videolarda_sahneler_kesintisiz(self) -> None:
        kok = PROJE_KOKU / "src/videolar"
        videolar = sorted(
            d.name for d in kok.iterdir()
            if d.is_dir() and (d / "Video.tsx").is_file() and (d / "esitleme.json").is_file()
        )
        self.assertIn("ornek", videolar)
        for vid in videolar:
            with self.subTest(video=vid):
                toplam, sahneler = parca.sahneleri_oku(vid)
                self.assertGreater(toplam, 0)
                self.assertGreater(len(sahneler), 0)
                self.assertEqual(sahneler[0][0], 0)
                self.assertEqual(sahneler[-1][1], toplam)
                for (a1, b1), (a2, b2) in zip(sahneler, sahneler[1:]):
                    self.assertLess(a1, b1)
                    self.assertEqual(b1, a2)
                self.assertLess(sahneler[-1][0], sahneler[-1][1])

    def test_aralik_genislet_ve_birlestir(self) -> None:
        k = [0, 60, 120]
        self.assertEqual(parca.aralik_genislet([(0, 10)], k, 150), [(0, 60)])
        self.assertEqual(parca.aralik_genislet([(0, 60)], k, 150), [(0, 60)])
        self.assertEqual(parca.aralik_genislet([(60, 61)], k, 150), [(60, 120)])
        self.assertEqual(parca.aralik_genislet([(130, 150)], k, 150), [(120, 150)])
        self.assertEqual(parca.aralik_genislet([(10, 50), (60, 70)], k, 150), [(0, 120)])
        self.assertEqual(parca.aralik_genislet([(10, 70), (50, 90)], k, 150), [(0, 120)])
        self.assertEqual(parca.aralik_genislet([(10, 20), (130, 140)], k, 150), [(0, 60), (120, 150)])


class TestIz(unittest.TestCase):
    @staticmethod
    def _jpeg(leke: tuple[int, int, int] | None = None, boy: int = 1) -> bytes:
        im = Image.new("RGB", (270, 480), (120, 120, 120))
        if leke:
            im.paste(leke, (100, 200, 100 + boy, 200 + boy))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=90)
        return b.getvalue()

    def test_render_titremesi_sayilmaz_gercek_fark_sayilir(self) -> None:
        asil = self._jpeg()
        self.assertFalse(parca.kare_degisti(asil, asil))
        self.assertFalse(parca.kare_degisti(asil, self._jpeg((128, 126, 124), 2)))
        self.assertTrue(parca.kare_degisti(asil, self._jpeg((255, 58, 32), 3)))
        self.assertTrue(parca.kare_degisti(asil, self._jpeg((130, 130, 130), 40)))

    def test_iz_kaydi_mp4_degisince_bayatlar(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            hedef = Path(t) / "v.mp4"
            hedef.write_bytes(b"bir")
            self.assertEqual(parca._iz_durum(hedef, 2), (None, "yok"))
            parca._iz_yaz(hedef, [b"a", b"b"])
            self.assertEqual(parca._iz_durum(hedef, 2), ([b"a", b"b"], "geçerli"))
            hedef.write_bytes(b"iki")
            self.assertEqual(parca._iz_durum(hedef, 2), (None, "bayat"))


class TestYamala(unittest.TestCase):
    _tmp: tempfile.TemporaryDirectory[str]
    _kok: Path
    _ana: Path
    _anahtarlar: list[int]
    _orta_aralik: tuple[int, int]
    _ilk_aralik: tuple[int, int]
    _son_aralik: tuple[int, int]
    _iyi_orta: tuple[Path, list[Path]]
    _iyi_ilk: tuple[Path, list[Path]]
    _iyi_son: tuple[Path, list[Path]]
    _eksik_mp4: Path
    _siyah_mp4: Path
    _boyut_mp4: Path
    _yanlis_mp4: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="parca_test_")
        cls._kok = Path(cls._tmp.name)

        # 5 saniyelik (150 kare) stereo sinüs WAV
        sr = 48000
        t = np.arange(5 * sr, dtype=np.float64) / sr
        wav = cls._kok / "ses.wav"
        wav_yaz(wav, np.column_stack([0.2 * np.sin(2 * np.pi * 440 * t), 0.2 * np.sin(2 * np.pi * 660 * t)]), sr=sr)

        png_ana, _ = _png_ve_iz_yaz(cls._kok / "ana_src", 0, 150, varyant=0)
        cls._ana = cls._kok / "ana.mp4"
        _mp4_kodla(png_ana, cls._ana, wav=wav)

        _, v_pkt, _ = parca._probe(cls._ana)
        cls._anahtarlar = parca._anahtar_kareler(v_pkt)
        assert len(cls._anahtarlar) >= 3 and len(v_pkt) == 150, f"Beklenmeyen anahtar kareler: {cls._anahtarlar}"
        cls._ilk_aralik = (cls._anahtarlar[0], cls._anahtarlar[1])
        cls._orta_aralik = (cls._anahtarlar[1], cls._anahtarlar[2])
        cls._son_aralik = (cls._anahtarlar[-1], 150)

        def _hazirla(ad: str, bas: int, son: int, **kw: object) -> tuple[Path, list[Path]]:
            p_kl, jpegs = _png_ve_iz_yaz(cls._kok / ad, bas, son, **kw)  # type: ignore[arg-type]
            mp4 = cls._kok / f"{ad}.mp4"
            _mp4_kodla(p_kl, mp4)
            return mp4, jpegs

        cls._iyi_ilk = _hazirla("iyi_ilk", *cls._ilk_aralik, varyant=1)
        cls._iyi_orta = _hazirla("iyi_orta", *cls._orta_aralik, varyant=1)
        cls._iyi_son = _hazirla("iyi_son", *cls._son_aralik, varyant=1)

        a, b = cls._orta_aralik
        cls._eksik_mp4, _ = _hazirla("eksik", a, b - 2, varyant=1)
        cls._siyah_mp4, _ = _hazirla("siyah", a, b, siyah=True)
        cls._boyut_mp4, _ = _hazirla("boyut", a, b, boyut=(180, 320), varyant=1)
        cls._yanlis_mp4, _ = _hazirla("yanlis", a, b, varyant=2)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def _yeni_hedef(self, ad: str = "video") -> tuple[Path, Path]:
        kl = Path(tempfile.mkdtemp(dir=self._kok))
        hedef = kl / f"{ad}.mp4"
        shutil.copy2(self._ana, hedef)
        return hedef, kl / "is"

    def test_iyi_parca_yama_ve_yedek(self) -> None:
        hedef, is_kl = self._yeni_hedef()
        _, eski_v, eski_a = parca._probe(hedef)
        eski_md5, _ = parca._coz_ve_denetle(hedef)
        a, b = self._orta_aralik

        parca.yamala(hedef, [(a, b, self._iyi_orta[0], self._iyi_orta[1])], is_kl)

        _, yeni_v, yeni_a = parca._probe(hedef)
        yeni_md5, _ = parca._coz_ve_denetle(hedef)
        self.assertEqual(len(yeni_v), 150)
        self.assertEqual(
            [(p.get("pts_time"), p.get("data_hash")) for p in eski_a],
            [(p.get("pts_time"), p.get("data_hash")) for p in yeni_a],
        )
        for i in range(150):
            if not (a <= i < b):
                if "K" not in eski_v[i]["flags"]:  # anahtar karelere SPS/PPS başlığı eklenir
                    self.assertEqual(yeni_v[i].get("data_hash"), eski_v[i].get("data_hash"))
                self.assertEqual(yeni_md5[i], eski_md5[i])
        self.assertTrue(any(yeni_md5[i] != eski_md5[i] for i in range(a, b)))
        yedekler = list((hedef.parent / ".yedek").glob("video-*.mp4"))
        self.assertEqual(len(yedekler), 1)

    def test_bozuk_parcalar_reddedilir_hedef_degismez(self) -> None:
        a, b = self._orta_aralik
        beklenen_iz = self._iyi_orta[1]
        for ad, mp4, neden in (
            ("eksik_kare", self._eksik_mp4, "kare sayısı yanlış"),
            ("siyah", self._siyah_mp4, "İçerik uyuşmuyor"),
            ("farkli_boyut", self._boyut_mp4, "uyuşmuyor"),
            ("yanlis_icerik", self._yanlis_mp4, "İçerik uyuşmuyor"),
        ):
            with self.subTest(senaryo=ad):
                hedef, is_kl = self._yeni_hedef()
                once_md5 = parca._dosya_md5(hedef)
                with self.assertRaisesRegex(parca.ParcaHata, neden):
                    parca.yamala(hedef, [(a, b, mp4, beklenen_iz)], is_kl)
                self.assertEqual(parca._dosya_md5(hedef), once_md5)
                self.assertFalse((hedef.parent / ".yedek").exists())

    def test_ilk_son_ve_iki_ayri_aralik(self) -> None:
        # İlk aralık
        h1, is1 = self._yeni_hedef()
        a1, b1 = self._ilk_aralik
        parca.yamala(h1, [(a1, b1, self._iyi_ilk[0], self._iyi_ilk[1])], is1)
        self.assertEqual(len(parca._probe(h1)[1]), 150)

        # Son aralık
        h2, is2 = self._yeni_hedef()
        a2, b2 = self._son_aralik
        parca.yamala(h2, [(a2, b2, self._iyi_son[0], self._iyi_son[1])], is2)
        self.assertEqual(len(parca._probe(h2)[1]), 150)

        # İki ayrı aralık aynı anda (ilk + son, orta dokunulmaz)
        h3, is3 = self._yeni_hedef()
        _, eski_v, _ = parca._probe(h3)
        parca.yamala(
            h3,
            [
                (a1, b1, self._iyi_ilk[0], self._iyi_ilk[1]),
                (a2, b2, self._iyi_son[0], self._iyi_son[1]),
            ],
            is3,
        )
        _, yeni_v, _ = parca._probe(h3)
        self.assertEqual(len(yeni_v), 150)
        for i in range(b1, a2):
            if "K" in eski_v[i]["flags"]:
                continue
            self.assertEqual(yeni_v[i].get("data_hash"), eski_v[i].get("data_hash"))

    def test_yedek_siniri_uc_ve_baska_dosya_korunur(self) -> None:
        hedef, _ = self._yeni_hedef("hedefA")
        yedek_kl = hedef.parent / ".yedek"
        yedek_kl.mkdir(parents=True, exist_ok=True)
        baska = yedek_kl / "baska-20200101-000000.mp4"
        ozel = yedek_kl / "hedefA-ozel.mp4"
        baska.write_bytes(b"baska")
        ozel.write_bytes(b"ozel")

        a, b = self._orta_aralik
        for tur in range(5):
            parca.yamala(hedef, [(a, b, self._iyi_orta[0], self._iyi_orta[1])], hedef.parent / f"is_{tur}")

        hedef_yedekleri = [
            p for p in yedek_kl.iterdir()
            if p.name.startswith("hedefA-") and p.name != ozel.name
        ]
        self.assertEqual(len(hedef_yedekleri), 3)
        self.assertTrue(baska.is_file())
        self.assertTrue(ozel.is_file())


class TestBolumVePort(unittest.TestCase):
    def test_bolumler_boyutlar_ve_kaydirma(self) -> None:
        with mock.patch.dict(os.environ, {"VIDEO_TARAYICI": "4"}):
            beklenen = {
                1: [(0, 1)],
                59: [(0, 59)],
                60: [(0, 60)],
                119: [(0, 119)],
                120: [(0, 60), (60, 120)],
                432: [(0, 108), (108, 216), (216, 324), (324, 432)],
                1284: [(0, 321), (321, 642), (642, 963), (963, 1284)],
            }
            for kare, hedef in beklenen.items():
                with self.subTest(kare=kare):
                    self.assertEqual(parca._bolumler(0, kare), hedef)

            # Sıfırdan başlamayan aralıklar
            self.assertEqual(parca._bolumler(60, 179), [(60, 179)])
            self.assertEqual(parca._bolumler(60, 180), [(60, 120), (120, 180)])
            bol = parca._bolumler(100, 353)
            self.assertEqual(len(bol), 4)
            self.assertEqual(bol[0][0], 100)
            self.assertEqual(bol[-1][1], 353)
            boylar = [b - a for a, b in bol]
            self.assertLessEqual(max(boylar) - min(boylar), 1)
            for (a1, b1), (a2, b2) in zip(bol, bol[1:]):
                self.assertLess(a1, b1)
                self.assertEqual(b1, a2)

            self.assertEqual(parca._bolumler(0, 432, tarayici=1), [(0, 432)])
            self.assertEqual(parca._bolumler(0, 432, tarayici=2), [(0, 216), (216, 432)])

    def test_bos_portlar_ayri_numaralar(self) -> None:
        portlar = parca._bos_portlar(4)
        self.assertEqual(len(portlar), 4)
        self.assertEqual(len(set(portlar)), 4)
        self.assertTrue(all(1 <= p <= 65535 for p in portlar))

    def test_video_tarayici_degerleri(self) -> None:
        temiz = {k: v for k, v in os.environ.items() if k != "VIDEO_TARAYICI"}
        with mock.patch.dict(os.environ, temiz, clear=True):
            self.assertEqual(parca._tarayici_sayisi(), 4)
        for bos in ("", "   "):
            with mock.patch.dict(os.environ, {"VIDEO_TARAYICI": bos}):
                self.assertEqual(parca._tarayici_sayisi(), 4)
        for metin, beklenen in (("1", 1), ("2", 2), ("3", 3), ("4", 4), (" 2 ", 2)):
            with mock.patch.dict(os.environ, {"VIDEO_TARAYICI": metin}):
                self.assertEqual(parca._tarayici_sayisi(), beklenen)
        for kotu in ("0", "5", "-1", "abc", "2.0", "+2", "04"):
            with self.subTest(deger=kotu):
                with mock.patch.dict(os.environ, {"VIDEO_TARAYICI": kotu}):
                    with self.assertRaises(parca.ParcaHata):
                        parca._tarayici_sayisi()

    def test_gecersiz_video_tarayici_main_klasor_acmaz(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d)
            with (
                mock.patch.dict(os.environ, {"VIDEO_TARAYICI": "9"}),
                mock.patch.object(parca, "PROJE_KOKU", kok),
                mock.patch.object(gorsel_denetle, "PROJE_KOKU", kok),
                mock.patch.object(storyboard, "PROJE_KOKU", kok),
            ):
                for ad, fn, argv in (
                    ("parca", parca.main, ["tam", "ornek"]),
                    ("gorsel_denetle", gorsel_denetle.main, ["ornek"]),
                    ("storyboard_cikar", storyboard.main, ["cikar", "ornek"]),
                    ("storyboard_katalog", storyboard.main, ["katalog"]),
                ):
                    with self.subTest(arac=ad):
                        err = io.StringIO()
                        with mock.patch.object(sys, "stderr", err):
                            kod = fn(argv)
                        self.assertEqual(kod, 1)
                        self.assertIn("HATA:", err.getvalue())
                        self.assertFalse((kok / ".gecici").exists())


class TestArsivKapisi(unittest.TestCase):
    def _kos(self, argv: list[str]) -> tuple[int, str, mock.MagicMock]:
        err = io.StringIO()
        with (
            mock.patch.object(parca, "sahneleri_oku", return_value=(30, [(0, 30)])),
            mock.patch.object(parca.arsiv, "sorunlar", return_value=(["'x' arsiv.json içinde kayıtlı değil"], [])),
            mock.patch.object(parca, "paketi_al", side_effect=RuntimeError("paket")) as paket,
            mock.patch.object(parca.altyazi, "kur", return_value={}),
            mock.patch.object(sys, "stderr", err),
            mock.patch.object(sys, "stdout", io.StringIO()),
        ):
            try:
                kod = parca.main(argv)
            except RuntimeError:
                kod = -1
        return kod, err.getvalue(), paket

    def test_arsiv_hatasi_render_baslatmaz(self) -> None:
        kod, err, paket = self._kos(["tam", "ornek"])
        self.assertEqual(kod, 1)
        self.assertIn("Arşiv görseli sorunu", err)
        self.assertIn("--arsiv-yoksay", err)
        paket.assert_not_called()

    def test_arsiv_yoksay_render_e_gecer(self) -> None:
        kod, _, paket = self._kos(["tam", "ornek", "--arsiv-yoksay"])
        self.assertEqual(kod, -1)
        paket.assert_called_once()


class TestBolunmusRender(unittest.TestCase):
    _tmp: tempfile.TemporaryDirectory[str]
    _kok: Path
    _iyi_60: Path
    _farkli_60: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="bolum_test_")
        cls._kok = Path(cls._tmp.name)
        png_iyi, _ = _png_ve_iz_yaz(cls._kok / "iyi", 0, 60, boyut=(270, 480), varyant=0)
        cls._iyi_60 = cls._kok / "iyi_60.mp4"
        _mp4_kodla(png_iyi, cls._iyi_60)
        png_farkli, _ = _png_ve_iz_yaz(cls._kok / "farkli", 0, 60, boyut=(180, 320), varyant=0)
        cls._farkli_60 = cls._kok / "farkli_60.mp4"
        _mp4_kodla(png_farkli, cls._farkli_60)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_parca_render_cok_bolum_birlestirir(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            hedef = Path(d) / "sessiz.mp4"
            kilit = threading.Lock()
            portlar: list[str] = []
            araliklar: list[str] = []

            def _taklit(*args: object) -> None:
                s_args = [str(a) for a in args]
                self.assertIn(f"--concurrency={parca.SEKME}", s_args)
                cikti = Path(s_args[3])
                shutil.copy2(self._iyi_60, cikti)
                with kilit:
                    araliklar.append(next(a for a in s_args if a.startswith("--frames=")))
                    portlar.append(next(a for a in s_args if a.startswith("--port=")))

            with (
                mock.patch.dict(os.environ, {"VIDEO_TARAYICI": "4"}),
                mock.patch.object(parca, "_remotion", side_effect=_taklit),
            ):
                parca._parca_render(Path("paket"), "ornek", hedef, 0, 120)

            self.assertEqual(sorted(araliklar), ["--frames=0-59", "--frames=60-119"])
            self.assertEqual(len(set(portlar)), 2)
            self.assertTrue(hedef.is_file())
            self.assertTrue((hedef.parent / "sessiz_liste.txt").is_file())
            _, v_pkt, _ = parca._probe(hedef)
            self.assertEqual(len(v_pkt), 120)

    def test_parca_render_akis_uyusmazligi_hata(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            hedef = Path(d) / "sessiz.mp4"

            def _taklit(*args: object) -> None:
                s_args = [str(a) for a in args]
                kaynak = self._iyi_60 if "--frames=0-59" in s_args else self._farkli_60
                shutil.copy2(kaynak, Path(s_args[3]))

            with (
                mock.patch.dict(os.environ, {"VIDEO_TARAYICI": "4"}),
                mock.patch.object(parca, "_remotion", side_effect=_taklit),
            ):
                with self.assertRaisesRegex(parca.ParcaHata, "uyuşmuyor"):
                    parca._parca_render(Path("paket"), "ornek", hedef, 0, 120)
            self.assertFalse(hedef.exists())

    def test_parca_render_bir_bolum_hatasi_digerini_bekler(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            hedef = Path(d) / "sessiz.mp4"
            bitti = threading.Event()

            def _taklit(*args: object) -> None:
                s_args = [str(a) for a in args]
                if "--frames=0-59" in s_args:
                    raise parca.ParcaHata("bölüm 0 çöktü")
                time.sleep(0.05)
                shutil.copy2(self._iyi_60, Path(s_args[3]))
                bitti.set()

            with (
                mock.patch.dict(os.environ, {"VIDEO_TARAYICI": "4"}),
                mock.patch.object(parca, "_remotion", side_effect=_taklit),
            ):
                with self.assertRaisesRegex(parca.ParcaHata, "bölüm 0 çöktü"):
                    parca._parca_render(Path("paket"), "ornek", hedef, 0, 120)
            self.assertTrue(bitti.is_set())
            self.assertFalse(hedef.exists())

    def test_iz_render_alt_klasorlerden_sirali_toplar(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            iz_kl = Path(d) / "iz"

            def _taklit(*args: object) -> None:
                s_args = [str(a) for a in args]
                self.assertIn(f"--concurrency={parca.SEKME}", s_args)
                alt_kl = Path(s_args[3])
                self.assertEqual(alt_kl.parent, iz_kl)
                fr = next(a for a in s_args if a.startswith("--frames=")).split("=", 1)[1]
                a, b = (int(x) for x in fr.split("-"))
                for f in range(b, a - 1, -1):
                    (alt_kl / f"element-{f:04d}.jpeg").write_bytes(b"jpg")

            with (
                mock.patch.dict(os.environ, {"VIDEO_TARAYICI": "4"}),
                mock.patch.object(parca, "_remotion", side_effect=_taklit),
            ):
                yollar = parca._iz_render(Path("paket"), "ornek", iz_kl, 60, 180)

            self.assertEqual(len(yollar), 120)
            self.assertEqual([int(p.stem.split("-")[1]) for p in yollar], list(range(60, 180)))
            self.assertEqual({p.parent.name for p in yollar}, {"b0", "b1"})

    def test_iz_render_eksik_kare_reddeder(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            iz_kl = Path(d) / "iz"

            def _taklit(*args: object) -> None:
                s_args = [str(a) for a in args]
                alt_kl = Path(s_args[3])
                fr = next(a for a in s_args if a.startswith("--frames=")).split("=", 1)[1]
                a, b = (int(x) for x in fr.split("-"))
                for f in range(a, b + 1):
                    if f == 95:
                        continue
                    (alt_kl / f"element-{f:04d}.jpeg").write_bytes(b"jpg")

            with (
                mock.patch.dict(os.environ, {"VIDEO_TARAYICI": "4"}),
                mock.patch.object(parca, "_remotion", side_effect=_taklit),
            ):
                with self.assertRaisesRegex(parca.ParcaHata, "eksik/uyuşmuyor"):
                    parca._iz_render(Path("paket"), "ornek", iz_kl, 0, 120)


class TestAnHatirlat(unittest.TestCase):
    def test_an_varken_yazar_ses_json_yokken_gectigi_sessiz(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d)
            vid_kl = kok / "src/videolar/deneme"
            vid_kl.mkdir(parents=True)

            # ses.json yokken sessizce geçer
            buf_yok = io.StringIO()
            with mock.patch.object(parca, "PROJE_KOKU", kok), contextlib.redirect_stdout(buf_yok):
                parca._an_hatirlat("deneme")
            self.assertEqual(buf_yok.getvalue(), "")

            # ses.json var ama an yok
            (vid_kl / "ses.json").write_text(
                json.dumps({"olaylar": [{"t": 1.0, "efekt": "vurus"}]}),
                encoding="utf-8",
            )
            buf_ansiz = io.StringIO()
            with mock.patch.object(parca, "PROJE_KOKU", kok), contextlib.redirect_stdout(buf_ansiz):
                parca._an_hatirlat("deneme")
            self.assertEqual(buf_ansiz.getvalue(), "")

            # ses.json içinde an varken hatırlatma yazar
            (vid_kl / "ses.json").write_text(
                json.dumps({"olaylar": [{"t": 2.38, "an": "carpma"}]}),
                encoding="utf-8",
            )
            buf_anli = io.StringIO()
            with mock.patch.object(parca, "PROJE_KOKU", kok), contextlib.redirect_stdout(buf_anli):
                parca._an_hatirlat("deneme")
            self.assertIn(
                "Anlar görüntüyü de değiştirir. An ekleyip çıkardıysan: npm run parca -- degisen deneme",
                buf_anli.getvalue(),
            )


if __name__ == "__main__":
    unittest.main()
