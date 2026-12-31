"""araclar/ses_oneri.py testleri."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ses_oneri
from ses_ortak import PROJE_KOKU as GERCEK_KOK
import ses_tasarim


def _calistir(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        kod = ses_oneri.main(argv)
    return kod, out.getvalue(), err.getvalue()


class TestSesOneri(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.kok = Path(self._tmp.name)
        self._eski_kok = ses_oneri.PROJE_KOKU
        ses_oneri.PROJE_KOKU = self.kok

    def tearDown(self) -> None:
        ses_oneri.PROJE_KOKU = self._eski_kok
        self._tmp.cleanup()

    def _ornek_kopyala(self, ad: str = "ornek") -> Path:
        hedef = self.kok / "src" / "videolar" / ad
        shutil.copytree(GERCEK_KOK / "src" / "videolar" / "ornek", hedef)
        return hedef

    def test_ornek_fosfor_oneri_ve_yaz(self) -> None:
        klasor = self._ornek_kopyala("ornek")
        ses_yol = klasor / "ses.json"
        asil_bayt = ses_yol.read_bytes()
        bozuk_bayt = asil_bayt.replace(b'"t": 2.55, "yazi": "fosfor"', b'"t": 2.75, "yazi": "fosfor"', 1)
        self.assertNotEqual(asil_bayt, bozuk_bayt)
        ses_yol.write_bytes(bozuk_bayt)

        # --yaz olmadan: 2.55 önerir, dosyaya dokunmaz
        kod, out, err = _calistir(["ornek"])
        self.assertEqual(kod, 0, err)
        self.assertIn("2.55", out)
        self.assertIn("Yazmak için: npm run ses-oneri -- ornek --yaz", out)
        self.assertEqual(ses_yol.read_bytes(), bozuk_bayt)
        self.assertFalse((self.kok / ".gecici" / "ses-oneri").exists())

        # --yaz ile: asıl metne bayt bayt döner ve yedek oluşur
        kod, out, err = _calistir(["ornek", "--yaz"])
        self.assertEqual(kod, 0, err)
        self.assertEqual(ses_yol.read_bytes(), asil_bayt)
        yedekler = list((self.kok / ".gecici" / "ses-oneri").glob("ornek-*.json"))
        self.assertEqual(len(yedekler), 1)
        self.assertEqual(yedekler[0].read_bytes(), bozuk_bayt)
        self.assertIn("npm run ses -- ornek", out)
        self.assertIn("npm run parca -- ses ornek", out)

    def test_eski_video_yaz_reddedilir(self) -> None:
        eski_ad = sorted(ses_tasarim.ESKI_VIDEOLAR)[0]
        klasor = self._ornek_kopyala(eski_ad)
        ses_yol = klasor / "ses.json"
        asil = ses_yol.read_bytes()

        kod, _, err = _calistir([eski_ad, "--yaz"])
        self.assertEqual(kod, 1)
        self.assertIn("HATA: İlk 10 video değiştirilmez", err)
        self.assertEqual(ses_yol.read_bytes(), asil)
        self.assertFalse((self.kok / ".gecici" / "ses-oneri").exists())

    def test_kesik_kurali_sinirlari(self) -> None:
        olaylar = [
            {"t": 0.12, "efekt": "kesik", "db": -4},   # 0. sn hariç -> öneri yok
            {"t": 2.45, "efekt": "kesik", "db": -4},   # 0.05 sn -> öneri yok
            {"t": 7.32, "efekt": "kesik", "db": -4},   # 0.12 sn -> öneri 7.2
            {"t": 12.30, "efekt": "kesik", "db": -4},  # 0.30 sn -> öneri yok
            {"t": 2.50, "efekt": "whoosh", "hiza": "tepe"},  # 0.10 sn -> öneri 2.4
        ]
        sonuc = ses_oneri.onerileri_bul(olaylar, [], [0.0, 2.4, 7.2, 12.0])
        deg = {(d["sira"], d["alan"]): d["yeni"] for d in sonuc["degisiklikler"]}
        self.assertEqual(deg, {(2, "t"): 7.2, (4, "t"): 2.4})

    def test_esitleme_capasi_ile_sahne_zamanina_geri_cevirme(self) -> None:
        capalar = ses_oneri.capalari_hazirla({"sureSn": 12.0, "capa": [[0, 0], [5.0, 5.0], [10.0, 12.0]]})
        # genislet -> (0,0), (5,5), (5.5,5.5), (10,12): sahne 7.75 <-> video 8.75
        olaylar = [{"t": 7.85, "efekt": "kesik", "db": -4}]
        sonuc = ses_oneri.onerileri_bul(olaylar, [], [0.0, 8.75], capalar=capalar)
        self.assertEqual(len(sonuc["degisiklikler"]), 1)
        self.assertEqual(sonuc["degisiklikler"][0]["yeni"], 7.75)

    def test_metin_icinde_ayrac_bozulmaz(self) -> None:
        metin = (
            '{\n'
            '  "olaylar": [\n'
            '    {"t": 1.0, "efekt": "vurus", "not": "ayraç { \\"t\\": 99 } [test]"},\n'
            '    {"not": "kapanış } { \\"t\\": 88 }", "t": 2.75, "yazi": "fosfor"}\n'
            '  ]\n'
            '}\n'
        )
        yeni = ses_oneri.metinde_degistir(metin, [{"sira": 1, "alan": "t", "yeni": 2.55}])
        self.assertIn('"not": "ayraç { \\"t\\": 99 } [test]"', yeni)
        self.assertIn('"not": "kapanış } { \\"t\\": 88 }"', yeni)
        self.assertEqual(json.loads(yeni)["olaylar"][1]["t"], 2.55)
        self.assertEqual(json.loads(yeni)["olaylar"][0]["t"], 1.0)

    def test_crlf_korunur(self) -> None:
        metin = '{\r\n  "olaylar": [\r\n    {"t": 2.75, "yazi": "fosfor"}\r\n  ]\r\n}\r\n'
        yeni = ses_oneri.metinde_degistir(metin, [{"sira": 0, "alan": "t", "yeni": 2.55}])
        self.assertEqual(yeni, '{\r\n  "olaylar": [\r\n    {"t": 2.55, "yazi": "fosfor"}\r\n  ]\r\n}\r\n')
        self.assertNotIn("\n", yeni.replace("\r\n", ""))

    def test_yazi_sure_eksik_ve_gorsel_elle_bak_siniri(self) -> None:
        olaylar = [
            {"t": 1.0, "yazi": "fosfor"},
            *[{"t": 3.0 + i, "efekt": "vurus", "db": -3} for i in range(7)],
        ]
        yazi_es = [{
            "sira": 0,
            "tur": "fosfor",
            "kod_t": 1.0,
            "plan_t": 1.0,
            "kod_sure": 1.4,
            "plan_sure": 0.9,
        }]
        gorsel = np.array([3.17 + i for i in range(7)], dtype=np.float64)
        sonuc = ses_oneri.onerileri_bul(olaylar, yazi_es, [0.0], gorsel_zamanlar=gorsel)
        self.assertEqual(sonuc["degisiklikler"], [])
        self.assertTrue(any('"sure": 1.4' in s for s in sonuc["elle_bak"]))
        self.assertIn("elle bak: 3.00 sn vurus, görüntüdeki hareket 0.17 sn sonra", sonuc["elle_bak"])
        self.assertIn("… 2 tane daha", sonuc["elle_bak"])

    def test_flac_kayitta_da_esitleme_onerilir(self) -> None:
        kayit = self.kok / "seslendirme" / "ornek.flac"
        kayit.parent.mkdir(parents=True, exist_ok=True)
        kayit.write_bytes(b"")
        with mock.patch.object(ses_oneri, "PROJE_KOKU", self.kok):
            komutlar = ses_oneri._siradaki_komutlar("ornek")
        self.assertIn("esitle.py ornek", komutlar[0])
        self.assertIn("--ses seslendirme/ornek.wav", komutlar[1])

    def test_seslendirme_varsa_siradaki_komutlar(self) -> None:
        klasor = self._ornek_kopyala("ornek")
        ses_yol = klasor / "ses.json"
        ses_yol.write_bytes(ses_yol.read_bytes().replace(b'"t": 2.55', b'"t": 2.75', 1))
        mp3 = self.kok / "seslendirme" / "ornek.mp3"
        mp3.parent.mkdir(parents=True, exist_ok=True)
        mp3.write_bytes(b"")

        with mock.patch("ses_oneri.ses_olc.yazi_anlari", return_value={"yazilar": [{"tur": "fosfor", "t": 2.55, "sure": 0.9}], "okunamayan": 0}), \
             mock.patch("ses_oneri.ses_olc.yazi_eslestir", return_value=[{"sira": 2, "tur": "fosfor", "kod_t": 2.55, "plan_t": 2.75, "kod_sure": 0.9, "plan_sure": 0.9}]):
            kod, out, err = _calistir(["ornek", "--yaz"])
        self.assertEqual(kod, 0, err)
        self.assertIn(".venv\\Scripts\\python -X utf8 araclar\\esitle.py ornek", out)
        self.assertIn("npm run ses -- ornek --ses seslendirme/ornek.wav", out)
        self.assertIn("npm run parca -- ses ornek", out)


if __name__ == "__main__":
    unittest.main()
