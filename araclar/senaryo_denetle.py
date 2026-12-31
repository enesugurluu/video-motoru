"""instagram-agent-skill (MIT, araclar/ig_skill) puanlayıcılarını Türkçe metinle çalıştırır.

Kullanım: senaryo_denetle.py hook <dosya>          her satır bir açılış, sıralı puan
          senaryo_denetle.py ekran <dosya|ad>      ekran yazısı en çok 6 sözcük mü (ad verilirse ilk sahnenin yazıları)
          senaryo_denetle.py ritim <dosya> [sn]    satır satır süre, döngü ve somutluk denetimi

Çıkış kodu: hook en iyi açılış ZAYIF ya da kural dışıysa 1; ekran 6 sözcüğü aşan yazı varsa 1,
okunabilen yazı yoksa 2.
"""
import re
import sys
from pathlib import Path

ARACLAR = Path(__file__).resolve().parent
sys.path.insert(0, str(ARACLAR / "ig_skill"))
import beats
import hookscore as hs

sys.stdout.reconfigure(encoding="utf-8")
HARF = "A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ"
KELIME = re.compile(rf"[{HARF}0-9$%'’-]+")
OZEL = re.compile(r"(?<!^)(?<![.?!:] )\b[A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]{2,}")
SAYI = "sıfır iki üç dört beş altı yedi sekiz dokuz on yirmi otuz kırk elli altmış yetmiş seksen doksan yüz bin milyon milyar yarım yarısı"
PARA = "dolar dolara dolarlık lira euro maaş maaşını para parayı fiyatı fiyat"
GERILIM = ("yok yoktu değil ama asla hiç hiçbiri kimse idamdan idam öldü ölüm ölümü sahte sahtekâr sahtekârlık yalan casus casusu casusun "
           "battı batan kaybeden kaybetti kurtul kurtarabilirdi kurtulmak kanıtlamak nefret suç suçlu tuzak gizli çaldı çalındı yasak eriyor "
           "fark etmedi etmedi yapılmadı tersi kandırdı uydurma uydurdu tek yalnız yalnızca akıl")
hs.WORD_RE = beats.WORD_RE = KELIME
hs.PROPER_RE = OZEL
hs.SPOKEN_NUMBERS, hs.MONEY_WORDS, hs.STAKES = set(SAYI.split()), set(PARA.split()), set(GERILIM.split())
hs.WEAK_OPENERS = ["merhaba", "selam", "arkadaşlar", "bugün", "bu videoda", "bir gün", "aslında", "şimdi", "biliyor musunuz"]
hs.IMPERATIVES = {"dur", "bak", "düşün", "say", "sakla", "sakın"}
beats.CONCRETE_RE = re.compile(rf"\d|{OZEL.pattern}|\b(?:{'|'.join(SAYI.split())})\b", re.M | re.I)
beats.STOPWORDS = set("bir ve de da bu o ile için mi mı ne çok en her ama sonra onu ona".split())


EKRAN_SINIR = 6
# Kanca kuralları: selamlama yok, "bugün" ve "bu videoda" yok. hookscore'un İngilizce listesine eklenir.
hs.DEALBREAKERS = hs.DEALBREAKERS + [
    (re.compile(r"(?i)^\s*(?:merhaba(?:lar)?|selam(?:lar)?|arkadaşlar|herkese (?:merhaba|selam)|hoş ?geldin(?:iz)?)\b"),
     "Selamlamayla açılıyor. Kanca doğrudan olayla başlamalı."),
    (re.compile(r"(?i)\b(?:bu|bugünkü) videoda\b|\bbu videoyu\b|\bsize (?:bugün|anlatacağım|göstereceğim)\b"),
     "Video ön sözü (\"bu videoda\"). Silip doğrudan olayla aç."),
    (re.compile(r"(?i)\bbugün\b"),
     "\"Bugün\" kalıbı. Yerine somut sayı, ad ya da tarih koy."),
]


def tr_kucuk(metin: str) -> str:
    """Türkçe küçük harf: İ→i, I→ı (str.lower 'İ' harfini 'i̇' yapar)."""
    return metin.replace("İ", "i").replace("I", "ı").lower()


def hitap(metin):
    # Yalnız açık ikinci kişi biçimleri: "insan", "Hasan" gibi sözcükler sesleniş sayılmaz.
    ikinci = r"\w+(?:yorsun|yorsunuz|acaksın|eceksin|malısın|melisin|ırsan|irsen|ursan|ürsen|arsan|ersen|sanız|seniz)\b"
    if re.search(rf"\b(sen|seni|sana|senin|sence|siz|sizi|size|sizin)\b|{ikinci}", tr_kucuk(metin)):
        return 100.0, "izleyene sesleniyor"
    if re.match(r"(?i)\s*(bu|şu)\b", metin):
        return 75.0, "gösterilen bir şeye işaret ediyor"
    return 55.0, "üçüncü kişi (anlatı kanalı için olağan)"


hs.check_address = hitap


def puanla(satir: str):
    """Büyük harfli ekran yazısı Türkçe küçültülür; yoksa 'KAYBETTİ' anahtar sözcüklerle eşleşmez."""
    metin = tr_kucuk(satir) if satir.isupper() else satir
    return hs.run(metin)


def sozcukler(metin: str) -> list[str]:
    return KELIME.findall(metin)


def _yazi_sade(ham: str) -> str:
    """HareketliYazi işaretlerini atar: *vurgu*, [eski>yeni] → yeni, \\n → boşluk."""
    ham = re.sub(r"\[[^\]>]*>([^\]]*)\]", r"\1", ham)
    ham = re.sub(r"\\(['\"`])", r"\1", ham.replace("\\n", " "))
    return re.sub(r"\s+", " ", ham.replace("*", "")).strip()


def _bilesenleri_ac(blok: str, kod: str) -> str:
    """Blokta kullanılan ve aynı dosyada tanımlı bileşenlerin (<SahneAcilis /> gibi) gövdesini ekler."""
    kuyruk, gorulen, parcalar = [blok], set(), []
    while kuyruk:
        parca = kuyruk.pop(0)
        parcalar.append(parca)
        for ad in re.findall(r"<([A-Z]\w*)", parca):
            if ad in gorulen:
                continue
            gorulen.add(ad)
            m = re.search(rf"^(?:export )?(?:const|function) {ad}\b.*?(?=^(?:export|const|function|type|interface)\b|\Z)", kod, re.S | re.M)
            if m:
                kuyruk.append(m.group(0))
    return "\n".join(parcalar)


def ilk_sahne_yazilari(kod: str) -> list[str]:
    """Video.tsx içindeki ilk <Sahne> bloğunun ve orada çağrılan yerel bileşenlerin ekran yazıları."""
    kod = re.sub(r"/\*.*?\*/", "", kod, flags=re.S)
    m = re.search(r"<Sahne\b.*?</Sahne>", kod, re.S)
    if not m:
        return []
    blok = _bilesenleri_ac(m.group(0), kod)
    yazilar = [_yazi_sade(ham) for _, ham in
               re.findall(r"metin=\{?\s*(['\"`])((?:(?!\1)[^\\]|\\.)*)\1", blok, re.S)]
    for liste in re.findall(r"kelimeler=\{\[(.*?)\]\}", blok, re.S):
        tek = " ".join(ham for _, ham in re.findall(r"\[\s*(['\"`])((?:(?!\1)[^\\]|\\.)*)\1", liste))
        if tek:
            yazilar.append(_yazi_sade(tek))
    return [y for y in yazilar if y]


def ekran_denetle(satirlar: list[str]) -> list[tuple[str, int]]:
    return [(s, len(sozcukler(s))) for s in satirlar if len(sozcukler(s)) > EKRAN_SINIR]


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    is_, dosya = argv[0], argv[1]
    if is_ == "ekran":
        video = ARACLAR.parent / "src/videolar" / dosya / "Video.tsx"
        if re.fullmatch(r"[a-z0-9][a-z0-9-]*", dosya) and video.is_file():
            satirlar = ilk_sahne_yazilari(video.read_text(encoding="utf-8"))
        else:
            satirlar = [y for l in Path(dosya).read_text(encoding="utf-8").splitlines() if (y := _yazi_sade(l))]
        if not satirlar:
            print(f"DENETLENEMEDİ: {dosya} içinde okunabilen ekran yazısı yok. Yazıları satır satır bir dosyaya koyup onu ver.")
            return 2
        asan = ekran_denetle(satirlar)
        for metin, n in asan:
            print(f"HATA: {n} sözcük (en çok {EKRAN_SINIR}): {metin}")
        if not asan:
            print(f"Tamam: {len(satirlar)} yazı, hepsi en çok {EKRAN_SINIR} sözcük.")
        return 1 if asan else 0
    ham = Path(dosya).read_text(encoding="utf-8")
    if is_ == "hook":
        sat = []
        for l in filter(None, map(str.strip, ham.splitlines())):
            r, puan, karar, bayrak = puanla(l)
            sat.append((puan, karar, l, " ".join(f"{k[:4]}{v[0]:.0f}" for k, v in r.items()), bayrak))
        sat.sort(key=lambda x: x[0], reverse=True)
        for p, k, l, d, b in sat:
            print(f"{p:5.1f} {k:<6} {l}\n             {d} {' '.join(b)}")
        return 1 if not sat or sat[0][1] == "WEAK" or sat[0][4] else 0
    beats.render(beats.analyse(ham, wpm=138, target=float(argv[2]) if len(argv) > 2 else None))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
