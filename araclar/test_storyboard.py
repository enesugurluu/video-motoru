from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import storyboard as sb

ADLAR = {"Kupur", "Kilit"}


def veri(**ek: object) -> dict:
    s = {"soz": "Kilit açıldı.", "zemin": "kagit", "nesneler": [{"ad": "Kilit", "x": 0, "y": 0, "g": 300}], "yazilar": [{"metin": "AÇIK", "x": 90, "y": 300, "boyut": 120}]}
    return {"id": "x", "vurgu": "mavi", "sahneler": [{**s, **ek}]}


class TestDenetle(unittest.TestCase):
    def test_dogru_dosya(self) -> None:
        self.assertEqual(sb.denetle(veri(), "Kilit  açıldı", ADLAR), [])

    def test_arsiv_gorseli_kayitli_olmali(self) -> None:
        v = veri(nesneler=[{"ad": "ArsivFoto", "x": 0, "y": 0, "g": 9, "ozellik": {"ad": "sanik"}}])
        self.assertEqual(sb.denetle(v, None, sb.nesne_adlari(), {"sanik"}), [])
        self.assertIn("sanik", " ".join(sb.denetle(v, None, sb.nesne_adlari(), set())))

    def test_kamera(self) -> None:
        k = [{"z": 1}, {"z": 1.4}]
        foto = {"ad": "DerinFoto", "x": 0, "y": 0, "g": 9, "ozellik": {"ad": "a", "figurler": [{"yol": [[0, 0], [1, 0], [1, 1]], "u": 0.8}]}}
        self.assertEqual(sb.kamera_hatalari({"kamera": k, "nesneler": [{**foto, "u": 1}, {"ad": "Kilit", "u": 0.6}], "yazilar": [{"sabit": True}]}), [])
        for s, parca in (
            ({"nesneler": [{"ad": "Kilit", "u": 2}]}, "kamera gerekir"),
            ({"nesneler": [foto]}, "kamera gerekir"),
            ({"kamera": k[:1]}, "iki hâl"),
            ({"kamera": [{"z": 0}, {}]}, "z değeri"),
            ({"kamera": k, "bantlar": [{"u": 0}]}, "u 0'dan"),
            ({"kamera": k, "yazilar": [{"u": 2}]}, "okunacak yazı"),
            ({"kamera": k, "nesneler": [{**foto, "u": 0.7}]}, "figürün u"),
        ):
            with self.subTest(parca):
                self.assertIn(parca, " ".join(sb.kamera_hatalari(s)))

    def test_kamerali_sahne_iki_kare(self) -> None:
        kareler, etiket = sb.kareleri_ac([{"soz": "a"}, {"soz": "b", "kamera": [{}, {"z": 2}]}])
        self.assertEqual([s.get("kameraAn") for s in kareler], [None, 0, 1])
        self.assertEqual(etiket, [(0, ""), (1, "ilk kare"), (1, "son kare")])

    def test_yazi_hareketi(self) -> None:
        bak = lambda metin, gir=None, **ek: " ".join(sb.yazi_hatalari({"yazilar": [{"metin": metin, **({"gir": gir} if gir else {}), **ek}]}))
        for metin, gir in (("DÜZ", None), ("BU *TEK*", "fosfor"), ("*KİM*", "sansur"), ("O [A>B]", "degis"), ("PARA", "fidye"), ("a\nb", "daktilo")):
            self.assertEqual(bak(metin, gir), "")
        for metin, gir, parca in (("A", "uç", "bilinmiyor"), ("A", "fosfor", "yıldız"), ("A", "degis", "eski>yeni"), ("*A*", None, "uymuyor"), ("[A>B]", "fidye", "uymuyor"), ("A\nB", "yanki", "tek satır")):
            with self.subTest(metin=metin, gir=gir):
                self.assertIn(parca, bak(metin, gir))
        self.assertIn("kutu", bak("A", "fidye", kutu="kagit"))
        kod = (sb.PROJE_KOKU / "src/kit/hareketli-yazi.tsx").read_text("utf-8")
        self.assertEqual(set(re.findall(r"'(\w+)'", kod.split("export type YaziTuru =")[1].split(";")[0])), sb.YAZI_TURLERI)

    def test_yazi_uyarilari(self) -> None:
        bak = lambda *sahneler: " ".join(sb.yazi_uyarilari([{"yazilar": [{"gir": g} if g else {} for g in s]} for s in sahneler]))
        self.assertEqual(sb.yazi_uyarilari([{}]), [])
        self.assertEqual(bak(["fosfor", None], ["fosfor"], ["degis"], ["fidye"]), "")
        self.assertIn("4 farklı", bak(["fosfor"], ["degis"], ["fidye"], ["sansur"]))
        self.assertIn("fidye 2 kez", bak(["fidye"], ["fidye"]))
        self.assertIn("2. sahne: 2 yazı", bak([], ["fosfor", "degis"]))

    def test_gecis(self) -> None:
        g = {"tur": "icinden", "ad": "Buyutec", "x": 1, "y": 2, "g": 3}
        bak = lambda ek, sonraki={"zemin": "kagit"}: " ".join(sb.gecis_hatalari({"gecis": {**g, **ek}}, sb.nesne_adlari(), {"a"}, sonraki))
        self.assertEqual(sb.gecis_hatalari({}, set(), set(), None), [])
        belge = {"ad": "ArsivBelge", "ozellik": {"ad": "a"}}
        for ek in ({}, {"tur": "tasi", "varis": g}, {**belge, "delik": [[0, 0], [1, 0], [1, 1]]}):
            self.assertEqual(bak(ek), "")
        for ek, parca in (
            ({"tur": "uç"}, "türü"), ({"ad": "Uçak"}, "nesnelerde yok"), ({"ad": "Zarf"}, "içinden geçilemez"),
            (belge, "içinden geçilemez"), ({"ad": "Kapi", "ozellik": {"tur": "kasa"}}, "içinden geçilemez"),
            ({"tur": "tasi"}, "varis için"), ({"tur": "supur", "ad": "ArsivFoto"}, "arşivde yok"),
        ):
            with self.subTest(parca):
                self.assertIn(parca, bak(ek))
        self.assertIn("son sahnede", bak({}, None))
        self.assertIn("görünmez", bak({"ad": "Kilit"}, {"zemin": "vurgu"}))
        self.assertEqual(sb.gecis_hatalari({"gecis": {"tur": "supur", "ad": "Zarf", "y": 1, "g": 2}}, sb.nesne_adlari(), set(), {}), [])
        tablo = (sb.PROJE_KOKU / "src/kit/gecis-hesap.ts").read_text("utf-8").split("export const ACIKLIK")[1].split("\n};")[0]
        self.assertEqual(set(re.findall(r"^  ([A-Z]\w+): ", tablo, re.M)), sb.ICINDEN)

    def test_gecis_karesi_ve_tasinan_nesne(self) -> None:
        g = {"tur": "tasi", "ad": "Zarf"}
        kareler, etiket = sb.kareleri_ac([{"soz": "a", "gecis": g}, {"soz": "b"}])
        self.assertEqual(etiket, [(0, ""), (0, "geçiş"), (1, "")])
        self.assertEqual(kareler[1]["sonraki"], {"soz": "b"})
        self.assertEqual(kareler[2]["gelen"], g)

    def test_hatalar(self) -> None:
        for v, parca in (
            (veri(zemin="pembe"), "pembe"),
            (veri(nesneler=[{"ad": "Uçak", "x": 0, "y": 0, "g": 9}]), "Uçak"),
            (veri(nesneler=[{"ad": "Kilit", "x": 0, "y": 0}]), "g eksik"),
            (veri(yazilar=[{"metin": "A", "x": 1, "y": 2}]), "boyut"),
            (veri(soz="Kilit kapandı."), "2. kelimede"),
            (veri(soz="Kilit açıldı. Fazla."), "3. kelimede"),
            ({**veri(), "vurgu": "mor"}, "vurgu"),
            ({**veri(), "sahneler": []}, "sahne yok"),
        ):
            with self.subTest(parca):
                self.assertIn(parca, "\n".join(sb.denetle(v, "Kilit açıldı.", ADLAR)))

    def test_turkce_kelime(self) -> None:
        self.assertEqual(sb.kelimeler("İŞÇİ, DNA'sı IŞIK!"), ["işçi", "dnası", "ışık"])

    def test_sure_tahmini(self) -> None:
        s, gercek = sb.sureler("olmayan-video", [{"soz": "bir iki üç dört beş altı"}, {"soz": "yedi"}])
        self.assertFalse(gercek)
        self.assertEqual(s[0][1], s[1][0])
        self.assertAlmostEqual(s[1][1] - s[1][0], 0.8)

    def test_sayilar_kayitta_yaziyla_okunur(self) -> None:
        yazi = "Polis aradı. 2009'da kadın çıktı. Sonra bitti.".split()
        kayit = "Polis aradı. İki bin dokuzda kadın çıktı. Sonra bitti.".split()
        self.assertEqual(sb.sahne_baslari(yazi, kayit, [2, 3, 2]), [0, 2, 7])
        self.assertIsNone(sb.sahne_baslari(yazi, "bambaşka bir metin burada duruyor".split(), [2, 3, 2]))

    def test_kayitli_nesneler(self) -> None:
        self.assertTrue({"Kupur", "El", "Siluet", "Harita", "Bina"} <= sb.nesne_adlari())


class TestGorselKusur(unittest.TestCase):
    def test_duragan_sahnede_binen_ve_tasan_yazi(self) -> None:
        import numpy as np

        def yazi(metin, x, y, w, blok):
            return {"metin": metin, "x": x, "y": y, "w": w, "h": 160, "punto": 147, "aci": 0,
                    "renk": "rgb(11, 11, 13)", "op": 1, "blok": blok, "muaf": False}

        img = np.full((576, 324, 3), (244, 239, 230), np.uint8)
        img[80:180, ::6] = (11, 11, 13)
        temiz = {"kare": 0, "yazilar": [yazi("KADIN", 90, 300, 500, "d/a"), yazi("YOKTU", 90, 440, 500, "d/b")], "levhalar": [], "zeminler": []}
        kotu = {"kare": 1, "yazilar": [yazi("KADIN", 90, 300, 500, "d/a"), yazi("YOKTU", 90, 340, 1100, "d/b")], "levhalar": [], "zeminler": []}
        b = sb.gorsel_kusurlar([temiz, kotu], {0: img, 1: img})
        self.assertEqual(len(b), 2, b)
        self.assertTrue(all("2. sahne" in x and "HATA" in x for x in b), b)


if __name__ == "__main__":
    unittest.main()
