"""araclar/senaryo_denetle.py için testler."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import senaryo_denetle as sd


class TestKancaKurallari(unittest.TestCase):
    def _bayrak(self, metin: str) -> list[str]:
        return sd.puanla(metin)[3]

    def test_selamlama_ve_on_soz_yakalanir(self) -> None:
        for metin in ("Merhaba arkadaşlar, 1925'te bir adam", "Selam, bu adam 23 milyon dolar kaybetti",
                      "1925'te bu videoda anlatacağım adam", "Bugün size bir dolandırıcıyı anlatacağım"):
            with self.subTest(metin=metin):
                self.assertTrue(self._bayrak(metin))

    def test_selamla_baslayan_ozel_ad_selamlama_sayilmaz(self) -> None:
        for metin in ("Selami Bey 1923'te öldü", "Selamet Vapuru 1916'da battı"):
            with self.subTest(metin=metin):
                self.assertEqual(self._bayrak(metin), [])

    def test_temiz_kanca_bayraksiz(self) -> None:
        self.assertEqual(self._bayrak("1925'te bir adam Eyfel Kulesi'ni iki kez sattı"), [])

    def test_buyuk_harf_turkce_kuculur(self) -> None:
        self.assertEqual(sd.tr_kucuk("KAYBETTİ IŞIK"), "kaybetti ışık")
        stakes_buyuk = sd.puanla("23 MİLYON DOLAR KAYBETTİ")[0]["STAKES"][0]
        stakes_kucuk = sd.puanla("23 milyon dolar kaybetti")[0]["STAKES"][0]
        self.assertEqual(stakes_buyuk, stakes_kucuk)

    def test_insan_sozcugu_seslenis_sayilmaz(self) -> None:
        self.assertLess(sd.hitap("Bir insan 40 yıl saklandı")[0], 100)
        self.assertEqual(sd.hitap("Sen olsan ne yapardın")[0], 100)
        self.assertEqual(sd.hitap("Bunu duyunca şaşıracaksın")[0], 100)


class TestEkranYazisi(unittest.TestCase):
    def test_alti_sozcuk_siniri(self) -> None:
        asan = sd.ekran_denetle(["23 MİLYON DOLARLIK SİNEK", "bir iki üç dört beş altı yedi"])
        self.assertEqual([n for _, n in asan], [7])

    def test_ilk_sahne_yazilari_okunur(self) -> None:
        kod = (
            "<Sahne bas={0} son={2}>\n"
            "  <HareketliYazi tur=\"sansur\" metin={'CEVABI\\n*SONRA*\\nAÇAR'} boyut={190} />\n"
            "  <HareketliYazi tur=\"degis\" metin=\"[ESKİ>YENİ] PARA\" />\n"
            "  <TekKelime kelimeler={[['PİL', 0.1], ['*YOK*', 0.7]]} son={1.6} />\n"
            "</Sahne>\n"
            "<Sahne bas={2} son={4}><HareketliYazi metin=\"İKİNCİ SAHNE BURAYA SAYILMAZ\" /></Sahne>\n"
        )
        self.assertEqual(sd.ilk_sahne_yazilari(kod), ["CEVABI SONRA AÇAR", "YENİ PARA", "PİL YOK"])

    def test_ilk_sahnenin_yerel_bilesenleri_acilir(self) -> None:
        kod = (
            "const Baslik: React.FC = () => <Yazi metin=\"EV SAHİPLERİ\" />;\n"
            "const Acilis: React.FC = () => {\n"
            "  /* metin=\"YORUMDAKİ YAZI\" */\n"
            "  return (\n    <Kamera>\n      <Yazi metin={'MONOPOLY'} />\n      <Baslik />\n    </Kamera>\n  );\n"
            "};\n"
            "const Ikinci: React.FC = () => {\n  return <Yazi metin=\"SAYILMAZ\" />;\n};\n"
            "export const Video = () => (\n"
            "  <Sahne bas={0} son={2}><Acilis /></Sahne>\n"
            "  <Sahne bas={2} son={4}><Ikinci /></Sahne>\n"
            ");\n"
        )
        self.assertEqual(sd.ilk_sahne_yazilari(kod), ["MONOPOLY", "EV SAHİPLERİ"])

    def test_yazim_bicimleri(self) -> None:
        for oz, beklenen in (
            ("metin={'1925\\'TE\\nEYFEL\\'İ SATTI'}", ["1925'TE EYFEL'İ SATTI"]),
            ("metin='TEK TIRNAK'", ["TEK TIRNAK"]),
            ("metin={`TERS TIRNAK`}", ["TERS TIRNAK"]),
            ("metin=\"EYFEL'İ SATTI\"", ["EYFEL'İ SATTI"]),
            ("metin=\"\"", []),
            ("kelimeler={[[\"PİL\", 0.1], [\"YOK\", 0.7]]}", ["PİL YOK"]),
        ):
            with self.subTest(oz=oz):
                self.assertEqual(sd.ilk_sahne_yazilari(f"<Sahne bas={{0}} son={{2}}><Yazi {oz} /></Sahne>"), beklenen)

    def test_dosyada_isaretler_sayilmaz(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "ekran.txt"
            yol.write_text("BİR HATA [HER ŞEYİ>TEK PARÇA] *YENİLER*\n", "utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(sd.main(["ekran", str(yol)]), 0)

    def test_yazi_bulunamazsa_tamam_denmez(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "bos.txt"
            yol.write_text("\n", "utf-8")
            cikti = io.StringIO()
            with redirect_stdout(cikti):
                self.assertEqual(sd.main(["ekran", str(yol)]), 2)
            self.assertNotIn("Tamam", cikti.getvalue())

    def test_ekran_kipi_cikis_kodu(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "ekran.txt"
            yol.write_text("KISA YAZI\n", "utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(sd.main(["ekran", str(yol)]), 0)
            yol.write_text("bu yazı ekranda tam yedi sözcükten oluşuyor\n", "utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(sd.main(["ekran", str(yol)]), 1)

    def test_hook_kipi_zayif_kancada_1_doner(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "hook.txt"
            yol.write_text("Merhaba arkadaşlar bugün bir şey anlatacağım\n", "utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(sd.main(["hook", str(yol)]), 1)


if __name__ == "__main__":
    unittest.main()
