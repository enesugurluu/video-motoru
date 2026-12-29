"""Videoya gömülen altyazının metni ve zamanlaması.

Düzeltilecek tek yer altyazi/<id>.txt dosyasıdır: her satır ekranda bir şerittir. Zamanlar konuşmadan gelir.

Komutlar:
  altyazi.py kur <id|hepsi>             Metin dosyası yoksa oluşturur; video verisini ve .srt dosyasını üretir
  altyazi.py denetle <id|hepsi>         Uzun ya da çok kısa görünen satırları listeler
  altyazi.py goster <id|hepsi> evet|hayir  Altyazıyı videoda açar ya da kapatır (kapalıyken yalnız .srt üretilir)
  altyazi.py duzelt <id> "eski" "yeni"  Metinde bulup değiştirir ve videoya işler
Metin dosyasını elle düzelttikten ya da altyazıyı açıp kapattıktan sonra: parca.py altyazi <id>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ses_ortak import PROJE_KOKU, utf8_konsol

METIN_KL = PROJE_KOKU / "altyazi"
RENKLER = {"trafik": "sari", "kitap": "sari", "para": "nane", "sunucu": "mavi",
           "monopoly": "kirmizi", "tablo": "mavi", "casus": "sari", "hastane": "nane",
           "hayalet": "mavi", "kuvoz": "kirmizi"}
RENK_ADLARI = ("kirmizi", "sari", "mavi", "nane")
YER = 1352  # şeridin üst kenarı (px); alttan ~450 px uygulama düğmelerine kalır
YER_ARALIGI = (260, 1400)
EN_COK_HARF = 22
SON_KALMASIN = {"bir", "ve", "bu", "o", "her", "ama", "yani", "üç", "beş", "on", "yirmi", "otuz", "kırk", "yüz", "dört", "iki"}
BASLAMASIN = {"de", "da", "mi", "mı", "mu", "mü", "bile", "kadar", "ki"}
BASLIK = """# {vid} altyazısı. Her satır ekranda bir şerit.
# Yazıyı değiştirin, satırı Enter ile bölün, iki satırı birleştirin ya da satırı silin; zamanlar konuşmaya göre kendisi oturur.
# Satır sonuna isteğe bağlı: {{+0.2}} geç, {{-0.2}} erken göster; {{yer 1140}} şeridi yukarı al (varsayılan {yer}).
# Altyazı videoda görünsün mü: @goster evet ya da @goster hayir (yazmazsa görünmez).
@goster {goster}
@renk {renk}
"""


class AltyaziHata(Exception):
    """Altyazı metni ya da verisi hatası."""


def videolar() -> list[str]:
    """Altyazısı kurulabilen (seslendirmesi olan) videolar."""
    return sorted(p.parent.name for p in (PROJE_KOKU / "src/videolar").glob("*/esitleme.json")
                  if (PROJE_KOKU / f"seslendirme/{p.parent.name}.zaman.json").is_file())


def sade(k: str) -> str:
    k = k.replace("I", "ı").replace("İ", "i").lower()
    return re.sub(r"[^\w]", "", k) or k


def konusma(vid: str) -> list[dict]:
    """Konuşulan kelimeler, videodaki gerçek zamanlarıyla (esitleme.json duraklari eklenmiş)."""
    kel = json.loads((PROJE_KOKU / f"seslendirme/{vid}.zaman.json").read_text("utf-8"))["kelimeler"]
    es = json.loads((PROJE_KOKU / f"src/videolar/{vid}/esitleme.json").read_text("utf-8"))
    ek = [sum(sn for sira, sn in es.get("bosluk", []) if j > sira) for j in range(len(kel))]
    return [{"k": w["k"], "b": w["b"] + e, "s": w["s"] + e} for w, e in zip(kel, ek)]


def bol(kelimeler: list[str]) -> list[str]:
    """Kelimeleri okunur şeritlere böler: cümle sonunda mutlaka, virgülde tercihen."""
    n = len(kelimeler)
    en_iyi: list[tuple[float, int]] = [(0.0, 0)] + [(float("inf"), 0)] * n
    for i in range(1, n + 1):
        for j in range(i - 1, max(-1, i - 5), -1):
            grup = kelimeler[j:i]
            uz = len(" ".join(grup))
            if (len(grup) > 1 and uz > EN_COK_HARF) or any(k[-1] in ".?!:" for k in grup[:-1]):
                break
            m = 1 + max(0, 14 - uz) ** 2 / 120 + 0.9 * sum(k[-1] == "," for k in grup[:-1])
            if grup[-1][-1] not in ".?!:,":
                m += 0.5 + 0.8 * (sade(grup[-1]) in SON_KALMASIN)
            if i < n and grup[-1][-1] not in ".?!:,":
                ozel_ad = grup[-1][0].isupper() and kelimeler[i][0].isupper()
                m += 2 * (sade(kelimeler[i]) in BASLAMASIN) + 1.5 * ozel_ad
            if en_iyi[j][0] + m < en_iyi[i][0]:
                en_iyi[i] = (en_iyi[j][0] + m, j)
    s, i = [], n
    while i:
        j = en_iyi[i][1]
        s.append(" ".join(kelimeler[j:i]))
        i = j
    return s[::-1]


def metin_oku(metin: str) -> tuple[str, list[dict]]:
    """Metin dosyasını (renk, [{metin, kaydir, yer}]) biçimine çevirir."""
    renk, satirlar = "", []
    for no, ham in enumerate(metin.lstrip("\ufeff").splitlines(), 1):
        s = ham.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("@"):
            p = s[1:].split()
            if p and p[0] == "goster":
                if len(p) != 2 or p[1] not in ("evet", "hayir"):
                    raise AltyaziHata(f"{no}. satır anlaşılmadı: {s} (@goster evet ya da @goster hayir)")
                continue
            if len(p) != 2 or p[0] != "renk" or p[1] not in RENK_ADLARI:
                raise AltyaziHata(f"{no}. satır anlaşılmadı: {s} (ör. @renk sari; renkler: {', '.join(RENK_ADLARI)})")
            renk = p[1]
            continue
        kaydir, yer = 0.0, YER
        for ayar in re.findall(r"\{([^{}]*)\}", s):
            a = ayar.strip().replace(",", ".")
            if re.fullmatch(r"[+-]\d+(\.\d+)?", a):
                kaydir = float(a)
                if abs(kaydir) > 3:
                    raise AltyaziHata(f"{no}. satır: kaydırma en çok 3 saniye olabilir ({ayar})")
            elif m := re.fullmatch(r"yer\s+(\d+)", a):
                yer = int(m.group(1))
                if not YER_ARALIGI[0] <= yer <= YER_ARALIGI[1]:
                    raise AltyaziHata(f"{no}. satır: yer {YER_ARALIGI[0]}-{YER_ARALIGI[1]} arasında olmalı ({ayar})")
            else:
                raise AltyaziHata(f"{no}. satır: anlaşılmayan ayar {{{ayar}}}")
        s = " ".join(re.sub(r"\{[^{}]*\}", " ", s).split())
        if "{" in s or "}" in s:
            raise AltyaziHata(f"{no}. satır: süslü parantez kapanmamış")
        if s:
            satirlar.append({"metin": s, "kaydir": kaydir, "yer": yer})
    if not renk:
        raise AltyaziHata("@renk satırı eksik")
    return renk, satirlar


def gosterilsin(metin: str) -> bool:
    """@goster satırı; yoksa altyazı videoda görünmez."""
    son = [s.split()[1:] for s in metin.lstrip("\ufeff").splitlines() if s.strip().startswith("@goster")]
    return bool(son) and son[-1] == ["evet"]


def acik_mi(vid: str) -> bool:
    yol = METIN_KL / f"{vid}.txt"
    return yol.is_file() and gosterilsin(yol.read_text("utf-8"))


def metin_yaz(vid: str, renk: str, satirlar: list[dict], goster: bool | None = None) -> None:
    """goster verilmezse dosyadaki ayar korunur."""
    acik = acik_mi(vid) if goster is None else goster
    s = [BASLIK.format(vid=vid, renk=renk, yer=YER, goster="evet" if acik else "hayir")]
    for x in satirlar:
        ayar = (f" {{{x['kaydir']:+g}}}" if x.get("kaydir") else "") + (f" {{yer {x['yer']}}}" if x.get("yer", YER) != YER else "")
        s.append(x["metin"] + ayar + "\n")
    metin_oku("".join(s))  # bozuk dosya yazma
    METIN_KL.mkdir(exist_ok=True)
    (METIN_KL / f"{vid}.txt").write_text("".join(s), "utf-8")


def esle(soz: list[dict], yeni: list[str]) -> list[tuple[float, float]]:
    """Düzenlenmiş kelimelere konuşmadaki zamanları verir; sayı değişirse süreyi harf sayısına göre paylaştırır."""
    if not soz:
        raise AltyaziHata("konuşma kelimeleri boş")
    z: list[tuple[float, float] | None] = [None] * len(yeni)

    def dagit(b: float, s: float, j1: int, j2: int) -> None:
        agirlik = [len(sade(k)) + 1 for k in yeni[j1:j2]]
        t, birim = b, (s - b) / sum(agirlik)
        for j, a in zip(range(j1, j2), agirlik):
            z[j] = (t, t + a * birim)
            t += a * birim

    ekler = []
    for tur, i1, i2, j1, j2 in SequenceMatcher(None, [sade(w["k"]) for w in soz], [sade(k) for k in yeni], autojunk=False).get_opcodes():
        if tur == "equal" or (tur == "replace" and i2 - i1 == j2 - j1):
            for i, j in zip(range(i1, i2), range(j1, j2)):
                z[j] = (soz[i]["b"], soz[i]["s"])
        elif tur == "replace":
            dagit(soz[i1]["b"], soz[i2 - 1]["s"], j1, j2)
        elif tur == "insert":
            ekler.append((j1, j2))
    for j1, j2 in ekler:  # konuşmada olmayan kelime komşusunun süresini paylaşır
        if j1 > 0 and z[j1 - 1]:
            b, s = z[j1 - 1]  # type: ignore[misc]
            dagit(b, s, j1 - 1, j2)
        elif j2 < len(yeni) and z[j2]:
            b, s = z[j2]  # type: ignore[misc]
            dagit(b, s, j1, j2 + 1)
        else:
            dagit(soz[0]["b"], soz[-1]["s"], j1, j2)
    return z  # type: ignore[return-value]


def seritle(soz: list[dict], renk: str, satirlar: list[dict], son: float) -> tuple[dict, list[dict]]:
    """Video verisini ve .srt için düzeltilmiş kelimeleri üretir. son: imza sahnesinin başı (sn)."""
    kel = [(i, k) for i, x in enumerate(satirlar) for k in x["metin"].split()]
    z = esle(soz, [k for _, k in kel]) if kel else []
    seritler: list[dict] = []
    for i, x in enumerate(satirlar):
        k = [{"m": w, "b": max(0.0, round(b + x["kaydir"], 3)), "s": round(s + x["kaydir"], 3)} for (n, w), (b, s) in zip(kel, z) if n == i]
        seritler.append({"b": k[0]["b"], "s": k[-1]["s"], "y": x["yer"], "k": k})
    for i, x in enumerate(seritler):
        sonra = seritler[i + 1]["b"] if i + 1 < len(seritler) else son
        if sonra <= x["b"]:
            raise AltyaziHata(f"\"{satirlar[i]['metin']}\" satırı sonraki satırdan geç başlıyor; kaydırmayı azaltın")
        # Kısa arada şerit yanıp sönmesin; uzun arada konuşmadan biraz sonra kalksın.
        x["s"] = round(min(sonra, son) if sonra - x["s"] < 0.45 else min(x["s"] + 0.3, son), 3)
        x["gir"] = i == 0 or x["b"] - seritler[i - 1]["s"] > 0.01
    kelimeler = [k for x in seritler for k in x["k"]]
    veri = {"renk": renk, "seritler": [{**x, "k": [{"m": k["m"], "b": k["b"]} for k in x["k"]]} for x in seritler if x["s"] > x["b"]]}
    return veri, kelimeler


def _srt_zaman(t: float) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def srt(kel: list[dict]) -> str:
    """Erişilebilirlik dosyası: en çok 7 kelime ya da 40 harf, noktada biter."""
    bloklar: list[list[dict]] = []
    b: list[dict] = []
    for w in kel:
        if b and (len(b) >= 7 or len(" ".join(q["m"] for q in b)) + len(w["m"]) > 40):
            bloklar.append(b)
            b = []
        b.append(w)
        if w["m"][-1] in ".?!:":
            bloklar.append(b)
            b = []
    if b:
        bloklar.append(b)
    s = []
    for i, b in enumerate(bloklar):
        bitis = b[-1]["s"] + 0.25
        if i + 1 < len(bloklar):
            bitis = min(bitis, bloklar[i + 1][0]["b"])
        s.append(f"{i + 1}\n{_srt_zaman(b[0]['b'])} --> {_srt_zaman(bitis)}\n{' '.join(q['m'] for q in b)}\n")
    return "\n".join(s)


def _degisirse_yaz(yol: Path, metin: str) -> None:
    if not yol.is_file() or yol.read_text("utf-8") != metin:
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(metin, "utf-8")


def kur(vid: str) -> dict:
    """altyazi/<id>.txt -> src/videolar/<id>/altyazi.json ve cikti/<id>.srt. Var olan metne dokunmaz."""
    from parca import FPS, sahneleri_oku

    if vid not in videolar():
        if (PROJE_KOKU / f"src/videolar/{vid}/esitleme.json").is_file():
            return {"goster": False, "renk": "sari", "seritler": []}  # seslendirmesiz video
        raise AltyaziHata(f"Böyle bir video yok: {vid}")
    soz = konusma(vid)
    yol = METIN_KL / f"{vid}.txt"
    if not yol.is_file():
        metin_yaz(vid, RENKLER.get(vid, "sari"), [{"metin": m} for m in bol([w["k"] for w in soz])])
    metin = yol.read_text("utf-8")
    renk, satirlar = metin_oku(metin)
    veri, kel = seritle(soz, renk, satirlar, sahneleri_oku(vid)[1][-1][0] / FPS)
    veri = {"goster": gosterilsin(metin), **veri}
    _degisirse_yaz(PROJE_KOKU / f"src/videolar/{vid}/altyazi.json", json.dumps(veri, ensure_ascii=False, indent=1))
    _degisirse_yaz(PROJE_KOKU / f"cikti/{vid}.srt", srt(kel))
    return veri


def uyarilar(veri: dict) -> list[str]:
    s = []
    for x in veri["seritler"]:
        m = " ".join(k["m"] for k in x["k"])
        if len(m) > EN_COK_HARF + 4:
            s.append(f"{x['b']:.1f} sn \"{m}\": uzun ({len(m)} harf), yazı küçülür; satırı bölün")
        if x["s"] - x["b"] < 0.4:
            s.append(f"{x['b']:.1f} sn \"{m}\": ekranda yalnız {x['s'] - x['b']:.2f} sn kalıyor")
    return s


def gorunen(veri: dict | None) -> dict | None:
    """Kapalı altyazı videoda yok sayılır. goster alanı olmayan eski kayıtlar açıktır."""
    return veri if veri and veri.get("goster", True) else None


def fark(eski: dict | None, yeni: dict | None) -> list[tuple[float, float]]:
    """Görüntüsü değişen saniye aralıkları. eski yoksa videoda altyazı yok demektir."""
    eski, yeni = gorunen(eski), gorunen(yeni)
    if eski and yeni and eski["renk"] == yeni["renk"]:
        e, y = ([json.dumps(x, sort_keys=True, ensure_ascii=False) for x in v["seritler"]] for v in (eski, yeni))
        degisen = [json.loads(x) for x in set(e) ^ set(y)]
    else:
        degisen = [x for v in (eski, yeni) if v for x in v["seritler"]]
    return sorted((x["b"], x["s"]) for x in degisen)


def degisen_satir(eski: dict | None, yeni: dict | None) -> int:
    """Kullanıcıya gösterilecek değişen satır sayısı (eski ve yeni hâli bir satır sayılır)."""
    eski, yeni = gorunen(eski), gorunen(yeni)
    if not eski or not yeni or eski["renk"] != yeni["renk"]:
        return len((yeni or eski or {"seritler": []})["seritler"])
    return max(sum(x not in q for x in p) for p, q in ((eski["seritler"], yeni["seritler"]), (yeni["seritler"], eski["seritler"])))


def goster_ayarla(vid: str, acik: bool) -> dict:
    kur(vid)
    renk, satirlar = metin_oku((METIN_KL / f"{vid}.txt").read_text("utf-8"))
    metin_yaz(vid, renk, satirlar, acik)
    return kur(vid)


def duzelt(vid: str, eski: str, yeni: str, hepsi: bool) -> None:
    kur(vid)
    renk, satirlar = metin_oku((METIN_KL / f"{vid}.txt").read_text("utf-8"))
    n = sum(x["metin"].count(eski) for x in satirlar) if eski else 0
    if n == 0:
        raise AltyaziHata(f"\"{eski}\" bir satırın içinde bulunamadı")
    if n > 1 and not hepsi:
        raise AltyaziHata(f"\"{eski}\" {n} yerde geçiyor; daha uzun yazın ya da hepsi için --hepsi ekleyin")
    for x in satirlar:
        x["metin"] = " ".join(x["metin"].replace(eski, yeni).split())
    metin_yaz(vid, renk, [x for x in satirlar if x["metin"]])


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    ap = argparse.ArgumentParser(description="Gömülü altyazı aracı")
    alt = ap.add_subparsers(dest="komut", required=True)
    for k in ("kur", "denetle"):
        alt.add_parser(k).add_argument("id")
    p = alt.add_parser("goster")
    p.add_argument("id")
    p.add_argument("durum", choices=("evet", "hayir"))
    p = alt.add_parser("duzelt")
    p.add_argument("id")
    p.add_argument("eski")
    p.add_argument("yeni")
    p.add_argument("--hepsi", action="store_true")
    p.add_argument("--hedef")
    a = ap.parse_args(argv)
    try:
        if a.komut == "duzelt":
            import parca

            duzelt(a.id, a.eski, a.yeni, a.hepsi)
            return parca.main(["altyazi", a.id, *(["--hedef", a.hedef] if a.hedef else [])])
        for vid in videolar() if a.id == "hepsi" else [a.id]:
            veri = goster_ayarla(vid, a.durum == "evet") if a.komut == "goster" else kur(vid)
            print(f"{vid}: {'açık' if veri['goster'] else 'kapalı'}, {len(veri['seritler'])} şerit, renk {veri['renk']}")
            if a.komut == "goster":
                continue
            for u in uyarilar(veri):
                print("  ! " + u)
        return 0
    except AltyaziHata as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
