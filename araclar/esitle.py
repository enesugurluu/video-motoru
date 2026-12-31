"""Seslendirme, efekt ve altyazıyı src/videolar/<id>/esitleme.json çapalarına göre eşitler.

Kullanım: esitle.py <id>
Girdi : seslendirme/<id>.mp3 (ya da .flac, .m4a), seslendirme/<id>.zaman.json, src/videolar/<id>/{ses,esitleme}.json
Çıktı : seslendirme/<id>.wav, src/videolar/<id>/ses.esit.json, altyazı (altyazi.py)
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import altyazi
import an_ses
import yazi_ses
from ses_ortak import PROJE_KOKU, utf8_konsol, wav_oku, wav_yaz

FF = PROJE_KOKU / "node_modules/@remotion/compositor-win32-x64-msvc"


def genislet(capa: list[list[float]]) -> list[tuple[float, float]]:
    """src/kit/zaman.tsx içindeki genislet ile aynı kural."""
    s: list[tuple[float, float]] = []
    for i, (o, v) in enumerate(capa):
        s.append((o, v))
        if i + 1 < len(capa):
            o2, v2 = capa[i + 1]
            uz = o2 - o
            if v2 - v > uz * 1.05:
                h = min(0.5, uz * 0.6)
                s.append((o + h, v + h))
    return s


GIRDI_UZANTILARI = (".mp3", ".flac", ".m4a")


def seslendirme_girdisi(vid: str, kok: Path = PROJE_KOKU) -> Path:
    """Kaydı bulur. <id>.wav bu aracın çıktısıdır; girdi olarak kullanılırsa kayıt silinirdi."""
    for uz in GIRDI_UZANTILARI:
        yol = kok / f"seslendirme/{vid}{uz}"
        if yol.is_file():
            return yol
    if (kok / f"seslendirme/{vid}.wav").is_file():
        raise SystemExit(f"HATA: seslendirme/{vid}.wav bu aracın çıktısıdır ve üstüne yazılır. "
                         f"Kaydını seslendirme/{vid}.flac ya da .mp3 adıyla koy.")
    raise SystemExit(f"HATA: seslendirme/{vid}.mp3 (ya da .flac, .m4a) bulunamadı")


def bosluk_dogrula(bosluk: list, kelime_sayisi: int) -> None:
    """bosluk: [[sözcük sırası, saniye], ...]; sıra artmalı ve son sözcükten önce olmalı."""
    onceki = -1
    for oge in bosluk:
        if not (isinstance(oge, (list, tuple)) and len(oge) == 2):
            raise SystemExit(f"HATA: bosluk öğesi [sıra, saniye] olmalı: {oge!r}")
        sira, sn = oge
        if type(sira) is not int or not 0 <= sira < kelime_sayisi - 1:
            raise SystemExit(f"HATA: bosluk sırası 0 ile {kelime_sayisi - 2} arasında olmalı (son sözcükten sonra boşluk olmaz): {sira!r}")
        if sira <= onceki:
            raise SystemExit(f"HATA: bosluk sıraları küçükten büyüğe ve tekrarsız olmalı: {sira} (önceki {onceki})")
        if type(sn) not in (int, float) or not math.isfinite(sn) or sn <= 0:
            raise SystemExit(f"HATA: bosluk süresi pozitif saniye olmalı: {sn!r}")
        onceki = sira


def main() -> int:
    utf8_konsol()
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    vid = sys.argv[1]
    klasor = PROJE_KOKU / "src/videolar" / vid
    es = json.loads((klasor / "esitleme.json").read_text("utf-8"))
    ham = json.loads((klasor / "ses.json").read_text("utf-8"))
    kel = json.loads((PROJE_KOKU / f"seslendirme/{vid}.zaman.json").read_text("utf-8"))["kelimeler"]
    noktalar = genislet(es["capa"])
    os_, vs = zip(*noktalar)
    if any(b <= a for a, b in zip(os_, os_[1:])) or any(b <= a for a, b in zip(vs, vs[1:])):
        raise SystemExit("HATA: çapalar iki eksende de artmalı")
    if abs(vs[-1] - es["sureSn"]) > 1e-6 or abs(os_[-1] - ham["sureSn"]) > 1e-6:
        raise SystemExit(f"HATA: son çapa ({ham['sureSn']}, {es['sureSn']}) olmalı")
    m = lambda t: round(float(np.interp(t, os_, vs)), 3)
    try:
        an_ses.dogrula(ham["olaylar"], ham["sureSn"], m)
    except ValueError as e:
        raise SystemExit(f"HATA: {e}") from e

    # 1) Konuşma: kelime aralarına durak ekle
    girdi = seslendirme_girdisi(vid)
    bosluk_dogrula(es.get("bosluk", []), len(kel))
    wav = PROJE_KOKU / f"seslendirme/{vid}.wav"
    gecici = wav.with_name(wav.name + ".yeni.tmp")
    try:
        subprocess.run([str(FF / "ffmpeg.exe"), "-y", "-v", "error", "-i", str(girdi),
                        "-ar", "48000", "-ac", "1", "-f", "wav", str(gecici)], cwd=FF, check=True)
        x, sr = wav_oku(gecici)
    except (subprocess.CalledProcessError, ValueError) as e:
        raise SystemExit(f"HATA: {girdi.name} okunamadı (seslendirme/{vid}.wav değişmedi): {e}") from e
    finally:
        gecici.unlink(missing_ok=True)
    x = x.reshape(len(x), -1)
    parcalar, son, ek = [], 0, [0.0] * len(kel)
    f = np.linspace(0, 1, int(sr * 0.008))[:, None]
    for sira, sn in es.get("bosluk", []):
        k = int(sr * (kel[sira]["s"] + kel[sira + 1]["b"]) / 2)
        p = x[son:k].copy()
        p[-len(f):] *= f[::-1]
        parcalar += [p, np.zeros((int(sr * sn), x.shape[1]))]
        son = k
        for j in range(sira + 1, len(kel)):
            ek[j] += sn
    parcalar.append(x[son:])
    y = np.concatenate(parcalar)
    for w, e in zip(kel, ek):
        w["b"], w["s"] = w["b"] + e, w["s"] + e
    if kel[-1]["s"] > es["sureSn"] - 0.8:
        raise SystemExit(f"HATA: konuşma video sonuna sığmıyor (seslendirme/{vid}.wav değişmedi)")
    try:
        wav_yaz(gecici, y, sr=sr, bit=16)
        os.replace(gecici, wav)
    finally:
        gecici.unlink(missing_ok=True)

    # 2) Müzik/efekt zamanları (bölüm sınırları vuruşa oturur)
    v = 60 / ham["bpm"]
    vurus = lambda t: min(es["sureSn"], round(round(m(t) / v) * v, 3))
    ham["sureSn"] = es["sureSn"]
    ham["bolumler"] = [{**b, "bas": vurus(b["bas"]), "son": vurus(b["son"])} for b in ham["bolumler"]]
    ham["bolumler"][-1]["son"] = es["sureSn"]
    ham["bolumler"] = [b for b in ham["bolumler"] if b["son"] > b["bas"]]
    ham["sus"] = [{**b, "bas": round(m(b["son"]) - (b["son"] - b["bas"]), 3), "son": m(b["son"])} for b in ham.get("sus", [])]
    ham["olaylar"] = [{**o, "t": m(o["t"])} for o in yazi_ses.ac(ham["olaylar"])]
    (klasor / "ses.esit.json").write_text(json.dumps(ham, ensure_ascii=False, indent=1), "utf-8")

    # 3) Altyazı: metin altyazi/<id>.txt dosyasında, zamanlar buradan
    veri = altyazi.kur(vid)
    print(f"{vid}: konuşma {len(y) / sr:.2f} sn, video {es['sureSn']} sn, {len(veri['seritler'])} altyazı şeridi, {len(ham['olaylar'])} efekt")
    print("  " + " | ".join(f"{o:g}→{t:g}" for o, t in es["capa"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
