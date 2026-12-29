"""araclar/altyazi.py testleri: metin düzeltmeleri konuşma zamanını bozmamalı."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import altyazi as al
import parca

SOZ = [{"k": k, "b": i * 0.5, "s": i * 0.5 + 0.4} for i, k in enumerate("Bu Nazi casusunun, yirmi yedi ajanı vardı. Hiçbiri yoktu.".split())]


def satir(*m: str, **ek: object) -> list[dict]:
    return [{"metin": x, "kaydir": 0.0, "yer": al.YER, **ek} for x in m]


class TestEsle(unittest.TestCase):
    def test_yazim_duzeltmesi_zamani_korur(self) -> None:
        z = al.esle(SOZ, "Bu Nazı CASUSUNUN yirmi yedi ajanı vardı! Hiçbiri yoktu.".split())
        self.assertEqual(z, [(w["b"], w["s"]) for w in SOZ])

    def test_iki_sozcuk_yerine_sayi(self) -> None:
        z = al.esle(SOZ, "Bu Nazi casusunun, 27 ajanı vardı. Hiçbiri yoktu.".split())
        self.assertEqual(z[3], (1.5, 2.4))
        self.assertEqual(z[4], (2.5, 2.9))

    def test_bir_sozcuk_ikiye_bolunur(self) -> None:
        z = al.esle(SOZ, "Bu Nazi casusunun, yirmi yedi ajanı var dı. Hiçbiri yoktu.".split())
        self.assertAlmostEqual(z[6][0], 3.0)
        self.assertAlmostEqual(z[7][1], 3.4)
        self.assertAlmostEqual(z[6][1], z[7][0])
        self.assertEqual(z[8], (3.5, 3.9))

    def test_eklenen_ve_silinen_sozcuk(self) -> None:
        z = al.esle(SOZ, "İşte Bu Nazi casusunun, tam yirmi yedi vardı. yoktu. bile".split())
        self.assertTrue(all(z))
        self.assertEqual(sorted(b for b, _ in z), [b for b, _ in z])
        self.assertEqual(z[-3], (3.0, 3.4))

    def test_metin_tumuyle_degisse_de_sureye_yayilir(self) -> None:
        z = al.esle(SOZ, ["bambaşka", "bir", "cümle"])
        self.assertAlmostEqual(z[0][0], 0.0)
        self.assertAlmostEqual(z[-1][1], 4.4)


class TestMetin(unittest.TestCase):
    def test_oku(self) -> None:
        renk, s = al.metin_oku("\ufeff# not\n@renk nane\n\nBir  iki {+0,2} {yer 1140}\nüç\n")
        self.assertEqual((renk, s[0], s[1]["yer"]), ("nane", {"metin": "Bir iki", "kaydir": 0.2, "yer": 1140}, al.YER))

    def test_anlasilir_hata(self) -> None:
        for kotu in ("merhaba", "@renk mor\na", "@renk sari\na {hızlı}", "@renk sari\na {+9}", "@renk sari\na {yer 99}", "@renk sari\na {+1"):
            with self.subTest(metin=kotu), self.assertRaises(al.AltyaziHata):
                al.metin_oku(kotu)

    def test_bol(self) -> None:
        s = al.bol("Otuz yıl sonra Charles Darrow, oyunu da sattı. Ve milyoner oldu.".split())
        self.assertIn("Ve milyoner oldu.", s)
        self.assertFalse(any(x.startswith("da ") or x.endswith("Charles") for x in s))


class TestSerit(unittest.TestCase):
    def test_kaydirma_ve_son(self) -> None:
        v, _ = al.seritle(SOZ, "sari", satir("Bu Nazi casusunun,") + satir("yirmi yedi ajanı vardı.", kaydir=0.2), 3.2)
        self.assertEqual(v["seritler"][1]["b"], 1.7)
        self.assertEqual(v["seritler"][1]["s"], 3.2)

    def test_geri_sira_hata_verir(self) -> None:
        with self.assertRaises(al.AltyaziHata):
            al.seritle(SOZ, "sari", satir("Bu", kaydir=2.0) + satir("Nazi"), 9)

    def test_bos_metin(self) -> None:
        self.assertEqual(al.seritle(SOZ, "sari", [], 9)[0]["seritler"], [])

    def test_fark_yalniz_degisen_seridi_verir(self) -> None:
        a = al.seritle(SOZ, "sari", satir("Bu Nazi casusunun,", "yirmi yedi", "ajanı vardı."), 9)[0]
        b = al.seritle(SOZ, "sari", satir("Bu Nazi casusunun,", "27", "ajanı vardı."), 9)[0]
        self.assertEqual(al.fark(a, a), [])
        self.assertEqual((al.degisen_satir(a, a), al.degisen_satir(a, b), al.degisen_satir(None, b)), (0, 1, 3))
        self.assertEqual(set(al.fark(a, b)), {(1.5, 2.5)})
        self.assertEqual(len(al.fark(None, a)), 3)
        self.assertEqual(len(al.fark(a, {**a, "renk": "mavi"})), 6)

    def test_kapali_altyazi_videoda_yok_sayilir(self) -> None:
        a = al.seritle(SOZ, "sari", satir("Bu Nazi casusunun,", "yirmi yedi", "ajanı vardı."), 9)[0]
        b = al.seritle(SOZ, "mavi", satir("Bu Nazi casusunun,", "27"), 9)[0]
        acik, kapali, kapali2 = {"goster": True, **a}, {"goster": False, **a}, {"goster": False, **b}
        self.assertEqual((al.fark(None, kapali), al.degisen_satir(None, kapali)), ([], 0))
        self.assertEqual((al.fark(kapali, kapali2), al.degisen_satir(kapali, kapali2)), ([], 0))
        self.assertEqual((len(al.fark(acik, kapali)), al.degisen_satir(acik, kapali)), (3, 3))
        self.assertEqual((len(al.fark(kapali, acik)), al.degisen_satir(kapali, acik)), (3, 3))
        self.assertEqual(al.fark(a, acik), [], "goster alanı olmayan eski kayıt açık sayılmalı")

    def test_goster_satiri(self) -> None:
        self.assertFalse(al.gosterilsin("@renk sari\nBu"))
        self.assertFalse(al.gosterilsin("@goster hayir\n@renk sari\nBu"))
        self.assertTrue(al.gosterilsin("\ufeff@goster evet\n@renk sari\nBu"))
        self.assertEqual(al.metin_oku("@goster evet\n@renk sari\nBu"), al.metin_oku("@renk sari\nBu"))
        for bozuk in ("@goster", "@goster açık"):
            with self.subTest(bozuk), self.assertRaises(al.AltyaziHata):
                al.metin_oku(f"{bozuk}\n@renk sari\nBu")


class TestVideolar(unittest.TestCase):
    def test_sekiz_video(self) -> None:
        for vid in al.videolar():
            with self.subTest(video=vid):
                soz = al.konusma(vid)
                renk, satirlar = al.metin_oku((al.METIN_KL / f"{vid}.txt").read_text("utf-8"))
                son = parca.sahneleri_oku(vid)[1][-1][0] / parca.FPS
                veri, kel = al.seritle(soz, renk, satirlar, son)
                s = veri["seritler"]
                self.assertEqual(len(s), len(satirlar), "imza sahnesine taşan şerit var")
                self.assertTrue(all(x["b"] < x["s"] <= son + 1e-3 for x in s))
                self.assertTrue(all(x["s"] <= y["b"] + 1e-3 for x, y in zip(s, s[1:])), "şeritler çakışıyor")
                self.assertTrue(all(p["b"] <= q["b"] for x in s for p, q in zip(x["k"], x["k"][1:])))


if __name__ == "__main__":
    unittest.main()
