"""Kod yazmadan önce sahneleri durağan karelerle gösterir.

Komutlar:
  storyboard.py iskelet <id>   senaryolar/<id>.txt dosyasından boş senaryolar/<id>.sahne.json üretir (varsa dokunmaz)
  storyboard.py cikar <id>     JSON'u denetler, her sahnenin karesini çizer: cikti/storyboard/<id>.jpg
  storyboard.py katalog        Kullanılabilecek bütün ortak nesneleri çizer: cikti/storyboard/katalog.jpg
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gorsel_denetle
import parca
from ses_ortak import PROJE_KOKU, utf8_konsol

RENKLER = {"kagit", "murekkep", "komur", "gri", "vurgu", "vurguKoyu", "vurguDerin", "vurguUstu"}
CIKTI = PROJE_KOKU / "cikti/storyboard"
GECIS_ORTASI = 0.55
SOZ_HIZI = 2.6  # kelime/sn; seslendirme henüz yoksa süre tahmini


class StoryboardHata(Exception):
    """Storyboard dosyası hatası."""


def kelimeler(metin: str) -> list[str]:
    return [k for k in (re.sub(r"[^\w]", "", w.replace("I", "ı").replace("İ", "i").lower()) for w in metin.split()) if k]


def nesne_adlari() -> set[str]:
    """Kayıt tablolarındaki (INSAN, ESYA) nesne adları."""
    adlar: set[str] = {"ArsivFoto", "ArsivBelge", "DerinFoto", "DunyaHaritasi"}
    for dosya in ("insan.tsx", "esya.tsx"):
        metin = (PROJE_KOKU / "src/kit/nesne" / dosya).read_text("utf-8")
        tablo = re.search(r"export const (?:INSAN|ESYA)\b[^=]*=\s*\{(.*)\n\};", metin, re.S)
        if not tablo:
            raise StoryboardHata(f"{dosya} içinde nesne tablosu bulunamadı")
        adlar |= set(re.findall(r"^ {2}([A-Z]\w*)\s*[:,]", tablo.group(1), re.M))
    return adlar


def kamera_hatalari(s: dict) -> list[str]:
    """Derinlikli kamera alanları (KULLANIM.md)."""
    ogeler = [o for k in ("bantlar", "nesneler", "yazilar") for o in s.get(k, [])]
    kamera = s.get("kamera")
    if kamera is None:
        kotu = any("u" in o or o.get("sabit") for o in ogeler) or any(n.get("ad") == "DerinFoto" for n in s.get("nesneler", []))
        return ["u, sabit ve DerinFoto için sahnede kamera gerekir"] if kotu else []
    h = []
    if len(kamera) != 2:
        h.append("kamera iki hâl ister: baş ve son")
    if any(k.get("z", 1) <= 0 for k in kamera):
        h.append("kamera z değeri 0'dan büyük olmalı")
    if any(o.get("u", 1) <= 0 for o in ogeler):
        h.append("u 0'dan büyük olmalı")
    if any(y.get("u", 1) != 1 for y in s.get("yazilar", [])):
        h.append("okunacak yazı u = 1'de ya da sabit olmalı")
    for n in s.get("nesneler", []):
        if n.get("ad") == "DerinFoto":
            figurler = (n.get("ozellik") or {}).get("figurler") or []
            if not figurler or any(len(f.get("yol", [])) < 3 or not 0 < f.get("u", 0) < n.get("u", 1) for f in figurler):
                h.append("DerinFoto en az bir figür ister; figürün u değeri fotoğraftan küçük, yolu en az 3 nokta olmalı")
    return h


YAZI_TURLERI = {"daktilo", "fosfor", "sansur", "degis", "fidye", "yanki"}  # src/kit/hareketli-yazi.tsx


def yazi_hatalari(s: dict) -> list[str]:
    """Hareketli yazı alanları (KULLANIM.md)."""
    h = []
    for y in s.get("yazilar", []):
        gir, metin = y.get("gir"), str(y.get("metin", ""))
        yildiz, degis = re.search(r"\*[^*\n]+\*", metin), re.search(r"\[[^\]>\n]+>[^\]>\n]+\]", metin)
        if gir is not None and gir not in YAZI_TURLERI:
            h.append(f"yazı hareketi bilinmiyor: {gir}")
        elif gir in ("fosfor", "sansur") and not yildiz:
            h.append(f"{gir} için bir sözcük *yıldız* içinde olmalı: {metin}")
        elif gir == "degis" and not degis:
            h.append(f"degis için [eski>yeni] gerekir: {metin}")
        if (yildiz and gir not in ("fosfor", "sansur")) or (degis and gir != "degis"):
            h.append(f"işaret ekrana olduğu gibi yazılır, gir türü uymuyor: {metin}")
        if gir == "yanki" and "\n" in metin:
            h.append(f"yanki tek satır ister: {metin}")
        if y.get("kutu") and gir:
            h.append(f"kutu hareketli yazıda çizilmez: {metin}")
    return h


def yazi_uyarilari(sahneler: list[dict]) -> list[str]:
    """Video genelindeki kullanım kuralları. Çizimi durdurmaz, uyarı olarak yazılır."""
    turler = [[y["gir"] for y in s.get("yazilar", []) if y.get("gir")] for s in sahneler]
    hepsi = [t for x in turler for t in x]
    u = []
    if len(set(hepsi)) > 3:
        u.append(f"videoda {len(set(hepsi))} farklı yazı hareketi var, en çok 3 olmalı: {', '.join(sorted(set(hepsi)))}")
    u += [f"{t} {hepsi.count(t)} kez kullanılmış, bir kez olmalı" for t in ("fidye", "yanki") if hepsi.count(t) > 1]
    u += [f"{i}. sahne: {len(x)} yazı hareketli; aynı anda oynamasınlar" for i, x in enumerate(turler, 1) if len(x) > 1]
    return u


ICINDEN = {"Buyutec", "Telefon", "Ekran", "Cerceve", "Kilit", "Kapi"}  # src/kit/gecis-hesap.ts ACIKLIK


def gecis_hatalari(s: dict, adlar: set[str], arsiv: set[str], sonraki: dict | None) -> list[str]:
    """Nesneyle geçiş alanı (KULLANIM.md)."""
    g = s.get("gecis")
    if g is None:
        return []
    if sonraki is None:
        return ["son sahnede gecis olmaz"]
    h, tur, ad, oz = [], g.get("tur"), g.get("ad"), g.get("ozellik") or {}
    if tur not in ("icinden", "tasi", "supur"):
        h.append(f"geçiş türü bilinmiyor: {tur}")
    if ad not in adlar or ad == "DerinFoto":
        h.append(f"geçiş nesnesi ortak nesnelerde yok: {ad}")
    if ad in ("ArsivFoto", "ArsivBelge") and oz.get("ad") not in arsiv:
        h.append(f"geçiş nesnesi arşivde yok: {oz.get('ad')}")
    yerler = [("geçiş", g)] + ([("varis", g.get("varis") or {})] if tur == "tasi" else [])
    for ne, y in yerler:
        if eksik := [a for a in ("x", "y", "g") if a not in y and not (a == "x" and tur == "supur")]:
            h.append(f"{ne} için {', '.join(eksik)} eksik")
    if tur == "icinden" and len(g.get("delik", [])) < 3 and (ad not in ICINDEN or oz.get("tur") == "kasa"):
        h.append(f"{ad} içinden geçilemez; {', '.join(sorted(ICINDEN))} kullan ya da delik ver")
    if tur == "icinden" and ad == "Kilit" and sonraki.get("zemin") == "vurgu":
        h.append("Kilit vurgu renginde; sonraki sahnenin zemini vurgu olursa anahtar deliği görünmez")
    return h


def kareleri_ac(sahneler: list[dict]) -> tuple[list[dict], list[tuple[int, str]]]:
    """Kameralı sahneyi ilk ve son hâliyle açar, nesneli geçişin ortasını ekler; ikinci değer (sahne sırası, etiket)."""
    kareler, etiket = [], []
    sahneler = [{**s, "gelen": o["gecis"]} if o and o.get("gecis") else s for o, s in zip([None, *sahneler], sahneler)]
    for i, s in enumerate(sahneler):
        for an in range(len(s["kamera"]) if s.get("kamera") else 1):
            kareler.append({**s, "kameraAn": an} if s.get("kamera") else s)
            etiket.append((i, ("ilk kare", "son kare")[an] if s.get("kamera") else ""))
        if s.get("gecis") and i + 1 < len(sahneler):
            # Taşınan nesneyi geçiş çizer; sonraki sahne onu ikinci kez çizmesin.
            sonraki = {k: v for k, v in sahneler[i + 1].items() if k != "gelen"}
            kareler.append({**kareler[-1], "gecisAn": GECIS_ORTASI, "sonraki": sonraki})
            etiket.append((i, "geçiş"))
    return kareler, etiket


def denetle(veri: dict, senaryo: str | None, adlar: set[str], arsiv: set[str] = frozenset()) -> list[str]:
    """Hata listesi; boşsa çizilebilir."""
    h: list[str] = []
    if veri.get("vurgu") not in ("kirmizi", "sari", "mavi", "nane"):
        h.append("vurgu kirmizi, sari, mavi ya da nane olmalı")
    sahneler = veri.get("sahneler") or []
    if not sahneler:
        h.append("sahne yok")
    for i, s in enumerate(sahneler, 1):
        renkler = [("zemin", s.get("zemin"))] + [("bant", b.get("renk")) for b in s.get("bantlar", [])]
        for y in s.get("yazilar", []):
            renkler += [("yazı", y.get("renk", "kagit"))] + ([("kutu", y["kutu"])] if "kutu" in y else [])
            if eksik := [a for a in ("metin", "x", "y", "boyut") if a not in y]:
                h.append(f"{i}. sahne: yazıda {', '.join(eksik)} eksik")
        h += [f"{i}. sahne: {ne} rengi bilinmiyor ({r})" for ne, r in renkler if r not in RENKLER]
        for n in s.get("nesneler", []):
            if n.get("ad") not in adlar:
                h.append(f"{i}. sahne: ortak nesnelerde yok: {n.get('ad')}")
            if n.get("ad") in ("ArsivFoto", "ArsivBelge", "DerinFoto") and (g := (n.get("ozellik") or {}).get("ad")) not in arsiv:
                h.append(f"{i}. sahne: arşivde yok: {g} (araclar/arsiv.py ile ekle)")
            if eksik := [a for a in ("x", "y", "g") if a not in n]:
                h.append(f"{i}. sahne: {n.get('ad')} için {', '.join(eksik)} eksik")
        h += [f"{i}. sahne: {x}" for x in kamera_hatalari(s) + yazi_hatalari(s) + gecis_hatalari(s, adlar, arsiv, sahneler[i] if i < len(sahneler) else None)]
    if senaryo is not None:
        a, b = kelimeler(senaryo), [k for s in sahneler for k in kelimeler(s.get("soz", ""))]
        if a != b:
            j = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            h.append(f"sözler senaryoyla uyuşmuyor, {j + 1}. kelimede: senaryoda \"{' '.join(a[j:j + 4])}\", sahnelerde \"{' '.join(b[j:j + 4])}\"")
    return h


def sahne_baslari(yazi: list[str], konusma: list[str], sayi: list[int]) -> list[int] | None:
    """Her sahnenin ilk kelimesinin kayıttaki sırası. Rakam ve yabancı adlar kayıtta farklı yazılır ("2009'da" -> "iki bin dokuzda")."""
    a, b = (["".join(kelimeler(k)) for k in x] for x in (yazi, konusma))
    bloklar = [m for m in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks() if m.size]
    if sum(m.size for m in bloklar) < 0.6 * len(a):
        return None
    r, i = [], 0
    for n in sayi:
        once = [m for m in bloklar if m.a <= i]
        m = once[-1] if once else None
        # Eşleşmeyen kelime, önceki eşleşmenin hemen ardından başlar.
        r.append(0 if m is None else min(len(b) - 1, m.b + min(i - m.a, m.size)))
        i += n
    return r


def sureler(vid: str, sahneler: list[dict]) -> tuple[list[tuple[float, float]], bool]:
    """Sahnelerin saniye aralıkları; ikinci değer True ise gerçek konuşmadan, False ise tahmin."""
    sayi = [len(s.get("soz", "").split()) for s in sahneler]
    yol = PROJE_KOKU / f"seslendirme/{vid}.zaman.json"
    if yol.is_file():
        import altyazi

        if (PROJE_KOKU / f"src/videolar/{vid}/esitleme.json").is_file():
            kel = altyazi.konusma(vid)
        else:
            kel = json.loads(yol.read_text("utf-8"))["kelimeler"]
        basi = sahne_baslari([k for s in sahneler for k in s.get("soz", "").split()], [w["k"] for w in kel], sayi)
        if basi is not None:
            anlar = [kel[j]["b"] for j in basi] + [kel[-1]["s"]]
            return list(zip(anlar, anlar[1:])), True
    r, t = [], 0.0
    for n in sayi:
        r.append((t, t + max(0.8, n / SOZ_HIZI)))
        t = r[-1][1]
    return r, False


def _kaydir(metin: str, font: ImageFont.FreeTypeFont, en: int) -> list[str]:
    s: list[str] = [""]
    for k in metin.split():
        aday = f"{s[-1]} {k}".strip()
        if font.getlength(aday) <= en or not s[-1]:
            s[-1] = aday
        else:
            s.append(k)
    return [x for x in s if x]


def _ciz(paket: Path, vid: str, klasor: Path, *ek: str) -> list[Path]:
    parca._remotion("render", paket, vid, klasor, "--sequence", "--image-format=jpeg", "--scale=0.4", "--concurrency=4",
                    f"--port={parca._bos_port()}", "--log=error", *ek)
    return sorted(klasor.glob("*.jp*g"), key=lambda p: int(re.findall(r"\d+", p.stem)[-1]))


def _tablo(kareler: list[Path], yazilar: list[tuple[str, str, str]], cikti: Path, sutun: int = 5, en: int = 320) -> None:
    kalin, ince = (ImageFont.truetype(f"C:/Windows/Fonts/{a}.ttf", 19) for a in ("segoeuib", "segoeui"))
    ilk = Image.open(kareler[0])
    ky = en * ilk.height // ilk.width
    satirlar = [[(baslik, kalin, (20, 20, 22))] + [(m, ince, (20, 20, 22)) for m in _kaydir(soz, ince, en)] + [(m, ince, (150, 60, 40)) for m in _kaydir(har, ince, en)] for baslik, soz, har in yazilar]
    hy = ky + 24 + 25 * max(len(s) for s in satirlar)
    r = -(-len(kareler) // sutun)
    im = Image.new("RGB", (sutun * (en + 24) + 24, r * (hy + 20) + 24), (232, 228, 220))
    d = ImageDraw.Draw(im)
    for i, (yol, s) in enumerate(zip(kareler, satirlar)):
        x, y = 24 + i % sutun * (en + 24), 24 + i // sutun * (hy + 20)
        im.paste(Image.open(yol).convert("RGB").resize((en, ky)), (x, y))
        for j, (m, f, renk) in enumerate(s):
            d.text((x, y + ky + 8 + 25 * j), m, font=f, fill=renk)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    im.save(cikti, quality=90)


def gorsel_kusurlar(olcumler: list[dict], resim: dict, etiket: list[tuple[int, str]] | None = None) -> list[str]:
    """Durağan her sahneyi denetçiden geçirir (denetçi süre istediği için kare tekrarlanır)."""
    cikti = []
    for o in olcumler:
        k = o["kare"]
        if etiket and etiket[k][1] == "geçiş":
            continue  # geçiş ortasında yazı bilerek küçük ya da yarımdır
        tekrar = [{**o, "kare": i} for i in range(0, 25, 5)]
        for b in gorsel_denetle.denetle(tekrar, {i: resim[k] for i in range(0, 25, 5)} if k in resim else {}):
            seviye = "HATA" if b["seviye"] == "hata" else "uyarı"
            i, ne = etiket[k] if etiket else (k, "")
            cikti.append(f"[{seviye}] {i + 1}. sahne{f' ({ne})' if ne else ''}: \"{b['metin']}\" {b['aciklama']}")
    return cikti


def iskelet(vid: str) -> Path:
    yol = PROJE_KOKU / f"senaryolar/{vid}.sahne.json"
    if yol.is_file():
        raise StoryboardHata(f"{yol.name} zaten var, dokunulmadı")
    metin = (PROJE_KOKU / f"senaryolar/{vid}.txt").read_text("utf-8")
    cumleler = [c for c in re.split(r"(?<=[.?!:])\s+", metin.strip()) if c]
    veri = {"id": vid, "vurgu": "kirmizi", "sahneler": [{"soz": c, "zemin": ("murekkep", "kagit")[i % 2], "nesneler": [], "yazilar": [], "hareket": ""} for i, c in enumerate(cumleler)]}
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=1), "utf-8")
    return yol


def cikar(vid: str) -> Path:
    yol = PROJE_KOKU / f"senaryolar/{vid}.sahne.json"
    if not yol.is_file() and (ornek := PROJE_KOKU / f"docs/{vid}.sahne.json").is_file():
        yol = ornek  # motorla gelen örnek
    if not yol.is_file():
        raise StoryboardHata(f"{yol.name} yok; önce: storyboard.py iskelet {vid}")
    veri = json.loads(yol.read_text("utf-8"))
    sen = PROJE_KOKU / f"senaryolar/{vid}.txt"
    if h := denetle(veri, sen.read_text("utf-8") if sen.is_file() else None, nesne_adlari(), set(json.loads((PROJE_KOKU / "public/arsiv/arsiv.json").read_text("utf-8")))):
        raise StoryboardHata("\n  - ".join(["Düzeltilmesi gerekenler:", *h]))
    zaman, gercek = sureler(vid, veri["sahneler"])
    acik, etiket = kareleri_ac(veri["sahneler"])
    (PROJE_KOKU / ".gecici").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PROJE_KOKU / ".gecici") as g:
        kl = Path(g)
        (kl / "veri.json").write_text(json.dumps({"veri": {**veri, "sahneler": acik}}, ensure_ascii=False), "utf-8")
        (kl / "k").mkdir()
        olcum, resim = gorsel_denetle._kareleri_topla(parca.paketi_al(), "storyboard", kl / "k", 1, f"--props={kl / 'veri.json'}")
        kareler = sorted((kl / "k").glob("kare-*.jpg"))
        if len(kareler) != len(acik):
            raise StoryboardHata(f"{len(acik)} kare beklenirken {len(kareler)} kare çıktı")
        yazilar = []
        for i, ne in etiket:
            s, (a, b) = veri["sahneler"][i], zaman[i]
            yazilar.append((f"{i + 1}. {'' if gercek else '~'}{a:.1f}-{b:.1f} sn{', ' + ne if ne else ''}", s["soz"], s.get("hareket", "")))
        _tablo(kareler, yazilar, CIKTI / f"{vid}.jpg")
    for u in gorsel_kusurlar(olcum["olcumler"], resim, etiket):
        print(f"  {u}")
    for u in yazi_uyarilari(veri["sahneler"]):
        print(f"  uyarı: {u}")
    return CIKTI / f"{vid}.jpg"


def katalog() -> Path:
    (PROJE_KOKU / ".gecici").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PROJE_KOKU / ".gecici") as g:
        kl = Path(g)
        kareler = _ciz(parca.paketi_al(), "katalog", kl / "k")
        _tablo(kareler, [("", "", "")] * len(kareler), CIKTI / "katalog.jpg", sutun=6, en=400)
    return CIKTI / "katalog.jpg"


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    ap = argparse.ArgumentParser(description="Storyboard aracı")
    alt = ap.add_subparsers(dest="komut", required=True)
    for k in ("iskelet", "cikar"):
        alt.add_parser(k).add_argument("id")
    alt.add_parser("katalog")
    a = ap.parse_args(argv)
    try:
        if a.komut != "iskelet":
            parca._tarayici_sayisi()
        (PROJE_KOKU / ".gecici").mkdir(exist_ok=True)
        yol = katalog() if a.komut == "katalog" else {"iskelet": iskelet, "cikar": cikar}[a.komut](a.id)
        print(f"Hazır: {yol.relative_to(PROJE_KOKU)}")
        return 0
    except (StoryboardHata, gorsel_denetle.DenetimHata, parca.ParcaHata, FileNotFoundError) as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
