"""Kısa video motoru altyazılarını tarayıcıda düzenlemek için yerel HTTP sunucusu.

Kullanım:
  python -X utf8 araclar/altyazi_sayfa.py [--port 4173] [--ac] [--cikti <klasor>]
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import altyazi
import parca
from ses_ortak import PROJE_KOKU, utf8_konsol

VARSAYILAN_PORT = 4173
MAX_GOVDE = 1024 * 1024
MAX_SATIR = 500
PARCA_BOYUTU = 256 * 1024
HTML_YOL = Path(__file__).resolve().with_name("altyazi_sayfa.html")
_ARALIK_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


class _IsYonetici:
    """Aynı anda tek altyazı işleme alt sürecini yönetir."""

    def __init__(self) -> None:
        self._kilit = threading.Lock()
        self._id: str | None = None
        self._durum: str = "yok"
        self._baslangic: float = 0.0
        self._bitis: float | None = None
        self._satirlar: deque[str] = deque(maxlen=20)

    def baslat(self, vid: str, komut: list[str], cwd: Path) -> dict:
        with self._kilit:
            if self._durum == "calisiyor":
                raise RuntimeError("Başka bir video zaten işleniyor")
            try:
                proc = subprocess.Popen(
                    komut,
                    cwd=str(cwd),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
            except OSError as e:
                self._id = vid
                self._durum = "hata"
                self._baslangic = time.monotonic()
                self._bitis = self._baslangic
                self._satirlar.clear()
                self._satirlar.append(f"İşlem başlatılamadı: {e}")
                return self._durum_kilitsiz()

            self._id = vid
            self._durum = "calisiyor"
            self._baslangic = time.monotonic()
            self._bitis = None
            self._satirlar.clear()
            t = threading.Thread(target=self._izle, args=(proc,), daemon=True)
            t.start()
            return self._durum_kilitsiz()

    def _izle(self, proc: subprocess.Popen[str]) -> None:
        try:
            assert proc.stdout is not None
            for ham in proc.stdout:
                satir = ham.rstrip("\r\n")
                if satir.strip():
                    with self._kilit:
                        self._satirlar.append(satir)
            kod = proc.wait()
            with self._kilit:
                self._durum = "bitti" if kod == 0 else "hata"
                self._bitis = time.monotonic()
                if kod != 0 and not self._satirlar:
                    self._satirlar.append(f"İşlem hata koduyla sonlandı ({kod})")
        except Exception as e:
            with self._kilit:
                self._durum = "hata"
                self._bitis = time.monotonic()
                self._satirlar.append(str(e))
        finally:
            if proc.stdout is not None:
                try:
                    proc.stdout.close()
                except OSError:
                    pass

    def _durum_kilitsiz(self) -> dict:
        if self._durum == "yok":
            sure = 0.0
        elif self._durum == "calisiyor":
            sure = max(0.0, time.monotonic() - self._baslangic)
        else:
            sure = max(0.0, (self._bitis or self._baslangic) - self._baslangic)
        return {
            "id": self._id,
            "durum": self._durum,
            "sure": round(sure, 1),
            "mesaj": "\n".join(self._satirlar),
        }

    def durum(self) -> dict:
        with self._kilit:
            return self._durum_kilitsiz()


class AltyaziSunucu(ThreadingHTTPServer):
    allow_reuse_address = False  # Windows aynı portu iki süreçle paylaştırabiliyor
    daemon_threads = True

    def __init__(
        self,
        adres: tuple[str, int],
        cikti_kl: Path | None = None,
        is_komutu: Callable[[str, Path], list[str]] | None = None,
    ) -> None:
        super().__init__(adres, IstekIsleyici)
        self.ozel_cikti = cikti_kl is not None
        self.cikti_kl = (cikti_kl or (PROJE_KOKU / "cikti")).resolve()
        self.is_komutu = is_komutu
        self.is_yonetici = _IsYonetici()


def _dogrula_istek_verisi(veri: object) -> tuple[str, list[dict]]:
    if not isinstance(veri, dict):
        raise altyazi.AltyaziHata("Geçersiz istek biçimi")
    renk = veri.get("renk")
    if not isinstance(renk, str) or renk not in altyazi.RENK_ADLARI:
        raise altyazi.AltyaziHata(f"Geçersiz renk; geçerli renkler: {', '.join(altyazi.RENK_ADLARI)}")
    ham_satirlar = veri.get("satirlar")
    if not isinstance(ham_satirlar, list):
        raise altyazi.AltyaziHata("Satırlar liste olmalı")
    if len(ham_satirlar) > MAX_SATIR:
        raise altyazi.AltyaziHata(f"En çok {MAX_SATIR} satır olabilir")

    temiz: list[dict] = []
    min_yer, max_yer = altyazi.YER_ARALIGI
    for i, x in enumerate(ham_satirlar, 1):
        if not isinstance(x, dict):
            raise altyazi.AltyaziHata(f"{i}. satır geçersiz")
        metin = x.get("metin")
        if not isinstance(metin, str):
            raise altyazi.AltyaziHata(f"{i}. satır metin olmalı")
        if "\n" in metin or "\r" in metin:
            raise altyazi.AltyaziHata(f"{i}. satırda satır sonu olamaz")
        if "{" in metin or "}" in metin:
            raise altyazi.AltyaziHata(f"{i}. satırda süslü parantez ({{ veya }}) olamaz")
        s = " ".join(metin.split())
        if not s:
            raise altyazi.AltyaziHata(f"{i}. satır boş olamaz")
        if s.startswith("#") or s.startswith("@"):
            raise altyazi.AltyaziHata(f"{i}. satır # veya @ ile başlayamaz")

        kaydir = x.get("kaydir", 0.0)
        if isinstance(kaydir, bool) or not isinstance(kaydir, (int, float)) or not math.isfinite(kaydir):
            raise altyazi.AltyaziHata(f"{i}. satırda kaydırma sayı olmalı")
        kaydir_f = round(float(kaydir), 3)
        if kaydir_f < -3.0 or kaydir_f > 3.0:
            raise altyazi.AltyaziHata(f"{i}. satırda kaydırma -3 ile +3 saniye arasında olmalı")

        yer = x.get("yer", altyazi.YER)
        if isinstance(yer, bool) or not isinstance(yer, int):
            raise altyazi.AltyaziHata(f"{i}. satırda yer tam sayı olmalı")
        if not (min_yer <= yer <= max_yer):
            raise altyazi.AltyaziHata(f"{i}. satırda yer {min_yer}-{max_yer} arasında olmalı")

        temiz.append({"metin": s, "kaydir": kaydir_f, "yer": yer})
    return renk, temiz


def _son_saniye(vid: str) -> float:
    return parca.sahneleri_oku(vid)[1][-1][0] / parca.FPS


def _goster_oku(ham: dict, vid: str) -> bool:
    goster = ham.get("goster", altyazi.acik_mi(vid))
    if not isinstance(goster, bool):
        raise altyazi.AltyaziHata("goster true ya da false olmalı")
    return goster


def _altyazi_yaniti(vid: str, renk: str, satirlar: list[dict], veri: dict, cikti_kl: Path) -> dict:
    seritler = veri["seritler"]
    eslesir = len(seritler) == len(satirlar)
    satir_cikti = [
        {
            "metin": x["metin"],
            "kaydir": x["kaydir"],
            "yer": x["yer"],
            "b": seritler[i]["b"] if eslesir else None,
            "s": seritler[i]["s"] if eslesir else None,
        }
        for i, x in enumerate(satirlar)
    ]
    hedef = cikti_kl / f"{vid}.mp4"
    gomulu_veri = parca._gomulu_oku(hedef)
    surum = str(hedef.stat().st_mtime_ns) if hedef.is_file() else ""
    return {
        "goster": veri["goster"],
        "renk": renk,
        "satirlar": satir_cikti,
        "uyarilar": altyazi.uyarilar(veri),
        "degisen": altyazi.degisen_satir(gomulu_veri, veri),
        "gomulu": altyazi.gorunen(gomulu_veri) is not None,
        "surum": surum,
    }


def _video_id_coz(ham: str) -> str | None:
    vid = urllib.parse.unquote(ham)
    if not vid or "/" in vid or "\\" in vid or ".." in vid:
        return None
    if vid not in altyazi.videolar():
        return None
    return vid


def _aralik_coz(baslik: str, boyut: int) -> tuple[int, int] | None:
    m = _ARALIK_RE.match(baslik.strip())
    if not m or boyut <= 0:
        return None
    a_str, b_str = m.group(1), m.group(2)
    if not a_str and not b_str:
        return None
    if a_str:
        bas = int(a_str)
        son = int(b_str) if b_str else boyut - 1
        if bas >= boyut or bas > son:
            return None
        son = min(son, boyut - 1)
        return bas, son
    ek = int(b_str)
    if ek <= 0:
        return None
    bas = max(0, boyut - ek)
    return bas, boyut - 1


class IstekIsleyici(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: AltyaziSunucu

    def log_message(self, format: str, *args: object) -> None:
        return

    def _izinli_hostlar(self) -> set[str]:
        p = self.server.server_port
        return {f"127.0.0.1:{p}", f"localhost:{p}"}

    def _host_denetle(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        if host not in self._izinli_hostlar():
            self._json_gonder(403, {"hata": "Yetkisiz istek"})
            return False
        return True

    def _post_denetle(self) -> bool:
        if not self._host_denetle():
            return False
        ct = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if ct != "application/json":
            self._json_gonder(403, {"hata": "İçerik türü application/json olmalı"})
            return False
        origin = (self.headers.get("Origin") or "").strip().lower()
        if origin:
            p = self.server.server_port
            if origin not in {f"http://127.0.0.1:{p}", f"http://localhost:{p}"}:
                self._json_gonder(403, {"hata": "Yetkisiz kaynak (Origin)"})
                return False
        return True

    def _govdeyi_bosalt(self) -> None:
        """Reddedilen isteğin gövdesini okuyup atar; okunmadan kapanan bağlantıda Windows 403 yanıtını da iptal edebiliyor."""
        try:
            self.connection.settimeout(1)
            self.rfile.read(min(MAX_GOVDE, max(0, int(self.headers.get("Content-Length") or 0))))
        except (OSError, ValueError):
            pass

    def _govde_oku(self) -> bytes | None:
        ham_uz = self.headers.get("Content-Length")
        if ham_uz is None:
            return b""
        try:
            uz = int(ham_uz)
        except ValueError:
            self._json_gonder(400, {"hata": "Geçersiz Content-Length"})
            return None
        if uz < 0:
            self._json_gonder(400, {"hata": "Geçersiz Content-Length"})
            return None
        if uz > MAX_GOVDE:
            self._json_gonder(413, {"hata": "İstek gövdesi 1 MB sınırını aşıyor"})
            return None
        return self.rfile.read(uz) if uz else b""

    def _json_gonder(self, kod: int, veri: object) -> None:
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(kod)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(govde)))
            self.end_headers()
            self.wfile.write(govde)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def _html_gonder(self) -> None:
        govde = HTML_YOL.read_bytes()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(govde)))
            self.end_headers()
            self.wfile.write(govde)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def _medya_gonder(self, vid: str, govde_yolla: bool = True) -> None:
        hedef = self.server.cikti_kl / f"{vid}.mp4"
        if not hedef.is_file():
            self._json_gonder(404, {"hata": "Video dosyası bulunamadı"})
            return
        try:
            boyut = hedef.stat().st_size
        except OSError:
            self._json_gonder(404, {"hata": "Video dosyası okunamadı"})
            return

        aralik_baslik = self.headers.get("Range")
        if aralik_baslik is not None:
            aralik = _aralik_coz(aralik_baslik, boyut)
            if aralik is None:
                try:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{boyut}")
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                return
            bas, son = aralik
            uzunluk = son - bas + 1
            kod = 206
        else:
            bas = 0
            son = max(0, boyut - 1)
            uzunluk = boyut
            kod = 200

        try:
            self.send_response(kod)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            if kod == 206:
                self.send_header("Content-Range", f"bytes {bas}-{son}/{boyut}")
            self.send_header("Content-Length", str(uzunluk))
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return

        if not govde_yolla or uzunluk == 0:
            return

        konum = bas
        kalan = uzunluk
        while kalan > 0:
            oku_boy = min(PARCA_BOYUTU, kalan)
            try:
                with hedef.open("rb") as f:
                    f.seek(konum)
                    parca_veri = f.read(oku_boy)
            except OSError:
                break
            if not parca_veri:
                break
            try:
                self.wfile.write(parca_veri)
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                break
            konum += len(parca_veri)
            kalan -= len(parca_veri)

    def do_HEAD(self) -> None:
        if not self._host_denetle():
            return
        yol = urllib.parse.urlsplit(self.path).path
        if yol.startswith("/medya/") and yol.endswith(".mp4"):
            vid = _video_id_coz(yol[len("/medya/") : -len(".mp4")])
            if vid is None:
                self._json_gonder(404, {"hata": "Video bulunamadı"})
                return
            self._medya_gonder(vid, govde_yolla=False)
            return
        self._json_gonder(404, {"hata": "Bulunamadı"})

    def do_GET(self) -> None:
        if not self._host_denetle():
            return
        yol = urllib.parse.urlsplit(self.path).path

        if yol == "/":
            self._html_gonder()
            return

        if yol == "/api/videolar":
            liste = [
                {"id": vid, "video": (self.server.cikti_kl / f"{vid}.mp4").is_file()}
                for vid in altyazi.videolar()
            ]
            self._json_gonder(200, liste)
            return

        if yol == "/api/is":
            self._json_gonder(200, self.server.is_yonetici.durum())
            return

        if yol.startswith("/api/altyazi/"):
            vid = _video_id_coz(yol[len("/api/altyazi/") :])
            if vid is None:
                self._json_gonder(404, {"hata": "Video bulunamadı"})
                return
            try:
                soz = altyazi.konusma(vid)
                metin_yol = altyazi.METIN_KL / f"{vid}.txt"
                if metin_yol.is_file():
                    renk, satirlar = altyazi.metin_oku(metin_yol.read_text("utf-8"))
                else:
                    renk = altyazi.RENKLER.get(vid, "sari")
                    satirlar = [
                        {"metin": m, "kaydir": 0.0, "yer": altyazi.YER}
                        for m in altyazi.bol([w["k"] for w in soz])
                    ]
                veri, _ = altyazi.seritle(soz, renk, satirlar, _son_saniye(vid))
                veri["goster"] = altyazi.acik_mi(vid)
                self._json_gonder(200, _altyazi_yaniti(vid, renk, satirlar, veri, self.server.cikti_kl))
            except (altyazi.AltyaziHata, parca.ParcaHata) as e:
                self._json_gonder(400, {"hata": str(e)})
            return

        if yol.startswith("/medya/") and yol.endswith(".mp4"):
            vid = _video_id_coz(yol[len("/medya/") : -len(".mp4")])
            if vid is None:
                self._json_gonder(404, {"hata": "Video bulunamadı"})
                return
            self._medya_gonder(vid, govde_yolla=True)
            return

        self._json_gonder(404, {"hata": "Bulunamadı"})

    def do_POST(self) -> None:
        if not self._post_denetle():
            self._govdeyi_bosalt()
            self.close_connection = True
            return
        yol = urllib.parse.urlsplit(self.path).path
        govde = self._govde_oku()
        if govde is None:
            self.close_connection = True
            return

        if yol.startswith("/api/onizle/") or yol.startswith("/api/kaydet/"):
            kaydet = yol.startswith("/api/kaydet/")
            onek = "/api/kaydet/" if kaydet else "/api/onizle/"
            vid = _video_id_coz(yol[len(onek) :])
            if vid is None:
                self._json_gonder(404, {"hata": "Video bulunamadı"})
                return
            try:
                ham = json.loads(govde.decode("utf-8"))
                renk, satirlar = _dogrula_istek_verisi(ham)
                goster = _goster_oku(ham, vid)
                soz = altyazi.konusma(vid)
                veri, _ = altyazi.seritle(soz, renk, satirlar, _son_saniye(vid))
                veri["goster"] = goster
                if kaydet:
                    altyazi.metin_yaz(vid, renk, satirlar, goster)
                    veri = altyazi.kur(vid)
                self._json_gonder(200, _altyazi_yaniti(vid, renk, satirlar, veri, self.server.cikti_kl))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._json_gonder(400, {"hata": "Geçersiz JSON gövdesi"})
            except (altyazi.AltyaziHata, parca.ParcaHata) as e:
                self._json_gonder(400, {"hata": str(e)})
            return

        if yol.startswith("/api/isle/"):
            vid = _video_id_coz(yol[len("/api/isle/") :])
            if vid is None:
                self._json_gonder(404, {"hata": "Video bulunamadı"})
                return
            hedef = self.server.cikti_kl / f"{vid}.mp4"
            if self.server.is_komutu is not None:
                komut = self.server.is_komutu(vid, hedef)
            else:
                komut = [sys.executable, "-X", "utf8", "araclar/parca.py", "altyazi", vid]
                if self.server.ozel_cikti:
                    komut += ["--hedef", str(hedef)]
            try:
                durum = self.server.is_yonetici.baslat(vid, komut, PROJE_KOKU)
            except RuntimeError as e:
                self._json_gonder(409, {"hata": str(e)})
                return
            self._json_gonder(202, durum)
            return

        self._json_gonder(404, {"hata": "Bulunamadı"})


def sunucu_olustur(
    port: int = VARSAYILAN_PORT,
    cikti_kl: Path | None = None,
    is_komutu: Callable[[str, Path], list[str]] | None = None,
) -> AltyaziSunucu:
    if port == 0:
        return AltyaziSunucu(("127.0.0.1", 0), cikti_kl=cikti_kl, is_komutu=is_komutu)
    son_hata: OSError | None = None
    for p in range(port, port + 100):
        try:
            return AltyaziSunucu(("127.0.0.1", p), cikti_kl=cikti_kl, is_komutu=is_komutu)
        except OSError as e:
            son_hata = e
    raise son_hata or OSError("Boş port bulunamadı")


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    ap = argparse.ArgumentParser(description="Yerel altyazı düzenleme sayfası")
    ap.add_argument("--port", type=int, default=VARSAYILAN_PORT)
    ap.add_argument("--ac", action="store_true", help="Tarayıcıda otomatik aç")
    ap.add_argument("--cikti", type=Path, default=None, help="MP4 dosyalarının bulunduğu klasör")
    args = ap.parse_args(argv)

    sunucu = sunucu_olustur(port=args.port, cikti_kl=args.cikti)
    adres = f"http://127.0.0.1:{sunucu.server_port}/"
    print(f"Altyazı sunucusu çalışıyor: {adres}", flush=True)
    if args.ac:
        webbrowser.open(adres)
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        sunucu.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
