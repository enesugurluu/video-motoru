"""instagram-agent-skill (MIT, araclar/ig_skill) puanlayıcılarını Türkçe metinle çalıştırır.

Kullanım: senaryo_denetle.py hook <dosya>          her satır bir açılış, sıralı puan
          senaryo_denetle.py ritim <dosya> [sn]    satır satır süre, döngü ve somutluk denetimi
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "ig_skill"))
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


def hitap(metin):
    if re.search(r"\b(sen|seni|sana|senin|sence)\b|\w+(?:sın|sin|sun|sün|san|sen|ırsan|irsen)\b", metin.lower()):
        return 100.0, "izleyene sesleniyor"
    if re.match(r"(?i)\s*(bu|şu)\b", metin):
        return 75.0, "gösterilen bir şeye işaret ediyor"
    return 55.0, "üçüncü kişi (anlatı kanalı için olağan)"


hs.check_address = hitap
if __name__ == "__main__":
    is_, dosya = sys.argv[1:3]
    ham = Path(dosya).read_text(encoding="utf-8")
    if is_ == "hook":
        sat = []
        for l in filter(None, map(str.strip, ham.splitlines())):
            r, puan, karar, bayrak = hs.run(l)
            sat.append((puan, karar, l, " ".join(f"{k[:4]}{v[0]:.0f}" for k, v in r.items()), bayrak))
        for p, k, l, d, b in sorted(sat, reverse=True):
            print(f"{p:5.1f} {k:<6} {l}\n             {d} {' '.join(b)}")
    else:
        beats.render(beats.analyse(ham, wpm=138, target=float(sys.argv[3]) if len(sys.argv) > 3 else None))
