"""Lisans denetimli arşiv görseli aracı.

Komutlar:
  arsiv.py ara "<sorgu>" [--sayi 10]
  arsiv.py al "File:..." --ad X [--tur foto|belge] [--onayla] [--by-sa-kabul]
  arsiv.py ekle <dosya> --ad X --baslik ... --yazar ... --lisans ... --kaynak ... [--tarih ...] [--tur foto|belge] [--by-sa-kabul]
  arsiv.py liste
  arsiv.py denetle [video-id]
  arsiv.py kunye <video-id>
"""

from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ses_ortak import PROJE_KOKU, utf8_konsol

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "kisa-video-arsiv-araci/1.0"
ZAMAN_ASIMI = 30
AZAMI_BAYT = 8 * 1024 * 1024
IZINLI_ALANLAR = frozenset({"commons.wikimedia.org", "upload.wikimedia.org"})
KABUL_MIME = frozenset({"image/jpeg", "image/png", "image/tiff"})
MIME_UZANTI = {"image/jpeg": "jpg", "image/png": "png", "image/tiff": "tiff"}
AD_KURALI = re.compile(r"^[a-z0-9-]+$")
# Nesneyle geçiş kaydı: {ad: 'ArsivBelge', ..., ozellik: {ad: 'patent'}}
_TSX_GECIS = re.compile(r"""['"]Arsiv(?:Foto|Belge)['"][^<>]{0,300}?ozellik:\s*\{\s*ad:\s*['"]([\w-]+)['"]""", re.S)
_TSX_ETIKET = re.compile(r"<(?:ArsivFoto|ArsivBelge|DerinFoto)\b(?:=>|[^\"'>]|\"[^\"]*\"|'[^']*')*>", re.S)
_TSX_AD = re.compile(r"""\bad\s*=\s*(?:"([^"]+)"|'([^']+)'|\{\s*(?:"([^"]+)"|'([^']+)')\s*\})""")


class ArsivHata(Exception):
    """Arşiv aracı hatası."""


def ad_denetle(ad: str) -> str:
    if not isinstance(ad, str) or not AD_KURALI.fullmatch(ad):
        raise ArsivHata(f"Geçersiz ad: '{ad}' (yalnız küçük harf, rakam ve tire)")
    return ad


def _yol_guvenli(taban: Path, hedef: Path) -> Path:
    t, h = taban.resolve(), hedef.resolve()
    if h == t or not h.is_relative_to(t):
        raise ArsivHata(f"Klasör dışına çıkan yol: {hedef}")
    return hedef


def url_denetle(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    alan = (p.hostname or "").lower()
    if p.scheme.lower() != "https" or alan not in IZINLI_ALANLAR or p.username or p.password:
        raise ArsivHata(f"İzin verilmeyen adres: {url}")
    return url


class _GuvenliYonlendirme(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url_denetle(urllib.parse.urljoin(req.full_url, newurl))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def ag_iste(url: str, *, yontem: str = "GET", azami_bayt: int | None = None) -> tuple[bytes, dict[str, str]]:
    """Tek ağ giriş noktası; yalnız izinli HTTPS Wikimedia adreslerine gider."""
    url_denetle(url)
    istek = urllib.request.Request(url, method=yontem, headers={"User-Agent": USER_AGENT})
    acici = urllib.request.build_opener(_GuvenliYonlendirme())
    try:
        with acici.open(istek, timeout=ZAMAN_ASIMI) as yanit:
            url_denetle(yanit.geturl())
            basliklar = {k.lower(): v for k, v in yanit.headers.items()}
            if yontem == "HEAD":
                return b"", basliklar
            if azami_bayt is not None:
                uz = basliklar.get("content-length")
                if uz and uz.isdigit() and int(uz) > azami_bayt:
                    raise ArsivHata(f"Dosya çok büyük ({int(uz) / 1048576:.1f} MB, sınır {azami_bayt // 1048576} MB)")
                parcalar: list[bytes] = []
                toplam = 0
                while True:
                    parca = yanit.read(65536)
                    if not parca:
                        break
                    toplam += len(parca)
                    if toplam > azami_bayt:
                        raise ArsivHata(f"Dosya indirme sınırını aşıyor (en çok {azami_bayt // 1048576} MB)")
                    parcalar.append(parca)
                return b"".join(parcalar), basliklar
            return yanit.read(), basliklar
    except ArsivHata:
        raise
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise ArsivHata("Wikimedia çok fazla istek geldiğini söylüyor; birkaç dakika sonra yeniden dene") from None
        raise ArsivHata(f"Ağ hatası (HTTP {e.code}): {url}") from None
    except urllib.error.URLError as e:
        sebep = str(e.reason).replace("\n", " ").strip()
        raise ArsivHata(f"Bağlantı hatası: {sebep}") from None
    except (TimeoutError, OSError) as e:
        sebep = str(e).replace("\n", " ").strip()
        raise ArsivHata(f"Ağ zaman aşımı veya okuma hatası: {sebep}") from None


def metin_temizle(deger: str | None, sinir: int = 120) -> str:
    if not deger:
        return ""
    temiz = re.sub(r"<[^>]+>", " ", str(deger))
    temiz = re.sub(r"\s+", " ", html.unescape(temiz)).strip()
    # Commons'ın gizli Wikidata kalıntıları: "1905 date QS:P571,+1905-..." ve yinelenen "Unknown author".
    temiz = re.sub(r"\s*\b(?:date\s+)?QS:P\S*", "", temiz).strip()
    temiz = re.sub(r"(?i)^(?:unknown author\s*)+$", "Yazarı bilinmiyor", temiz)
    if len(temiz) > sinir:
        temiz = temiz[: sinir - 1].rstrip() + "…"
    return temiz


def lisans_denetle(kisa_ad: str, by_sa_kabul: bool = False) -> tuple[bool, bool, str]:
    """(kabul, atif_gerekir_mi, neden) döner."""
    ham = (kisa_ad or "").strip()
    if not ham:
        return False, False, "lisans boş"
    norm = re.sub(r"[\W_]+", " ", ham.lower()).strip()  # "NC," ve "(ND)" de ayrı sözcük olsun
    # CC 4.0'ın tam adları ("Attribution-ShareAlike", "NoDerivatives", "NonCommercial") kısa koda çevrilir;
    # yoksa "attribution sharealike" düz BY sanılır.
    norm = re.sub(r"\bshare ?alike\b", "sa", norm)
    norm = re.sub(r"\bno ?deriv(?:s|atives?|ative works)?\b", "nd", norm)
    norm = re.sub(r"\bnon ?commercial\b", "nc", norm)
    parcalar = norm.split()
    if not parcalar:
        return False, False, f"bilinmeyen lisans: {ham}"
    kume = set(parcalar)

    # Ret kuralları kamu malı kuralından önce: "CC BY-SA 4.0 / public domain" kamu malı sayılmasın.
    if "nc" in kume:
        return False, False, "ticari kullanım yasak (NC)"
    if "nd" in kume:
        return False, False, "değiştirme yasak (ND)"
    if "gfdl" in kume or "gnu free documentation" in norm:
        return False, False, "GFDL desteklenmiyor"
    if "sa" in kume and ("by" in kume or "attribution" in kume):
        if by_sa_kabul:
            return True, True, "CC BY-SA (onaylı)"
        return False, True, "BY-SA paylaşım koşulu (--by-sa-kabul gerekir)"

    if (
        "public domain" in norm
        or "no restrictions" in norm
        or "no known copyright restrictions" in norm
        or "kamu malı" in norm
        or "kamu mali" in norm
        or "cc0" in kume
        or "cc zero" in norm
        or "creative commons zero" in norm
        or parcalar[0] in ("pd", "pdm")
    ):
        return True, False, "kamu malı / CC0"

    if ("cc" in kume and "by" in kume) or parcalar[0] == "attribution":
        return True, True, "atıf gerekli"

    return False, False, f"bilinmeyen lisans: {ham}"


ISLENMIS_EN = 1600


def isle(im: Image.Image, tur: str) -> Image.Image:
    """Görseli en çok ISLENMIS_EN genişlikte 'L' kipinde işler (foto: yarım ton, belge: temiz zemin)."""
    if tur not in ("foto", "belge"):
        raise ArsivHata(f"Geçersiz tür: '{tur}' (foto veya belge olmalı)")

    gri = ImageOps.exif_transpose(im).convert("L")
    if gri.width < 500:
        raise ArsivHata(f"Görsel çok dar ({gri.width} px, en az 500 px olmalı)")
    # Küçük fotoğraf noktalamadan önce büyütülür; yoksa iri noktalar tabela ve yüz gibi ayrıntıları yutar.
    oran = min(ISLENMIS_EN / gri.width, 2.0 if tur == "foto" else 1.0)
    if oran != 1.0:
        gri = gri.resize((round(gri.width * oran), max(1, round(gri.height * oran))), Image.Resampling.LANCZOS)

    arr = np.asarray(gri, dtype=np.float32)
    alt, ust = np.percentile(arr, [1, 99])
    if ust > alt + 1e-3:
        arr = np.clip((arr - alt) * (255.0 / (ust - alt)), 0.0, 255.0)

    if tur == "belge":
        yaricap = max(10.0, gri.width / 12.0)
        zemin_im = Image.fromarray(np.round(arr).astype(np.uint8), mode="L").filter(
            ImageFilter.GaussianBlur(radius=yaricap)
        )
        zemin = np.maximum(np.asarray(zemin_im, dtype=np.float32), 32.0)
        duz = np.clip((arr / zemin) * 245.0, 0.0, 255.0)
        sonuc = np.clip((duz - 140.0) * 1.15 + 140.0, 0.0, 255.0)
        return Image.fromarray(np.round(sonuc).astype(np.uint8), mode="L")

    # foto: 45 derece yumuşak yarım ton (2x aşırı örnekleme) + %40 düz gri
    h, w = arr.shape
    h2, w2 = h * 2, w * 2
    arr2 = (
        np.asarray(
            Image.fromarray(np.round(arr).astype(np.uint8), mode="L").resize((w2, h2), Image.Resampling.BILINEAR),
            dtype=np.float32,
        )
        / 255.0
    )
    hucre2 = np.float32(14.0)
    k = np.float32(math.sqrt(0.5))
    y = np.arange(h2, dtype=np.float32)[:, None]
    x = np.arange(w2, dtype=np.float32)[None, :]
    u = (x * k + y * k) / hucre2
    v = (-x * k + y * k) / hucre2
    du = u - np.floor(u) - np.float32(0.5)
    dv = v - np.floor(v) - np.float32(0.5)
    dist = np.sqrt(du * du + dv * dv)
    yaricap_nokta = np.float32(0.6) * np.sqrt(np.clip(1.0 - arr2, 0.0, 1.0))
    nokta = np.clip((dist - yaricap_nokta) / np.float32(0.07) + np.float32(0.5), 0.0, 1.0)
    yarim_ton = nokta.reshape(h, 2, w, 2).mean(axis=(1, 3)) * np.float32(255.0)
    # Tabela, yüz gibi ince ayrıntının olduğu yerde nokta zayıflar, düz alanda güçlü kalır.
    def _bulanik(d: np.ndarray, r: float) -> np.ndarray:
        im8 = Image.fromarray(np.clip(np.round(d), 0, 255).astype(np.uint8), mode="L")
        return np.asarray(im8.filter(ImageFilter.GaussianBlur(radius=r)), dtype=np.float32)

    ayrinti = _bulanik(np.abs(arr - _bulanik(arr, 6)), 8)
    guc = np.float32(0.6) - np.float32(0.45) * np.clip((ayrinti - 8.0) / 16.0, 0.0, 1.0)
    sonuc = np.clip(guc * yarim_ton + (1.0 - guc) * arr, 0.0, 255.0)
    return Image.fromarray(np.round(sonuc).astype(np.uint8), mode="L")


def _kayit_yolu(kok: Path) -> Path:
    return kok / "public/arsiv/arsiv.json"


def kayit_oku(kok: Path = PROJE_KOKU) -> dict[str, dict]:
    yol = _kayit_yolu(kok)
    if not yol.is_file():
        return {}
    try:
        veri = json.loads(yol.read_text("utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ArsivHata(f"arsiv.json okunamadı: {e}") from None
    if not isinstance(veri, dict):
        raise ArsivHata("arsiv.json nesne (dict) olmalı")
    return veri


def kayit_yaz(kayitlar: dict[str, dict], kok: Path = PROJE_KOKU) -> Path:
    yol = _kayit_yolu(kok)
    yol.parent.mkdir(parents=True, exist_ok=True)
    metin = json.dumps(kayitlar, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    fd, gecici_ad = tempfile.mkstemp(dir=yol.parent, prefix=".arsiv-", suffix=".tmp")
    gecici = Path(gecici_ad)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(metin)
        os.replace(gecici, yol)
    except Exception:
        gecici.unlink(missing_ok=True)
        raise
    return yol


def _ext_deger(ext: dict, anahtar: str) -> str:
    alan = ext.get(anahtar)
    deger = alan.get("value", "") if isinstance(alan, dict) else (alan or "")
    return metin_temizle(deger)


def _commons_sorgu(parametreler: dict[str, str]) -> dict:
    sorgu = urllib.parse.urlencode({**parametreler, "format": "json", "formatversion": "2"})
    for deneme in range(3):
        ham, _ = ag_iste(f"{COMMONS_API}?{sorgu}")
        try:
            veri = json.loads(ham.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ArsivHata(f"Commons JSON çözümlenemedi: {e}") from None
        # Hata 200 koduyla gelir; yakalanmazsa "sonuç yok" gibi görünür.
        hata = veri.get("error")
        if not hata:
            return veri
        if "busy" not in hata.get("code", "") or deneme == 2:
            raise ArsivHata(f"Commons hatası: {hata.get('info') or hata.get('code')}")
        time.sleep(5 * (deneme + 1))
    raise ArsivHata("Commons yanıt vermedi")


def _kunye_olustur(yazar: str, lisans: str, kaynak: str) -> str:
    ad = yazar or "Bilinmiyor"
    if "wikimedia.org" in kaynak.lower():
        return f"{ad} / Wikimedia Commons, {lisans}"
    return f"{ad}, {lisans}"


def _jpg_yap(ham_bayt: bytes, tur: str) -> tuple[Image.Image, bytes]:
    try:
        with Image.open(io.BytesIO(ham_bayt)) as acik:
            islenmis = isle(acik, tur)
    except ArsivHata:
        raise
    except Exception as e:
        raise ArsivHata(f"Görsel açılamadı: {e}") from None
    tampon = io.BytesIO()
    islenmis.save(tampon, format="JPEG", quality=88)
    return islenmis, tampon.getvalue()


def yenile(ad: str, kok: Path = PROJE_KOKU) -> dict:
    """Kayıtlı görseli ham dosyasından yeniden işler; ağa çıkmaz, künye bilgisi değişmez."""
    ad_denetle(ad)
    kayitlar = kayit_oku(kok)
    if ad not in kayitlar:
        raise ArsivHata(f"'{ad}' kayıtlı değil")
    hamlar = sorted((kok / "arsiv/ham").glob(f"{ad}.*"))
    if len(hamlar) != 1:
        raise ArsivHata(f"'{ad}' için tek bir ham dosya bekleniyordu, {len(hamlar)} bulundu")
    kayit = kayitlar[ad]
    islenmis, jpg_bayt = _jpg_yap(hamlar[0].read_bytes(), kayit["tur"])
    klasor = kok / "public/arsiv"
    klasor.mkdir(parents=True, exist_ok=True)
    _yol_guvenli(klasor, klasor / f"{ad}.jpg").write_bytes(jpg_bayt)
    kayit.update(en=islenmis.width, boy=islenmis.height, sha256=hashlib.sha256(jpg_bayt).hexdigest())
    kayit_yaz(kayitlar, kok)
    return kayit


def _kaydet(
    *,
    ad: str,
    tur: str,
    ham_bayt: bytes,
    uzanti: str,
    baslik: str,
    yazar: str,
    tarih: str,
    lisans: str,
    lisans_url: str,
    kaynak: str,
    atif: bool,
    kok: Path,
) -> dict:
    kayitlar = kayit_oku(kok)
    if ad in kayitlar:
        raise ArsivHata(f"'{ad}' zaten kayıtlı, üzerine yazılmaz")

    islenmis, jpg_bayt = _jpg_yap(ham_bayt, tur)
    ozet = hashlib.sha256(jpg_bayt).hexdigest()

    ham_klasor = kok / "arsiv/ham"
    cikti_klasor = kok / "public/arsiv"
    ham_klasor.mkdir(parents=True, exist_ok=True)
    cikti_klasor.mkdir(parents=True, exist_ok=True)

    ham_yol = _yol_guvenli(ham_klasor, ham_klasor / f"{ad}.{uzanti}")
    cikti_yol = _yol_guvenli(cikti_klasor, cikti_klasor / f"{ad}.jpg")
    ham_yol.write_bytes(ham_bayt)
    cikti_yol.write_bytes(jpg_bayt)

    kayit = {
        "dosya": f"arsiv/{ad}.jpg",
        "tur": tur,
        "en": islenmis.width,
        "boy": islenmis.height,
        "baslik": baslik,
        "yazar": yazar,
        "tarih": tarih,
        "lisans": lisans,
        "lisansUrl": lisans_url,
        "kaynak": kaynak,
        "atif": atif,
        "kunye": _kunye_olustur(yazar, lisans, kaynak),
        "sha256": ozet,
    }
    kayitlar[ad] = kayit
    kayit_yaz(kayitlar, kok)
    return kayit


def ara(sorgu: str, sayi: int = 10) -> list[dict]:
    if sayi < 1:
        raise ArsivHata("Sonuç sayısı en az 1 olmalı")
    veri = _commons_sorgu(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": sorgu,
            "gsrnamespace": "6",
            "gsrlimit": str(sayi),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": "1600",
        }
    )
    sayfalar = sorted(veri.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
    sonuclar: list[dict] = []
    for s in sayfalar:
        ii = (s.get("imageinfo") or [{}])[0]
        ext = ii.get("extmetadata") or {}
        mime = ii.get("mime", "")
        lisans = _ext_deger(ext, "LicenseShortName")
        if mime not in KABUL_MIME:
            kabul, atif, neden = False, False, f"desteklenmeyen biçim: {mime or 'bilinmiyor'}"
        else:
            kabul, atif, neden = lisans_denetle(lisans)
        sonuclar.append(
            {
                "dosya": s.get("title", ""),
                "en": ii.get("width", 0),
                "boy": ii.get("height", 0),
                "yazar": _ext_deger(ext, "Artist") or "bilinmiyor",
                "tarih": _ext_deger(ext, "DateTimeOriginal"),
                "lisans": lisans or "(boş)",
                "kabul": kabul,
                "atif": atif,
                "neden": neden,
                "kisit": _ext_deger(ext, "Restrictions"),
            }
        )
    return sonuclar


def al(
    dosya_adi: str,
    *,
    ad: str,
    tur: str = "foto",
    onayla: bool = False,
    by_sa_kabul: bool = False,
    kok: Path = PROJE_KOKU,
) -> dict | None:
    ad_denetle(ad)
    if tur not in ("foto", "belge"):
        raise ArsivHata(f"Geçersiz tür: '{tur}' (foto veya belge olmalı)")
    if ad in kayit_oku(kok):
        raise ArsivHata(f"'{ad}' zaten kayıtlı, üzerine yazılmaz")

    baslik_sorgu = dosya_adi if dosya_adi.startswith("File:") else f"File:{dosya_adi}"
    veri = _commons_sorgu(
        {
            "action": "query",
            "titles": baslik_sorgu,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": "1600",
        }
    )
    sayfalar = veri.get("query", {}).get("pages", [])
    if not sayfalar or sayfalar[0].get("missing") or not sayfalar[0].get("imageinfo"):
        raise ArsivHata(f"Wikimedia Commons'ta bulunamadı: {baslik_sorgu}")

    sayfa = sayfalar[0]
    ii = sayfa["imageinfo"][0]
    mime = ii.get("mime", "")
    if mime not in KABUL_MIME:
        raise ArsivHata(f"Desteklenmeyen biçim: {mime or 'bilinmiyor'}")

    ext = ii.get("extmetadata") or {}
    lisans = _ext_deger(ext, "LicenseShortName")
    kabul, atif, neden = lisans_denetle(lisans, by_sa_kabul=by_sa_kabul)
    if not kabul:
        raise ArsivHata(f"Lisans reddedildi ({lisans or 'boş'}): {neden}")

    yazar = _ext_deger(ext, "Artist") or "bilinmiyor"
    if atif and yazar.lower() == "bilinmiyor":
        raise ArsivHata("Atıf gereken görselde yazar bilgisi eksik")

    baslik = _ext_deger(ext, "ObjectName") or _ext_deger(ext, "ImageDescription") or sayfa.get("title", baslik_sorgu)
    tarih = _ext_deger(ext, "DateTimeOriginal")
    lisans_url = _ext_deger(ext, "LicenseUrl")
    kisit = _ext_deger(ext, "Restrictions")
    kaynak = ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(sayfa.get('title', baslik_sorgu))}"

    genislik = int(ii.get("width") or 0)
    indirme_url = ii.get("thumburl") if (genislik > 1600 and ii.get("thumburl")) else (ii.get("url") or ii.get("thumburl") or "")
    url_denetle(indirme_url)

    _, basliklar = ag_iste(indirme_url, yontem="HEAD")
    uz_metin = basliklar.get("content-length")
    boyut_bayt = int(uz_metin) if (uz_metin and uz_metin.isdigit()) else None
    if boyut_bayt is None and indirme_url == ii.get("url") and isinstance(ii.get("size"), int):
        boyut_bayt = ii["size"]
    boyut_yazi = f"{boyut_bayt / 1024:.1f} KB" if boyut_bayt is not None else "bilinmiyor"

    print(f"Dosya:   {sayfa.get('title', baslik_sorgu)}")
    print(f"Kaynak:  {kaynak}")
    print(f"Boyut:   {boyut_yazi}")
    print(f"Lisans:  {lisans} ({neden})")
    if kisit:
        print(f"UYARI:   Kısıtlama notu: {kisit}")

    if not onayla:
        print("İndirmek için --onayla ekle")
        return None

    if boyut_bayt is not None and boyut_bayt > AZAMI_BAYT:
        raise ArsivHata(f"Dosya çok büyük ({boyut_bayt / 1048576:.1f} MB, sınır {AZAMI_BAYT // 1048576} MB)")

    ham_bayt, _ = ag_iste(indirme_url, yontem="GET", azami_bayt=AZAMI_BAYT)
    return _kaydet(
        ad=ad,
        tur=tur,
        ham_bayt=ham_bayt,
        uzanti=MIME_UZANTI[mime],
        baslik=baslik,
        yazar=yazar,
        tarih=tarih,
        lisans=lisans,
        lisans_url=lisans_url,
        kaynak=kaynak,
        atif=atif,
        kok=kok,
    )


def ekle(
    dosya: str | Path,
    *,
    ad: str,
    baslik: str,
    yazar: str,
    lisans: str,
    kaynak: str,
    tarih: str = "",
    tur: str = "foto",
    by_sa_kabul: bool = False,
    kok: Path = PROJE_KOKU,
) -> dict:
    ad_denetle(ad)
    if tur not in ("foto", "belge"):
        raise ArsivHata(f"Geçersiz tür: '{tur}' (foto veya belge olmalı)")
    if ad in kayit_oku(kok):
        raise ArsivHata(f"'{ad}' zaten kayıtlı, üzerine yazılmaz")

    kabul, atif, neden = lisans_denetle(lisans, by_sa_kabul=by_sa_kabul)
    if not kabul:
        raise ArsivHata(f"Lisans reddedildi ({lisans or 'boş'}): {neden}")

    yazar_temiz = metin_temizle(yazar)
    if atif and yazar_temiz.lower() in ("", "bilinmiyor", "unknown"):
        raise ArsivHata("Atıf gereken lisansta yazar 'bilinmiyor' olamaz")

    yol = Path(dosya)
    if not yol.is_file():
        raise ArsivHata(f"Dosya bulunamadı: {yol}")

    uz = yol.suffix.lower().lstrip(".")
    if uz not in ("jpg", "jpeg", "png", "tif", "tiff"):
        raise ArsivHata(f"Desteklenmeyen uzantı: .{uz or '(yok)'} (jpg, png, tiff olmalı)")
    uzanti = "jpg" if uz == "jpeg" else ("tiff" if uz == "tif" else uz)

    return _kaydet(
        ad=ad,
        tur=tur,
        ham_bayt=yol.read_bytes(),
        uzanti=uzanti,
        baslik=metin_temizle(baslik),
        yazar=yazar_temiz or "bilinmiyor",
        tarih=metin_temizle(tarih),
        lisans=metin_temizle(lisans),
        lisans_url="",
        kaynak=metin_temizle(kaynak, sinir=240),
        atif=atif,
        kok=kok,
    )


def kullanilan_adlar(vid: str, kok: Path = PROJE_KOKU) -> list[str]:
    """Bir videonun .tsx dosyalarında ve .sahne.json dosyasında geçen arşiv görseli adları."""
    adlar: list[str] = []
    goruldu: set[str] = set()

    def ekle_ad(x: str) -> None:
        if x not in goruldu:
            goruldu.add(x)
            adlar.append(x)

    video_klasor = kok / "src/videolar" / vid
    if video_klasor.is_dir():
        for tsx in sorted(video_klasor.rglob("*.tsx")):
            metin = tsx.read_text("utf-8")
            for etiket in _TSX_ETIKET.findall(metin):
                m = _TSX_AD.search(etiket)
                if m:
                    ekle_ad(next(g for g in m.groups() if g is not None))
            for x in _TSX_GECIS.findall(metin):
                ekle_ad(x)

    sahne_yol = kok / f"senaryolar/{vid}.sahne.json"
    if sahne_yol.is_file():
        veri = json.loads(sahne_yol.read_text("utf-8"))
        for sahne in veri.get("sahneler", []):
            for nesne in [*sahne.get("nesneler", []), sahne.get("gecis")]:
                if nesne and nesne.get("ad") in ("ArsivFoto", "ArsivBelge", "DerinFoto"):
                    oz = nesne.get("ozellik") or {}
                    if isinstance(oz.get("ad"), str) and oz["ad"]:
                        ekle_ad(oz["ad"])

    return adlar


def sorunlar(vid: str | None = None, kok: Path = PROJE_KOKU) -> tuple[list[str], list[str]]:
    """(hatalar, uyarilar) döner. parca.py tarafından da çağrılır."""
    hatalar: list[str] = []
    uyarilar: list[str] = []
    kayitlar = kayit_oku(kok)
    arsiv_kok = kok / "public/arsiv"

    for ad, k in kayitlar.items():
        if not AD_KURALI.fullmatch(ad):
            hatalar.append(f"geçersiz kayıt adı: {ad}")
            continue
        dosya = k.get("dosya", "")
        hedef = kok / "public" / dosya
        try:
            _yol_guvenli(arsiv_kok, hedef)
        except ArsivHata:
            hatalar.append(f"'{ad}' dosya yolu klasör dışına çıkıyor: {dosya}")
            continue
        if not hedef.is_file():
            hatalar.append(f"'{ad}' dosyası eksik: public/{dosya}")
            continue
        ozet = hashlib.sha256(hedef.read_bytes()).hexdigest()
        if ozet != k.get("sha256"):
            hatalar.append(f"'{ad}' sha256 uyuşmuyor: public/{dosya}")

    if vid is not None:
        kullanilan = kullanilan_adlar(vid, kok)
        atiflilar: list[tuple[str, str]] = []
        for ad in kullanilan:
            if ad not in kayitlar:
                hatalar.append(f"'{ad}' arsiv.json içinde kayıtlı değil (video: {vid})")
            elif kayitlar[ad].get("atif"):
                atiflilar.append((ad, kayitlar[ad].get("yazar", "")))

        if atiflilar:
            metin_yol = kok / "yayin/metinler.json"
            metinler = json.loads(metin_yol.read_text("utf-8")) if metin_yol.is_file() else {}
            if vid not in metinler:
                uyarilar.append(f"yayin/metinler.json içinde '{vid}' yok; atıf denetlenemedi")
            else:
                vm = metinler[vid]
                for ad, yazar in atiflilar:
                    y_kucuk = yazar.casefold()
                    eksik = [alan for alan in ("yt_aciklama", "ig") if not y_kucuk or y_kucuk not in str(vm.get(alan) or "").casefold()]
                    if eksik:
                        uyarilar.append(f"'{ad}' yazar adı ({yazar}) {vid} metinlerinde yok: {', '.join(eksik)}")

    return hatalar, uyarilar


def kunye(vid: str, kok: Path = PROJE_KOKU) -> str:
    kayitlar = kayit_oku(kok)
    adlar = kullanilan_adlar(vid, kok)
    eksik = [ad for ad in adlar if ad not in kayitlar]
    if eksik:
        raise ArsivHata(f"Kayıtta olmayan görseller: {', '.join(eksik)}")
    if not adlar:
        return ""
    return "Görseller: " + "; ".join(kayitlar[ad]["kunye"] for ad in adlar)


def liste_metni(kok: Path = PROJE_KOKU) -> str:
    kayitlar = kayit_oku(kok)
    if not kayitlar:
        return "Kayıtlı arşiv görseli yok."
    satirlar = [f"{'AD':<22} {'TÜR':<6} {'BOYUT':<11} {'LİSANS':<16} {'ATIF':<5} YAZAR"]
    satirlar.append("-" * 78)
    for ad, k in sorted(kayitlar.items()):
        boyut = f"{k.get('en', 0)}x{k.get('boy', 0)}"
        atif = "evet" if k.get("atif") else "hayır"
        satirlar.append(
            f"{ad:<22} {k.get('tur', ''):<6} {boyut:<11} {str(k.get('lisans', ''))[:16]:<16} {atif:<5} {k.get('yazar', '')}"
        )
    return "\n".join(satirlar)


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    ap = argparse.ArgumentParser(description="Lisans denetimli arşiv görseli aracı")
    alt = ap.add_subparsers(dest="komut", required=True)

    p_ara = alt.add_parser("ara", help="Wikimedia Commons'ta görsel arar")
    p_ara.add_argument("sorgu")
    p_ara.add_argument("--sayi", type=int, default=10)

    p_al = alt.add_parser("al", help="Wikimedia Commons'tan görsel indirir")
    p_al.add_argument("dosya")
    p_al.add_argument("--ad", required=True)
    p_al.add_argument("--tur", choices=("foto", "belge"), default="foto")
    p_al.add_argument("--onayla", action="store_true")
    p_al.add_argument("--by-sa-kabul", action="store_true")

    p_ekle = alt.add_parser("ekle", help="Yerel görsel ekler")
    p_ekle.add_argument("dosya")
    p_ekle.add_argument("--ad", required=True)
    p_ekle.add_argument("--baslik", required=True)
    p_ekle.add_argument("--yazar", required=True)
    p_ekle.add_argument("--lisans", required=True)
    p_ekle.add_argument("--kaynak", required=True)
    p_ekle.add_argument("--tarih", default="")
    p_ekle.add_argument("--tur", choices=("foto", "belge"), default="foto")
    p_ekle.add_argument("--by-sa-kabul", action="store_true")

    p_yenile = alt.add_parser("yenile", help="Görseli ham dosyasından yeniden işler (indirmez)")
    p_yenile.add_argument("ad")

    alt.add_parser("liste", help="Kayıtlı görselleri listeler")

    p_denetle = alt.add_parser("denetle", help="Kayıtları ve video kullanımlarını denetler")
    p_denetle.add_argument("id", nargs="?")

    p_kunye = alt.add_parser("kunye", help="Video açıklaması için künye satırını yazar")
    p_kunye.add_argument("id")

    a = ap.parse_args(argv)
    try:
        if a.komut == "ara":
            sonuclar = ara(a.sorgu, a.sayi)
            if not sonuclar:
                print("Sonuç bulunamadı.")
            for s in sonuclar:
                durum = "KABUL" if s["kabul"] else "RET"
                print(
                    f"[{durum}] {s['dosya']} | {s['en']}x{s['boy']} | {s['yazar']} | "
                    f"{s['tarih'] or '-'} | {s['lisans']} ({s['neden']})"
                )
                if s["kisit"]:
                    print(f"  UYARI: kısıtlama: {s['kisit']}")
        elif a.komut == "al":
            kayit = al(a.dosya, ad=a.ad, tur=a.tur, onayla=a.onayla, by_sa_kabul=a.by_sa_kabul)
            if kayit is not None:
                print(f"Kaydedildi: public/{kayit['dosya']} ({kayit['en']}x{kayit['boy']})")
        elif a.komut == "ekle":
            kayit = ekle(
                a.dosya,
                ad=a.ad,
                baslik=a.baslik,
                yazar=a.yazar,
                lisans=a.lisans,
                kaynak=a.kaynak,
                tarih=a.tarih,
                tur=a.tur,
                by_sa_kabul=a.by_sa_kabul,
            )
            print(f"Kaydedildi: public/{kayit['dosya']} ({kayit['en']}x{kayit['boy']})")
        elif a.komut == "yenile":
            kayit = yenile(a.ad)
            print(f"Yenilendi: public/{kayit['dosya']} ({kayit['en']}x{kayit['boy']})")
        elif a.komut == "liste":
            print(liste_metni())
        elif a.komut == "denetle":
            hatalar, uyarilar = sorunlar(a.id)
            for u in uyarilar:
                print(f"UYARI: {u}")
            for h in hatalar:
                print(f"HATA: {h}", file=sys.stderr)
            if hatalar:
                return 1
            print("Denetim temiz." if not uyarilar else f"Denetim bitti ({len(uyarilar)} uyarı).")
        elif a.komut == "kunye":
            metin = kunye(a.id)
            print(metin or "Bu videoda arşiv görseli kullanılmıyor.")
        return 0
    except ArsivHata as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
