"""araclar/altyazi_sayfa.py için birim ve entegrasyon testleri."""

from __future__ import annotations

import http.client
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import altyazi
import altyazi_sayfa
import parca


def _ornek_konusma(_vid: str) -> list[dict]:
    return [
        {"k": "Merhaba", "b": 0.0, "s": 0.5},
        {"k": "dünya.", "b": 0.6, "s": 1.2},
        {"k": "İkinci", "b": 1.5, "s": 2.0},
        {"k": "satır.", "b": 2.1, "s": 2.8},
    ]


def _ornek_sahneler(_vid: str) -> tuple[int, list[tuple[int, int]]]:
    return 300, [(0, 240), (240, 300)]


class AltyaziSayfaTest(unittest.TestCase):
    def setUp(self) -> None:
        self.gecici = tempfile.TemporaryDirectory()
        self.kok = Path(self.gecici.name)
        self.metin_kl = self.kok / "altyazi"
        self.cikti_kl = self.kok / "cikti"
        self.yazilan_kl = self.kok / "yazilan"
        self.metin_kl.mkdir()
        self.cikti_kl.mkdir()
        self.yazilan_kl.mkdir()

        self.mp4_veri = bytes(range(256)) * 100  # 25600 bayt
        (self.cikti_kl / "deneme.mp4").write_bytes(self.mp4_veri)
        (self.metin_kl / "deneme.txt").write_text(
            "@renk kirmizi\nMerhaba dünya.\nİkinci satır.\n",
            encoding="utf-8",
        )

        def sahte_degisirse_yaz(yol: Path, metin: str) -> None:
            hedef = self.yazilan_kl / yol.name
            hedef.write_text(metin, encoding="utf-8")

        self._yamalar = [
            mock.patch.object(altyazi, "METIN_KL", self.metin_kl),
            mock.patch.object(altyazi, "videolar", return_value=["deneme"]),
            mock.patch.object(altyazi, "konusma", side_effect=_ornek_konusma),
            mock.patch.object(altyazi, "_degisirse_yaz", side_effect=sahte_degisirse_yaz),
            mock.patch.object(parca, "sahneleri_oku", side_effect=_ornek_sahneler),
        ]
        for y in self._yamalar:
            y.start()

        self.sunucu = altyazi_sayfa.sunucu_olustur(port=0, cikti_kl=self.cikti_kl)
        self.port = self.sunucu.server_port
        self.thread = threading.Thread(target=self.sunucu.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.sunucu.shutdown()
        self.sunucu.server_close()
        self.thread.join(timeout=3)
        for y in reversed(self._yamalar):
            y.stop()
        self.gecici.cleanup()

    def _istek(
        self,
        metot: str,
        yol: str,
        govde: object | None = None,
        basliklar: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            hdrs = dict(basliklar or {})
            veri: bytes | None = None
            if govde is not None:
                if isinstance(govde, (bytes, bytearray)):
                    veri = bytes(govde)
                else:
                    veri = json.dumps(govde, ensure_ascii=False).encode("utf-8")
                hdrs.setdefault("Content-Type", "application/json")
            elif metot == "POST":
                hdrs.setdefault("Content-Type", "application/json")
            conn.request(metot, yol, body=veri, headers=hdrs)
            resp = conn.getresponse()
            icerik = resp.read()
            return resp.status, {k.lower(): v for k, v in resp.getheaders()}, icerik
        finally:
            conn.close()

    def test_sayfa_ve_liste_ve_altyazi(self) -> None:
        kod, baslik, veri = self._istek("GET", "/")
        self.assertEqual(kod, 200)
        self.assertIn("text/html", baslik["content-type"])
        self.assertIn("Altyazı düzenleyici", veri.decode("utf-8"))

        kod, _, veri = self._istek("GET", "/api/videolar")
        self.assertEqual(kod, 200)
        self.assertEqual(json.loads(veri), [{"id": "deneme", "video": True}])

        kod, _, veri = self._istek("GET", "/api/altyazi/deneme")
        self.assertEqual(kod, 200)
        sonuc = json.loads(veri)
        self.assertEqual(sonuc["renk"], "kirmizi")
        self.assertEqual(len(sonuc["satirlar"]), 2)
        self.assertEqual(sonuc["satirlar"][0]["metin"], "Merhaba dünya.")
        self.assertIsInstance(sonuc["satirlar"][0]["b"], float)
        self.assertIsInstance(sonuc["satirlar"][0]["s"], float)
        self.assertFalse(sonuc["gomulu"])
        self.assertFalse(sonuc["goster"], "ayar yoksa altyazı kapalıdır")
        self.assertEqual(sonuc["degisen"], 0)
        self.assertTrue(sonuc["surum"])

    def test_goster_anahtari(self) -> None:
        txt_yol = self.metin_kl / "deneme.txt"
        govde = {"goster": True, "renk": "sari", "satirlar": [{"metin": "Merhaba dünya.", "kaydir": 0, "yer": 1352}, {"metin": "İkinci satır.", "kaydir": 0, "yer": 1352}]}
        kod, _, veri = self._istek("POST", "/api/onizle/deneme", govde)
        self.assertEqual((kod, json.loads(veri)["goster"], json.loads(veri)["degisen"]), (200, True, 2))
        self.assertNotIn("@goster evet", txt_yol.read_text("utf-8"))

        self.assertEqual(self._istek("POST", "/api/kaydet/deneme", govde)[0], 200)
        self.assertIn("\n@goster evet\n", txt_yol.read_text("utf-8"))
        self.assertTrue(json.loads((self.yazilan_kl / "altyazi.json").read_text("utf-8"))["goster"])

        # Ayarı bilmeyen istek dosyadakini korur.
        ayarsiz = {k: v for k, v in govde.items() if k != "goster"}
        self.assertEqual(self._istek("POST", "/api/kaydet/deneme", ayarsiz)[0], 200)
        self.assertIn("\n@goster evet\n", txt_yol.read_text("utf-8"))

        self.assertEqual(self._istek("POST", "/api/kaydet/deneme", {**govde, "goster": False})[0], 200)
        self.assertIn("\n@goster hayir\n", txt_yol.read_text("utf-8"))
        self.assertEqual(self._istek("POST", "/api/kaydet/deneme", {**govde, "goster": "evet"})[0], 400)

    def test_onizle_diske_yazmaz_kaydet_yazar(self) -> None:
        txt_yol = self.metin_kl / "deneme.txt"
        onceki = txt_yol.read_text("utf-8")

        yeni_govde = {
            "renk": "nane",
            "satirlar": [
                {"metin": "Merhaba dünya!", "kaydir": 0.1, "yer": 1140},
                {"metin": "İkinci satır.", "kaydir": 0.0, "yer": 1352},
            ],
        }
        kod, _, veri = self._istek("POST", "/api/onizle/deneme", yeni_govde)
        self.assertEqual(kod, 200)
        sonuc = json.loads(veri)
        self.assertEqual(sonuc["renk"], "nane")
        self.assertEqual(sonuc["satirlar"][0]["yer"], 1140)
        self.assertEqual(txt_yol.read_text("utf-8"), onceki)
        self.assertFalse((self.yazilan_kl / "altyazi.json").exists())

        kod, _, _ = self._istek("POST", "/api/kaydet/deneme", yeni_govde)
        self.assertEqual(kod, 200)
        self.assertIn("@renk nane", txt_yol.read_text("utf-8"))
        self.assertIn("{+0.1}", txt_yol.read_text("utf-8"))
        self.assertIn("{yer 1140}", txt_yol.read_text("utf-8"))
        self.assertTrue((self.yazilan_kl / "altyazi.json").exists())

    def test_gecersiz_veriler_400(self) -> None:
        bozuklar = [
            {"renk": "mor", "satirlar": [{"metin": "Merhaba", "kaydir": 0, "yer": 1352}]},
            {"renk": "sari", "satirlar": [{"metin": "Satır {bozuk}", "kaydir": 0, "yer": 1352}]},
            {"renk": "sari", "satirlar": [{"metin": "#yorum", "kaydir": 0, "yer": 1352}]},
            {"renk": "sari", "satirlar": [{"metin": "@renk sari", "kaydir": 0, "yer": 1352}]},
            {"renk": "sari", "satirlar": [{"metin": "ilk\nikinci", "kaydir": 0, "yer": 1352}]},
            {"renk": "sari", "satirlar": [{"metin": "Merhaba", "kaydir": 3.5, "yer": 1352}]},
            {"renk": "sari", "satirlar": [{"metin": "Merhaba", "kaydir": True, "yer": 1352}]},
            {"renk": "sari", "satirlar": [{"metin": "Merhaba", "kaydir": 0, "yer": 100}]},
            {"renk": "sari", "satirlar": [{"metin": "Merhaba", "kaydir": 0, "yer": 1352.5}]},
            {"renk": "sari", "satirlar": [{"metin": "a", "kaydir": 0, "yer": 1352}] * 501},
        ]
        for govde in bozuklar:
            kod, _, veri = self._istek("POST", "/api/onizle/deneme", govde)
            self.assertEqual(kod, 400, f"400 bekleniyordu: {govde}")
            self.assertIn("hata", json.loads(veri))

    def test_bilinmeyen_id_ve_yol_gecisi_404(self) -> None:
        for yol in (
            "/api/altyazi/yok",
            "/api/altyazi/../deneme",
            "/api/altyazi/..%2Fdeneme",
            "/medya/yok.mp4",
            "/medya/..%2Fdeneme.mp4",
        ):
            kod, _, _ = self._istek("GET", yol)
            self.assertEqual(kod, 404, f"404 bekleniyordu: {yol}")

    def test_host_origin_ve_content_type_403(self) -> None:
        kod, _, _ = self._istek("GET", "/api/videolar", basliklar={"Host": f"evil.local:{self.port}"})
        self.assertEqual(kod, 403)

        kod, _, _ = self._istek(
            "POST",
            "/api/onizle/deneme",
            {"renk": "sari", "satirlar": [{"metin": "Merhaba", "kaydir": 0, "yer": 1352}]},
            basliklar={"Origin": "http://saldirgan.example"},
        )
        self.assertEqual(kod, 403)

        kod, _, _ = self._istek(
            "POST",
            "/api/onizle/deneme",
            b"{}",
            basliklar={"Content-Type": "text/plain"},
        )
        self.assertEqual(kod, 403)

    def test_medya_range_206_ve_416(self) -> None:
        kod, baslik, veri = self._istek("GET", "/medya/deneme.mp4")
        self.assertEqual(kod, 200)
        self.assertEqual(baslik["cache-control"], "no-store")
        self.assertEqual(baslik["accept-ranges"], "bytes")
        self.assertEqual(veri, self.mp4_veri)

        kod, baslik, veri = self._istek("GET", "/medya/deneme.mp4", basliklar={"Range": "bytes=100-199"})
        self.assertEqual(kod, 206)
        self.assertEqual(baslik["content-range"], f"bytes 100-199/{len(self.mp4_veri)}")
        self.assertEqual(veri, self.mp4_veri[100:200])

        kod, baslik, veri = self._istek("GET", "/medya/deneme.mp4", basliklar={"Range": "bytes=-50"})
        self.assertEqual(kod, 206)
        self.assertEqual(veri, self.mp4_veri[-50:])

        kod, baslik, _ = self._istek("GET", "/medya/deneme.mp4", basliklar={"Range": "bytes=999999-"})
        self.assertEqual(kod, 416)
        self.assertEqual(baslik["content-range"], f"bytes */{len(self.mp4_veri)}")

    def test_is_cakismasi_409_bitti_ve_hata(self) -> None:
        self.sunucu.is_komutu = lambda _vid, _hedef: [
            sys.executable,
            "-c",
            "import time; print('isleniyor', flush=True); time.sleep(0.4); print('tamam', flush=True)",
        ]
        kod, _, _ = self._istek("POST", "/api/isle/deneme", {})
        self.assertEqual(kod, 202)

        kod2, _, _ = self._istek("POST", "/api/isle/deneme", {})
        self.assertEqual(kod2, 409)

        son = {}
        for _ in range(50):
            _, _, veri = self._istek("GET", "/api/is")
            son = json.loads(veri)
            if son["durum"] != "calisiyor":
                break
            time.sleep(0.05)
        self.assertEqual(son["durum"], "bitti")
        self.assertIn("tamam", son["mesaj"])

        self.sunucu.is_komutu = lambda _vid, _hedef: [
            sys.executable,
            "-c",
            "import sys; print('render bozuldu', file=sys.stderr); sys.exit(1)",
        ]
        kod, _, _ = self._istek("POST", "/api/isle/deneme", {})
        self.assertEqual(kod, 202)

        for _ in range(50):
            _, _, veri = self._istek("GET", "/api/is")
            son = json.loads(veri)
            if son["durum"] != "calisiyor":
                break
            time.sleep(0.05)
        self.assertEqual(son["durum"], "hata")
        self.assertIn("render bozuldu", son["mesaj"])


if __name__ == "__main__":
    unittest.main()
