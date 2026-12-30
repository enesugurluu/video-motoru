"""Natural Earth ülke sınırlarını src/kit/harita-veri.json dosyasına çevirir.

Yalnız harita verisi yenilenecekse gerekir:
  harita_veri.py <ne_50m_admin_0_countries.geojson>
Kaynak: https://github.com/nvkelso/natural-earth-vector (v5.1.2, kamu malı)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ses_ortak import PROJE_KOKU, utf8_konsol

CIKTI = PROJE_KOKU / "src/kit/harita-veri.json"
# Natural Earth kodu ISO kodundan farklı olanlar.
KOD = {"SDS": "SSD", "PSX": "PSE", "SAH": "ESH", "ALD": "ALA", "KOS": "XKX"}
# Ekrana sığan, günlük dilde kullanılan adlar.
AD = {
    "USA": "ABD", "CHN": "Çin", "TWN": "Tayvan", "ZAF": "Güney Afrika", "CZE": "Çekya", "BLR": "Belarus",
    "CYN": "KKTC", "CYP": "Kıbrıs", "ARE": "BAE", "DOM": "Dominik", "COD": "Kongo DC", "COG": "Kongo",
    "BIH": "Bosna Hersek", "CAF": "Orta Afrika",
}
# Antarktika Mercator'da sonsuza uzar; ikisi yalnız birkaç kayalık.
ATLA = {"ATA", "IOA", "ATC"}
KIRIM = (34.3, 45.3)


def icinde(nokta: tuple[float, float], halka: list[list[float]]) -> bool:
    x, y = nokta
    ic = False
    for (a, b), (c, d) in zip(halka, halka[-1:] + halka[:-1]):
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            ic = not ic
    return ic


def cevir(geo: dict) -> dict[str, dict]:
    """{kod: {ad, p: [çokgen: [halka: [boylam*100, enlem*100, ...]]]}}"""
    ulkeler: dict[str, dict] = {}
    kirim: list | None = None
    for f in geo["features"]:
        oz, g = f["properties"], f["geometry"]
        kod = KOD.get(oz["ADM0_A3"], oz["ADM0_A3"])
        if kod in ATLA:
            continue
        cokgenler = []
        for c in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]:
            halkalar = []
            for h in c:
                n: list[int] = []
                for x, y in ((round(p[0] * 100), round(p[1] * 100)) for p in h):
                    if n[-2:] != [x, y]:
                        n += [x, y]
                if len(n) >= 8:  # kapalı halka en az üç köşe ister
                    halkalar.append(n)
            if not halkalar:
                continue
            # Kaynak Kırım'ı fiilî duruma göre Rusya'ya yazar; Türkiye ve BM Ukrayna toprağı sayar.
            if kod == "RUS" and icinde(KIRIM, c[0]):
                kirim = halkalar
            else:
                cokgenler.append(halkalar)
        if cokgenler:
            ulkeler[kod] = {"ad": AD.get(kod, oz["NAME_TR"]), "p": cokgenler}
    if kirim is None:
        raise ValueError("Kırım çokgeni bulunamadı; kaynak dosya değişmiş olabilir")
    ulkeler["UKR"]["p"].append(kirim)
    return dict(sorted(ulkeler.items()))


def main() -> int:
    utf8_konsol()
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    veri = cevir(json.loads(Path(sys.argv[1]).read_text("utf-8")))
    CIKTI.write_text(json.dumps(veri, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"{len(veri)} ülke, {CIKTI.stat().st_size / 1e6:.2f} MB: {CIKTI}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
