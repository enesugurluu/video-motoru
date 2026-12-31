from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arsiv


def _jpg_bayt(en: int = 800, boy: int = 600, renk: tuple[int, int, int] = (140, 140, 140)) -> bytes:
    tampon = io.BytesIO()
    Image.new("RGB", (en, boy), renk).save(tampon, format="JPEG", quality=90)
    return tampon.getvalue()


def _commons_yanit(
    baslik: str = "File:Ornek.jpg",
    *,
    en: int = 2000,
    boy: int = 1000,
    mime: str = "image/jpeg",
    lisans: str = "CC BY 4.0",
    yazar: str = "<a href='x'>Ayşe Yılmaz</a>",
    kisit: str = "",
) -> bytes:
    sayfa = {
        "index": 1,
        "title": baslik,
        "imageinfo": [
            {
                "width": en,
                "height": boy,
                "size": 500000,
                "mime": mime,
                "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Ornek.jpg",
                "thumburl": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Ornek.jpg/1600px-Ornek.jpg",
                "descriptionurl": f"https://commons.wikimedia.org/wiki/{baslik}",
                "extmetadata": {
                    "Artist": {"value": yazar},
                    "ObjectName": {"value": "Örnek &amp; Foto"},
                    "DateTimeOriginal": {"value": "1954-05-01"},
                    "LicenseShortName": {"value": lisans},
                    "LicenseUrl": {"value": "https://creativecommons.org/licenses/by/4.0/"},
                    "Restrictions": {"value": kisit},
                },
            }
        ],
    }
    return json.dumps({"query": {"pages": [sayfa]}}).encode("utf-8")


class TestLisans(unittest.TestCase):
    def test_lisans_tablosu(self) -> None:
        durumlar = [
            ("Public domain", False, True, False),
            ("public-domain", False, True, False),
            ("CC0", False, True, False),
            ("CC0 1.0", False, True, False),
            ("PDM-owner", False, True, False),
            ("PD-US", False, True, False),
            ("No restrictions", False, True, False),
            ("Kamu malı", False, True, False),
            ("CC BY 4.0", False, True, True),
            ("cc-by-2.0", False, True, True),
            ("Attribution", False, True, True),
            ("CC BY-SA 3.0", False, False, True),
            ("CC BY-SA 3.0", True, True, True),
            ("cc_by_sa_4.0", True, True, True),
            ("CC BY-NC 2.0", False, False, False),
            ("CC BY-NC-SA 4.0", True, False, False),
            ("CC BY-ND 4.0", False, False, False),
            ("CC BY-NC-ND 3.0", True, False, False),
            ("GFDL", False, False, False),
            ("", False, False, False),
            ("---", False, False, False),
            ("All rights reserved", False, False, False),
            # CC 4.0 tam adları ve karışık metinler
            ("Attribution-ShareAlike 4.0 International", False, False, True),
            ("Attribution-ShareAlike 4.0 International", True, True, True),
            ("Attribution-NoDerivatives 4.0", False, False, False),
            ("Attribution-NonCommercial 4.0", False, False, False),
            ("Attribution-NonCommercial-ShareAlike 4.0", True, False, False),
            ("CC BY-SA 4.0 / public domain", False, False, True),
            ("Public domain; CC BY-ND 2.0", False, False, False),
            ("Attribution 4.0 International", False, True, True),
            ("Attribution-NonCommercial, 4.0", False, False, False),
            ("CC BY (NC)", False, False, False),
            ("CC BY-ND, 4.0", False, False, False),
            ("CC BY-SA; public domain", False, False, True),
        ]
        for kisa, by_sa, bek_kabul, bek_atif in durumlar:
            with self.subTest(kisa=kisa, by_sa=by_sa):
                kabul, atif, neden = arsiv.lisans_denetle(kisa, by_sa_kabul=by_sa)
                self.assertEqual((kabul, atif), (bek_kabul, bek_atif), neden)
                self.assertTrue(neden)

    def test_wikidata_kalintilari_temizlenir(self) -> None:
        t = arsiv.metin_temizle
        self.assertEqual(t("1905 date QS:P571,+1905-00-00T00:00:00Z/9"), "1905")
        self.assertEqual(
            t("between 1904 and 1905 date QS:P,+1904-00-00T00:00:00Z/8,P1319,+1904-00-00T00:00:00Z/9"),
            "between 1904 and 1905",
        )
        self.assertEqual(t("Unknown author Unknown author"), "Yazarı bilinmiyor")
        self.assertEqual(t("Lizzie J. Magie"), "Lizzie J. Magie")

    def test_metin_temizle(self) -> None:
        ham = "<div>  Ali &amp; <b>Veli</b>\n\t " + ("x" * 150) + "</div>"
        temiz = arsiv.metin_temizle(ham)
        self.assertTrue(temiz.startswith("Ali & Veli "))
        self.assertNotIn("<", temiz)
        self.assertLessEqual(len(temiz), 120)


class TestIsle(unittest.TestCase):
    def test_dar_gorsel_reddi(self) -> None:
        with self.assertRaises(arsiv.ArsivHata):
            arsiv.isle(Image.new("RGB", (499, 600), (100, 100, 100)), "foto")

    def test_boyut_ve_kip(self) -> None:
        buyuk = Image.new("RGB", (2000, 1000), (120, 120, 120))
        out_b = arsiv.isle(buyuk, "foto")
        self.assertEqual(out_b.mode, "L")
        self.assertEqual(out_b.size, (1600, 800))

        orta = Image.new("RGB", (800, 600), (120, 120, 120))
        out_o = arsiv.isle(orta, "foto")
        self.assertEqual(out_o.mode, "L")
        self.assertEqual(out_o.size, (1600, 1200))
        self.assertEqual(arsiv.isle(Image.new("RGB", (600, 400)), "foto").size, (1200, 800))
        self.assertEqual(arsiv.isle(orta, "belge").size, (800, 600))

    def test_exif_yonu(self) -> None:
        im = Image.new("RGB", (600, 800), (120, 120, 120))
        exif = im.getexif()
        exif[274] = 6  # 90 derece saat yönünde -> 800x600
        tampon = io.BytesIO()
        im.save(tampon, format="JPEG", exif=exif.tobytes())
        tampon.seek(0)
        with Image.open(tampon) as acik:
            out = arsiv.isle(acik, "belge")
        self.assertEqual(out.size, (800, 600))

    def test_foto_ton_ve_yarim_ton(self) -> None:
        # Sol siyah, orta gri, sağ beyaz bantlar
        dizi = np.zeros((600, 600), dtype=np.uint8)
        dizi[:, 200:400] = 128
        dizi[:, 400:] = 240
        out = np.asarray(arsiv.isle(Image.fromarray(dizi, mode="L"), "foto"))
        self.assertLess(float(out[:, :300].mean()), 60.0)
        self.assertGreater(float(out[:, 900:].mean()), 200.0)
        # Orta gri bölgede yarım ton dokusu (varyans > 0)
        self.assertGreater(float(out[:, 440:760].std()), 15.0)

    def test_belge_zemin_beyazlasir_yazi_kalir(self) -> None:
        # Gölgeli gri kâğıt üstünde koyu yatay metin çizgisi
        x = np.linspace(140, 210, 600, dtype=np.float32)
        dizi = np.tile(x, (600, 1)).astype(np.uint8)
        dizi[295:305, 100:500] = 25
        out = np.asarray(arsiv.isle(Image.fromarray(dizi, mode="L"), "belge"))
        self.assertGreater(float(out[50:150, 50:550].mean()), 230.0)
        self.assertLess(int(out[298:302, 200:400].min()), 70)


class TestGuvenlikVeAg(unittest.TestCase):
    def test_ad_denetle(self) -> None:
        self.assertEqual(arsiv.ad_denetle("osmanli-1908"), "osmanli-1908")
        for kotu in ("", "../sizma", "a/b", "Buyuk", "bosluk var", "turkçe", "a.jpg"):
            with self.subTest(kotu=kotu):
                with self.assertRaises(arsiv.ArsivHata):
                    arsiv.ad_denetle(kotu)

    def test_url_denetle(self) -> None:
        arsiv.url_denetle("https://commons.wikimedia.org/w/api.php")
        arsiv.url_denetle("https://upload.wikimedia.org/wikipedia/commons/a.jpg")
        for kotu in (
            "http://commons.wikimedia.org/w/api.php",
            "https://evil.example.com/a.jpg",
            "https://commons.wikimedia.org.evil.com/a.jpg",
            "https://user:pass@commons.wikimedia.org/w/api.php",
            "file:///etc/passwd",
        ):
            with self.subTest(kotu=kotu):
                with self.assertRaises(arsiv.ArsivHata):
                    arsiv.url_denetle(kotu)

    def test_yonlendirme_kotu_alana_red(self) -> None:
        yon = arsiv._GuvenliYonlendirme()
        istek = urllib.request.Request("https://commons.wikimedia.org/w/api.php")
        with self.assertRaises(arsiv.ArsivHata):
            yon.redirect_request(istek, None, 302, "Found", {}, "https://kotu.example.com/x.jpg")
        with self.assertRaises(arsiv.ArsivHata):
            yon.redirect_request(istek, None, 302, "Found", {}, "http://upload.wikimedia.org/x.jpg")

    def test_azami_boyut_siniri(self) -> None:
        class SahteYanit:
            headers = {"Content-Length": str(arsiv.AZAMI_BAYT + 1)}

            def geturl(self) -> str:
                return "https://upload.wikimedia.org/a.jpg"

            def read(self, n: int = -1) -> bytes:
                return b""

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        sahte_acici = mock.Mock()
        sahte_acici.open.return_value = SahteYanit()
        with mock.patch("urllib.request.build_opener", return_value=sahte_acici):
            with self.assertRaises(arsiv.ArsivHata):
                arsiv.ag_iste("https://upload.wikimedia.org/a.jpg", azami_bayt=arsiv.AZAMI_BAYT)


class TestKomutlar(unittest.TestCase):
    def setUp(self) -> None:
        self._gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self._gecici.name)
        (self.kok / "public/arsiv").mkdir(parents=True)
        (self.kok / "public/arsiv/arsiv.json").write_text("{}\n", "utf-8")

    def tearDown(self) -> None:
        self._gecici.cleanup()

    def test_ara_indirme_yapmaz_ve_kisit_uyarir(self) -> None:
        cagrilar: list[tuple[str, str]] = []

        def sahte_ag(url: str, *, yontem: str = "GET", azami_bayt: int | None = None):
            cagrilar.append((url, yontem))
            return _commons_yanit(kisit="trademarked"), {}

        with mock.patch.object(arsiv, "ag_iste", side_effect=sahte_ag):
            sonuclar = arsiv.ara("istanbul", sayi=5)
        self.assertEqual(len(cagrilar), 1)
        self.assertEqual(len(sonuclar), 1)
        self.assertTrue(sonuclar[0]["kabul"])
        self.assertEqual(sonuclar[0]["kisit"], "trademarked")

    def test_al_onaysiz_indirmez(self) -> None:
        cagrilar: list[tuple[str, str]] = []

        def sahte_ag(url: str, *, yontem: str = "GET", azami_bayt: int | None = None):
            cagrilar.append((url, yontem))
            if "api.php" in url:
                return _commons_yanit(), {}
            return b"", {"content-length": "123456"}

        cikti = io.StringIO()
        with mock.patch.object(arsiv, "ag_iste", side_effect=sahte_ag), contextlib.redirect_stdout(cikti):
            sonuc = arsiv.al("File:Ornek.jpg", ad="ornek-foto", onayla=False, kok=self.kok)

        self.assertIsNone(sonuc)
        self.assertEqual([y for _, y in cagrilar], ["GET", "HEAD"])
        self.assertIn("--onayla", cikti.getvalue())
        self.assertEqual(arsiv.kayit_oku(self.kok), {})
        self.assertFalse((self.kok / "public/arsiv/ornek-foto.jpg").exists())

    def test_al_onayli_kaydeder_ve_uzerine_yazmaz(self) -> None:
        resim = _jpg_bayt(1400, 700)

        def sahte_ag(url: str, *, yontem: str = "GET", azami_bayt: int | None = None):
            if "api.php" in url:
                return _commons_yanit(), {}
            if yontem == "HEAD":
                return b"", {"content-length": str(len(resim))}
            return resim, {}

        with mock.patch.object(arsiv, "ag_iste", side_effect=sahte_ag), contextlib.redirect_stdout(io.StringIO()):
            kayit = arsiv.al("File:Ornek.jpg", ad="ornek-foto", onayla=True, kok=self.kok)

        self.assertIsNotNone(kayit)
        assert kayit is not None
        self.assertEqual((kayit["en"], kayit["boy"]), (1600, 800))
        self.assertTrue((self.kok / "arsiv/ham/ornek-foto.jpg").is_file())
        self.assertTrue((self.kok / "public/arsiv/ornek-foto.jpg").is_file())
        self.assertEqual(kayit["kunye"], "Ayşe Yılmaz / Wikimedia Commons, CC BY 4.0")

        # Aynı adın üzerine yazma girişimi ağa bile gitmeden reddedilir
        with mock.patch.object(arsiv, "ag_iste", side_effect=AssertionError("ağa gitmemeli")):
            with self.assertRaises(arsiv.ArsivHata):
                arsiv.al("File:Ornek.jpg", ad="ornek-foto", onayla=True, kok=self.kok)

    def test_ekle_yerel_ve_bilinmiyor_kurali(self) -> None:
        kaynak_dosya = self.kok / "ham.png"
        Image.new("RGB", (600, 600), (180, 180, 180)).save(kaynak_dosya, format="PNG")

        with self.assertRaises(arsiv.ArsivHata):
            arsiv.ekle(
                kaynak_dosya,
                ad="yerel-ccby",
                baslik="Deneme",
                yazar="bilinmiyor",
                lisans="CC BY 4.0",
                kaynak="https://example.org",
                kok=self.kok,
            )

        kayit = arsiv.ekle(
            kaynak_dosya,
            ad="yerel-pd",
            baslik="Eski Belge",
            yazar="bilinmiyor",
            lisans="Public domain",
            kaynak="Devlet Arşivi",
            tur="belge",
            kok=self.kok,
        )
        self.assertFalse(kayit["atif"])
        self.assertTrue((self.kok / "arsiv/ham/yerel-pd.png").is_file())
        self.assertTrue((self.kok / "public/arsiv/yerel-pd.jpg").is_file())

        # Üzerine yazmama
        with self.assertRaises(arsiv.ArsivHata):
            arsiv.ekle(
                kaynak_dosya,
                ad="yerel-pd",
                baslik="Başka",
                yazar="bilinmiyor",
                lisans="Public domain",
                kaynak="Devlet Arşivi",
                kok=self.kok,
            )

    def test_denetle_tsx_json_sha256_ve_kunye(self) -> None:
        kaynak_dosya = self.kok / "g.jpg"
        kaynak_dosya.write_bytes(_jpg_bayt(600, 600))
        arsiv.ekle(
            kaynak_dosya,
            ad="foto-a",
            baslik="Foto A",
            yazar="Ayşe Yılmaz",
            lisans="CC BY 4.0",
            kaynak="https://commons.wikimedia.org/wiki/File:A.jpg",
            kok=self.kok,
        )
        arsiv.ekle(
            kaynak_dosya,
            ad="belge-b",
            baslik="Belge B",
            yazar="Mehmet Demir",
            lisans="CC BY 4.0",
            kaynak="Arşiv",
            tur="belge",
            kok=self.kok,
        )
        arsiv.ekle(kaynak_dosya, ad="foto-d", baslik="Foto D", yazar="bilinmiyor", lisans="Public domain", kaynak="Arşiv", kok=self.kok)
        arsiv.ekle(kaynak_dosya, ad="belge-g", baslik="Belge G", yazar="bilinmiyor", lisans="Public domain", kaynak="Arşiv", kok=self.kok)
        self.assertEqual(arsiv.kunye("deneme", kok=self.kok), "")

        # TSX (tek satır + çok satırlı {'...'}) ve sahne.json kullanımı
        vid_klasor = self.kok / "src/videolar/deneme"
        vid_klasor.mkdir(parents=True)
        (vid_klasor / "index.tsx").write_text(
            'export const X = () => (<><ArsivFoto x={0} ad="foto-a" /><ArsivBelge\n  y={10}\n  ad={\'belge-b\'}\n/><DerinFoto x={1} ad="foto-d" figurler={[{yol: [[0, 0]], u: 0.8}]} /></>);\nconst G = {tur: \'tasi\', ad: \'ArsivBelge\', x: 1, ozellik: {ad: \'belge-g\'}};',
            "utf-8",
        )
        (self.kok / "senaryolar").mkdir()
        (self.kok / "senaryolar/deneme.sahne.json").write_text(
            json.dumps({"sahneler": [{"nesneler": [{"ad": "ArsivFoto", "ozellik": {"ad": "kayitsiz-c"}}]}]}),
            "utf-8",
        )

        self.assertEqual(set(arsiv.kullanilan_adlar("deneme", self.kok)), {"foto-a", "belge-b", "foto-d", "belge-g", "kayitsiz-c"})
        # Video yayin/metinler.json içinde yok -> 2 atıflı görsele rağmen TEK uyarı
        hatalar, uyarilar = arsiv.sorunlar("deneme", kok=self.kok)
        self.assertTrue(any("kayitsiz-c" in h for h in hatalar), hatalar)
        self.assertEqual(len(uyarilar), 1, uyarilar)

        # metinler.json var ama ig'de Ayşe Yılmaz eksik, Mehmet Demir ikisinde de var
        (self.kok / "yayin").mkdir()
        (self.kok / "yayin/metinler.json").write_text(
            json.dumps(
                {
                    "deneme": {
                        "yt_aciklama": "Görseller: Ayşe Yılmaz; Mehmet Demir",
                        "ig": "Görseller: Mehmet Demir",
                        "tt": "kısa",
                    }
                },
                ensure_ascii=False,
            ),
            "utf-8",
        )
        (self.kok / "senaryolar/deneme.sahne.json").write_text(json.dumps({"sahneler": []}), "utf-8")
        hatalar, uyarilar = arsiv.sorunlar("deneme", kok=self.kok)
        self.assertEqual(hatalar, [])
        self.assertEqual(len(uyarilar), 1, uyarilar)
        self.assertIn("foto-a", uyarilar[0])
        self.assertIn("ig", uyarilar[0])

        # Künye çıktısı
        k_metin = arsiv.kunye("deneme", kok=self.kok)
        self.assertTrue(k_metin.startswith("Görseller: "))
        self.assertIn("Ayşe Yılmaz / Wikimedia Commons, CC BY 4.0", k_metin)
        self.assertIn("Mehmet Demir, CC BY 4.0", k_metin)

        # Dosya bozulursa sha256 hatası, silinirse eksik dosya hatası
        hedef = self.kok / "public/arsiv/foto-a.jpg"
        hedef.write_bytes(b"bozuk")
        hatalar, _ = arsiv.sorunlar(None, kok=self.kok)
        self.assertTrue(any("sha256" in h for h in hatalar), hatalar)
        hedef.unlink()
        hatalar, _ = arsiv.sorunlar(None, kok=self.kok)
        self.assertTrue(any("eksik" in h for h in hatalar), hatalar)


class TestYenile(unittest.TestCase):
    def test_hamdan_yeniler_kunyeyi_korur(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            kok = Path(t)
            (kok / "src/kit").mkdir(parents=True)
            kaynak = kok / "k.png"
            Image.new("RGB", (800, 600), (120, 120, 120)).save(kaynak)
            once = dict(arsiv.ekle(kaynak, ad="x", baslik="B", yazar="Y", lisans="CC BY 4.0", kaynak="https://a.b", kok=kok))
            (kok / "public/arsiv/x.jpg").write_bytes(b"bozuk")
            self.assertTrue(arsiv.sorunlar(None, kok)[0])
            self.assertEqual(arsiv.yenile("x", kok), once)
            self.assertEqual(arsiv.sorunlar(None, kok)[0], [])
            with self.assertRaises(arsiv.ArsivHata):
                arsiv.yenile("yok", kok)


class TestCommonsHatasi(unittest.TestCase):
    def test_mesgul_yaniti_bos_sonuc_sayilmaz(self) -> None:
        mesgul = b'{"error": {"code": "cirrussearch-too-busy-error", "info": "busy"}}'
        with mock.patch.object(arsiv, "ag_iste", return_value=(mesgul, {})) as ag, mock.patch.object(arsiv.time, "sleep"):
            with self.assertRaises(arsiv.ArsivHata):
                arsiv.ara("x")
            self.assertEqual(ag.call_count, 3)
        with mock.patch.object(arsiv, "ag_iste", side_effect=[(mesgul, {}), (b'{"query": {"pages": []}}', {})]), mock.patch.object(arsiv.time, "sleep"):
            self.assertEqual(arsiv.ara("x"), [])


if __name__ == "__main__":
    unittest.main()
