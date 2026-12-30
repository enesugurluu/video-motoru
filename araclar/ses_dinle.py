"""Müziği ve seslendirmeyi librosa ile dinler: vuruşlar, müziğin güçlendiği yerler, öne çıkan sözcükler.

Kullanım:
  ses_dinle.py <vid>     Raporu yazar; ayrıntı cikti/denetim/<vid>/dinle.json. Kaynak dosyalara dokunmaz.

Anları vuruşa oturtmak için: ses_oneri.py <vid> --vurus
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import altyazi
import an_ses
import esitle
from ses_ortak import PROJE_KOKU as _VARSAYILAN_KOK, utf8_konsol, wav_oku

PROJE_KOKU: Path = _VARSAYILAN_KOK
SR = 22050
ADIM = 256
PENCERE = 1024
BAS_HZ = 160.0
# Izgaradaki ses atağı, ortalamanın kaç katıysa vuruş belirgin sayılır
GUVEN_ESIK = 2.0
# Vuruşlardaki en az atak (dB). Ölçülen müziklerde en düşük 3,96; sabit tonda 0,07 (yalnız hesap gürültüsü)
ATAK_ESIK_DB = 1.5
# ses.json bpm değeri, ipucusuz ölçümün bu oranından zayıf değilse esas alınır
IPUCU_PAYI = 0.8
BPM_FARK = 0.02
VURUSTA_SN = 0.05
KARE_SN = 1.0 / 30.0
OTURTMA_MIN = 0.034
OTURTMA_MAKS = 0.100
SAHNE_YAKIN = 0.100
SOZCUK_YAKIN = 0.080
ADAY_UZAK = 0.40
ADAY_EN_COK = 6


def ses_oku(yol: Path) -> np.ndarray:
    """WAV dosyasını tek kanal, 22050 Hz float32 olarak okur."""
    import librosa

    veri, sr = wav_oku(yol)
    mono = veri.mean(axis=1).astype(np.float32)
    return librosa.resample(mono, orig_sr=sr, target_sr=SR) if sr != SR else mono


def _izgara_ara(e: np.ndarray, bpm: float) -> tuple[float, float, float]:
    """Atak eğrisine en iyi oturan sabit ızgara: (güven, vuruş aralığı, ilk vuruş)."""
    zaman = np.arange(len(e)) * ADIM / SR
    en_iyi = (0.0, 60.0 / bpm, 0.0)
    if len(e) < 2:
        return en_iyi
    ort = max(float(e.mean()), 1e-12)
    for aralik in 60.0 / bpm * np.arange(0.97, 1.03, 0.0005):
        faz = np.arange(0.0, aralik, 0.01)
        n = int(zaman[-1] / aralik)
        if n < 4:
            continue
        noktalar = faz[:, None] + aralik * np.arange(n)[None, :]
        puan = np.interp(noktalar, zaman, e).mean(axis=1) / ort
        i = int(np.argmax(puan))
        if puan[i] > en_iyi[0]:
            en_iyi = (float(puan[i]), float(aralik), float(faz[i]))
    return en_iyi


def vuruslari_bul(y: np.ndarray, ipucu_bpm: float | None = None) -> dict[str, Any]:
    """Sabit tempolu müzikte vuruş zamanlarını bulur.

    librosa.beat.beat_track tek başına tempoyu 2 kat ya da 3:2 şaşırabiliyor ve vuruşu yarım
    kaydırabiliyor. Bu yüzden tempo ses.json ipucuyla kestirilir, faz bas davula göre seçilir.
    """
    import librosa

    bos = {"bpm": None, "vuruslar": [], "guven": 0.0, "belirgin": False}
    if len(y) < 4 * SR or float(np.max(np.abs(y))) < 1e-4:
        return bos

    mel = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=PENCERE, hop_length=ADIM, n_mels=64, fmax=8000)
    atak = librosa.onset.onset_strength(S=librosa.power_to_db(mel, ref=np.max), sr=SR, hop_length=ADIM)
    if float(atak.max()) <= 0.0:
        return bos
    bas_genlik = np.sqrt(mel[librosa.mel_frequencies(n_mels=64, fmax=8000) < BAS_HZ].sum(axis=0))
    bas = np.maximum(0.0, np.diff(bas_genlik, prepend=bas_genlik[0]))
    egri = atak / atak.mean() + 3.0 * bas / max(float(bas.mean()), 1e-12)
    egri = np.convolve(egri, [0.25, 0.5, 0.25], mode="same")

    def dene(**ipucu: float) -> tuple[float, float, float]:
        tempo = librosa.feature.tempo(onset_envelope=atak, sr=SR, hop_length=ADIM, **ipucu)
        return _izgara_ara(egri, float(np.atleast_1d(tempo)[0]))

    sonuc = dene()
    if ipucu_bpm:
        ipuclu = dene(start_bpm=float(ipucu_bpm), std_bpm=0.05)
        if ipuclu[0] >= IPUCU_PAYI * sonuc[0]:
            sonuc = ipuclu
    guven, aralik, ilk = sonuc
    sure = len(y) / SR
    vuruslar = np.arange(ilk, sure, aralik)
    genis = np.max([np.roll(atak, k) for k in range(-4, 5)], axis=0)  # ±46 ms içindeki en güçlü atak
    atak_db = float(np.interp(vuruslar, np.arange(len(genis)) * ADIM / SR, genis).mean())
    return {
        "bpm": round(60.0 / aralik, 2),
        "vuruslar": [round(float(t), 3) for t in vuruslar],
        "guven": round(guven, 2),
        "belirgin": guven >= GUVEN_ESIK and atak_db >= ATAK_ESIK_DB,
    }


def guclu_anlar(y: np.ndarray, fark_db: float = 4.0, ara_sn: float = 4.0) -> list[dict[str, float]]:
    """Müziğin belirgin güçlendiği (+) ve zayıfladığı (-) anlar; önceki ve sonraki 1 sn karşılaştırılır."""
    import librosa

    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=ADIM)[0]
    n = int(SR / ADIM)
    if len(rms) < 2 * n + 1:
        return []
    birikim = np.concatenate(([0.0], np.cumsum(rms.astype(np.float64) ** 2)))
    ort = (birikim[n:] - birikim[:-n]) / n
    db = 10.0 * np.log10(np.maximum(ort, 1e-6))  # -60 dB altı sessizlik sayılır
    fark = db[n:] - db[:-n]
    sonuc: list[dict[str, float]] = []
    for i in np.argsort(-np.abs(fark), kind="stable"):
        if abs(fark[i]) < fark_db:
            break
        t = float((i + n) * ADIM / SR)
        if all(abs(t - s["t"]) >= ara_sn for s in sonuc):
            sonuc.append({"t": round(t, 2), "db": round(float(fark[i]), 1)})
    return sorted(sonuc, key=lambda s: s["t"])


def one_cikanlar(y: np.ndarray, kelimeler: list[dict[str, Any]], en_cok: int = 10) -> list[dict[str, Any]]:
    """Konuşmada en yüksek, en tiz ve en uzun söylenen sözcükler (zaman sırasıyla)."""
    import librosa

    if len(kelimeler) < 5 or len(y) < SR:
        return []
    rms = librosa.feature.rms(y=y, frame_length=PENCERE, hop_length=ADIM)[0]
    db = librosa.amplitude_to_db(rms, ref=np.max)
    perde = 12.0 * np.log2(librosa.yin(y, fmin=60, fmax=400, sr=SR, frame_length=2048, hop_length=ADIM) / 60.0)
    n = min(len(db), len(perde))

    olcum = np.full((len(kelimeler), 3), np.nan)
    for i, k in enumerate(kelimeler):
        a, b = int(k["b"] * SR / ADIM), int(math.ceil(k["s"] * SR / ADIM))
        a, b = min(a, n), min(max(b, a + 3), n)
        if b - a < 3:
            continue
        sesli = db[a:b] > -30.0
        olcum[i, 0] = np.percentile(db[a:b], 90)
        if int(sesli.sum()) >= 3:
            olcum[i, 1] = np.percentile(perde[a:b][sesli], 90)
        olcum[i, 2] = (k["s"] - k["b"]) / max(3, len(altyazi.sade(k["k"])))

    puan = np.zeros(len(kelimeler))
    for sutun, agirlik in enumerate((1.0, 1.0, 0.5)):
        s = olcum[:, sutun]
        if np.all(np.isnan(s)):
            continue
        orta = float(np.nanmedian(s))
        yayilim = max(1.4826 * float(np.nanmedian(np.abs(s - orta))), 1e-6)
        puan += agirlik * np.clip(np.nan_to_num((s - orta) / yayilim), -3.0, 3.0)

    # Kısa bağlaçlar (ve, bu, ne) cümle başında yüksek çıkar ama vurgulanacak sözcük değildir
    uygun = [i for i in np.argsort(-puan, kind="stable") if puan[i] > 1.0 and len(altyazi.sade(kelimeler[i]["k"])) > 2]
    return [
        {"k": kelimeler[i]["k"], "t": round(float(kelimeler[i]["b"]), 2), "puan": round(float(puan[i]), 1)}
        for i in sorted(uygun[:en_cok])
    ]


def en_yakin_fark(t: float, zamanlar: list[float]) -> float:
    """En yakın zamana işaretli uzaklık (yakın - t); liste boşsa sonsuz."""
    return min((z - t for z in zamanlar), key=abs, default=math.inf)


def an_vurus_onerileri(
    olaylar: list[dict[str, Any]],
    vuruslar: list[float],
    capalar: tuple[list[float], list[float]] | None,
    sure_sn: float,
    sahne_baslari: list[float] | None = None,
    sozcuk_baslari: list[float] | None = None,
) -> list[dict[str, Any]]:
    """Vuruşu az farkla kaçıran "an" satırları için yeni t değerleri.

    Yalnız "an" taşınır: görüntüyü ve sesi birlikte oynatır. Tek başına efekti taşımak sesi görüntüden koparır.
    Sahne sınırına ya da bir sözcüğün başına oturmuş anlara dokunulmaz.
    """
    eksen_s, eksen_v = capalar if capalar else ([0.0, sure_sn], [0.0, sure_sn])

    def videoya(t: float) -> float:
        return float(np.interp(t, eksen_s, eksen_v))

    def sahneye(t: float) -> float:
        return float(np.interp(t, eksen_v, eksen_s))

    guncel = [dict(o) for o in olaylar]
    sonuc: list[dict[str, Any]] = []
    for i, o in enumerate(olaylar):
        if "an" not in o:
            continue
        v = videoya(float(o["t"]))
        fark = en_yakin_fark(v, vuruslar)
        if not OTURTMA_MIN < abs(fark) <= OTURTMA_MAKS:
            continue
        if abs(en_yakin_fark(v, sahne_baslari or [])) <= SAHNE_YAKIN:
            continue
        if abs(en_yakin_fark(v, sozcuk_baslari or [])) <= SOZCUK_YAKIN:
            continue
        yeni = round(sahneye(round((v + fark) / KARE_SN) * KARE_SN), 3)
        eski = guncel[i]["t"]
        guncel[i]["t"] = yeni
        try:
            an_ses.dogrula(guncel, sure_sn, videoya)
        except ValueError:
            guncel[i]["t"] = eski
            continue
        sonuc.append({
            "sira": i, "alan": "t", "eski": float(eski), "yeni": yeni,
            "neden": f"{o['an']} vuruşa ({fark * 1000.0:+.0f} ms)",
        })
    return sonuc


def _json_oku(yol: Path) -> dict[str, Any]:
    return json.loads(yol.read_text(encoding="utf-8"))


def _kelimeler(vid: str) -> list[dict[str, Any]]:
    gerekli = (PROJE_KOKU / "seslendirme" / f"{vid}.zaman.json", PROJE_KOKU / "src" / "videolar" / vid / "esitleme.json")
    if not all(p.is_file() for p in gerekli):
        return []
    eski = altyazi.PROJE_KOKU
    altyazi.PROJE_KOKU = PROJE_KOKU
    try:
        return altyazi.konusma(vid)
    finally:
        altyazi.PROJE_KOKU = eski


def muzik_vuruslari(vid: str, plan_bpm: float, sure_sn: float) -> dict[str, Any]:
    """Hazır müzik varsa dinler; yoksa motorun ürettiği müziğin ızgarasını doğrudan hesaplar."""
    yol = PROJE_KOKU / "public" / "ses" / "muzik" / f"{vid}.wav"
    if not yol.is_file():
        if not plan_bpm > 0.0:
            raise ValueError(f"bpm pozitif olmalı: {plan_bpm}")
        aralik = 60.0 / plan_bpm
        n = int(math.ceil(sure_sn / aralik))
        return {
            "kaynak": "uretilen", "bpm": plan_bpm, "guven": None, "belirgin": True,
            "vuruslar": [round(i * aralik, 3) for i in range(n)], "guclu": [],
        }
    y = ses_oku(yol)[: int(sure_sn * SR)]
    return {"kaynak": "dosya", **vuruslari_bul(y, plan_bpm), "guclu": guclu_anlar(y)}


def dinle(vid: str) -> dict[str, Any]:
    """Videonun müziğini, seslendirmesini ve ses.json olaylarını birlikte çözümler (video zamanı)."""
    klasor = PROJE_KOKU / "src" / "videolar" / vid
    if not (klasor / "ses.json").is_file():
        raise FileNotFoundError(f"ses.json bulunamadı: {klasor / 'ses.json'}")
    ses = _json_oku(klasor / "ses.json")
    es = _json_oku(klasor / "esitleme.json") if (klasor / "esitleme.json").is_file() else {}
    sure = float(es.get("sureSn", ses["sureSn"]))
    capa = esitle.genislet(es["capa"]) if es.get("capa") else [(0.0, 0.0), (sure, sure)]
    eksen_s, eksen_v = zip(*capa)

    muzik = muzik_vuruslari(vid, float(ses["bpm"]), sure)
    muzik["planBpm"] = float(ses["bpm"])

    olaylar = [
        {"t": round(float(np.interp(float(o["t"]), eksen_s, eksen_v)), 3), "ad": o.get("an") or o.get("yazi") or o.get("efekt"), "an": "an" in o}
        for o in ses.get("olaylar", [])
    ]
    for o in olaylar:
        fark = en_yakin_fark(o["t"], muzik["vuruslar"]) if muzik["belirgin"] else math.inf
        o["vurusFarki"] = round(fark, 3) if math.isfinite(fark) else None

    ses_yol = PROJE_KOKU / "seslendirme" / f"{vid}.wav"
    kelimeler = _kelimeler(vid) if ses_yol.is_file() else []
    sozcukler = one_cikanlar(ses_oku(ses_yol), kelimeler) if kelimeler else []
    zamanlar = [o["t"] for o in olaylar]
    for s in sozcukler:
        s["bos"] = abs(en_yakin_fark(s["t"], zamanlar)) > ADAY_UZAK
    return {"vid": vid, "sureSn": sure, "muzik": muzik, "olaylar": olaylar, "sozcukler": sozcukler}


def rapor(r: dict[str, Any]) -> list[str]:
    m = r["muzik"]
    satirlar = [f"Dinleme raporu: {r['vid']} ({r['sureSn']:.2f} sn)"]
    if m["kaynak"] == "uretilen":
        satirlar.append(f"  Müzik: motor üretiyor, {m['bpm']:g} BPM (vuruşlar hesaptan kesin)")
    elif not m["belirgin"]:
        satirlar.append("  Müzik: hazır dosya, belirgin ve sabit vuruş bulunamadı; vuruş önerisi yok")
    else:
        satirlar.append(f"  Müzik: hazır dosya, {m['bpm']:.1f} BPM, ilk vuruş {m['vuruslar'][0]:.2f} sn (belirginlik {m['guven']:.1f})")
        if abs(m["bpm"] / m["planBpm"] - 1.0) > BPM_FARK:
            satirlar.append(f"  UYARI: ses.json bpm {m['planBpm']:g}, müzik {m['bpm']:.1f} ölçüldü; bpm değerini düzelt")
    if m["guclu"]:
        satirlar.append("  Müzik değişimi: " + ", ".join(f"{g['t']:.2f} sn {g['db']:+.0f} dB" for g in m["guclu"]))

    anlar = [o for o in r["olaylar"] if o["an"]]
    if anlar and m["belirgin"]:
        vurusta = sum(o["vurusFarki"] is not None and abs(o["vurusFarki"]) <= VURUSTA_SN for o in anlar)
        satirlar.append(f"  Vuruşa denk gelen an: {vurusta}/{len(anlar)} (öneri: npm run ses-oneri -- {r['vid']} --vurus)")
    if r["sozcukler"]:
        satirlar.append("  Öne çıkan sözcükler: " + ", ".join(f"{s['k'].strip('.,:;!?')} {s['t']:.2f}" for s in r["sozcukler"]))
        aday = sorted((s for s in r["sozcukler"] if s["bos"]), key=lambda s: -s["puan"])[:ADAY_EN_COK]
        if aday:
            satirlar.append("  Yakınında ses olayı olmayanlar: " + ", ".join(
                f"{s['k'].strip('.,:;!?')} {s['t']:.2f}" for s in sorted(aday, key=lambda s: s["t"])))
    satirlar.append("  Zamanlar video zamanıdır. Son karar kulağının.")
    return satirlar


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    parser = argparse.ArgumentParser(prog="ses_dinle.py", description="Müziği ve seslendirmeyi dinleyip vuruş ve vurgu raporu yazar.")
    parser.add_argument("vid", help="Video kimliği (src/videolar/<vid>)")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        r = dinle(str(args.vid))
        hedef = PROJE_KOKU / "cikti" / "denetim" / str(args.vid) / "dinle.json"
        hedef.parent.mkdir(parents=True, exist_ok=True)
        hedef.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n".join(rapor(r)))
        print(f"  Ayrıntı: {hedef}")
        return 0
    except ModuleNotFoundError as hata:
        print(f"HATA: {hata.name} kurulu değil. Çözüm: .venv\\Scripts\\python -m pip install -r araclar/gereksinim.txt", file=sys.stderr)
        return 1
    except Exception as hata:
        print(f"HATA: {' '.join(str(hata).split())}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
