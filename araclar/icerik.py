"""Video içeriklerini motordan ayrı bir klasörde tutar (Windows).

Komutlar:
  icerik.py bagla [klasör]   İçerik klasörlerini oraya taşır ve motora bağlar. Klasör ilk seferde gerekir; sonra tekrar
                             çalıştırılırsa yeni videoları da taşır.
  icerik.py yeni <ad>        Örnek videodan yeni video klasörü açar (içerik klasörü bağlıysa orada)
  icerik.py durum            Bağlantıları listeler

Motordaki yerler dizin bağlantısı (junction) olur: araçlar ve kod eski yolları kullanmaya devam eder, dosyalar içerik klasöründedir.
Bağlantıyı silmek içeriği silmez.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ses_ortak import PROJE_KOKU, utf8_konsol

# motordaki yer -> içerik klasöründeki yer
YERLER = {
    "cikti": "cikti",
    "seslendirme": "seslendirme",
    "altyazi": "altyazi",
    "senaryolar": "senaryolar",
    "yayin": "yayin",
    "arsiv": "arsiv",
    "public/arsiv": "arsiv/islenmis",
    "public/ses/miks": "ses/miks",
    "public/ses/muzik": "ses/muzik",
    "public/ses/kutuphane": "ses/kutuphane",
}
# İçerikteki her alt klasör motorda ayrı bağlanır: videolar/<ad> ve videoların ortak kodu kod/<ad>.
COKLU = {"src/videolar": "videolar", "src": "kod"}
MOTORUN = {"src/videolar/ornek", "src/videolar", "src/kit"}


class IcerikHata(Exception):
    """İçerik klasörü hatası."""


def _hedef(yol: Path) -> Path | None:
    """Dizin bağlantısının gösterdiği yer; bağlantı değilse None."""
    return Path(os.readlink(yol).removeprefix("\\\\?\\")) if os.path.isjunction(yol) else None


def icerik_koku(kok: Path = PROJE_KOKU) -> Path | None:
    h = _hedef(kok / "cikti")
    return h.parent if h else None


def _ciftler(kok: Path, icerik: Path) -> list[tuple[Path, Path]]:
    s = [(kok / m, icerik / i) for m, i in YERLER.items()]
    videolar = {p.name for kl in (kok / "src/videolar", icerik / "videolar") if kl.is_dir() for p in kl.iterdir() if p.is_dir()}
    kodlar = {p.name for p in (icerik / "kod").iterdir() if p.is_dir()} if (icerik / "kod").is_dir() else set()
    for m, adlar in (("src/videolar", videolar), ("src", kodlar)):
        for ad in sorted(adlar):
            if f"{m}/{ad}" not in MOTORUN:
                s.append((kok / m / ad, icerik / COKLU[m] / ad))
    return s


def bagla(icerik: Path, kok: Path = PROJE_KOKU) -> list[str]:
    """Taşınan ve bağlanan yerleri döndürür. Çakışma varsa hiçbir şeye dokunmadan hata verir."""
    kok, icerik = kok.resolve(), icerik.resolve()
    if icerik == kok or icerik.is_relative_to(kok) or kok.is_relative_to(icerik):
        raise IcerikHata("içerik klasörü motorun dışında olmalı")
    ciftler = _ciftler(kok, icerik)
    sorun = []
    for yer, hedef in ciftler:
        h = _hedef(yer)
        if h is not None and h != hedef:
            sorun.append(f"{yer} başka yere bağlı: {h}")
        elif h is None and yer.exists():
            if not yer.is_dir():
                sorun.append(f"{yer} klasör değil")
            elif hedef.is_dir():
                sorun += [f"iki yerde de var: {yer / p.name}" for p in yer.iterdir() if (hedef / p.name).exists()]
    if sorun:
        raise IcerikHata("Hiçbir şey taşınmadı:\n  " + "\n  ".join(sorun))

    import _winapi

    yapilan = []
    for yer, hedef in ciftler:
        if _hedef(yer) is not None:
            hedef.mkdir(parents=True, exist_ok=True)
            continue
        hedef.mkdir(parents=True, exist_ok=True)
        n = 0
        if yer.exists():
            for p in list(yer.iterdir()):
                shutil.move(p, hedef / p.name)
                n += 1
            yer.rmdir()  # yalnız boşsa silinir
        yer.parent.mkdir(parents=True, exist_ok=True)
        _winapi.CreateJunction(str(hedef), str(yer))
        yapilan.append(f"{yer.relative_to(kok).as_posix()} -> {hedef} ({n} öğe taşındı)")
    return yapilan


def yeni(ad: str, kok: Path = PROJE_KOKU) -> Path:
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", ad):
        raise IcerikHata("ad küçük İngilizce harf, rakam ve tire olmalı (ör. lunapark)")
    icerik = icerik_koku(kok)
    yer = kok / "src/videolar" / ad
    if yer.exists() or (icerik and (icerik / "videolar" / ad).exists()):
        raise IcerikHata(f"bu adda video var: {ad}")
    shutil.copytree(kok / "src/videolar/ornek", yer)
    if icerik:
        bagla(icerik, kok)
    return yer


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    ap = argparse.ArgumentParser(description="İçerik klasörü aracı")
    alt = ap.add_subparsers(dest="komut", required=True)
    alt.add_parser("bagla").add_argument("klasor", nargs="?", type=Path)
    alt.add_parser("yeni").add_argument("ad")
    alt.add_parser("durum")
    a = ap.parse_args(argv)
    try:
        icerik = icerik_koku()
        if a.komut == "bagla":
            hedef = a.klasor or icerik
            if hedef is None:
                raise IcerikHata("ilk seferde klasör ver: icerik.py bagla D:\\Videolarim")
            for x in bagla(hedef) or ["Her şey zaten bağlı."]:
                print(x)
        elif a.komut == "yeni":
            print(f"Açıldı: {os.path.realpath(yeni(a.ad))}")
        elif icerik is None:
            print("İçerik motor klasöründe duruyor. Ayırmak için: icerik.py bagla <klasör>")
        else:
            print(f"İçerik klasörü: {icerik}")
            for yer, _ in _ciftler(PROJE_KOKU, icerik):
                h = _hedef(yer)
                durum = "BAĞLI DEĞİL" if h is None else "" if h.is_dir() else "HEDEF YOK"
                print(f"  {yer.relative_to(PROJE_KOKU).as_posix()} {durum}".rstrip())
        return 0
    except (IcerikHata, OSError) as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
