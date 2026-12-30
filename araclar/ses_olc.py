"""Bitmiş bir videoda sesin doğru yerde ve teknik olarak sağlam olup olmadığını ölçer.

Komut:
  ses_olc.py <vid>|hepsi [--mp4 YOL] [--miks YOL]
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parca
import ses_tasarim
import sfxwright_olcum
import yazi_ses
from ses_ortak import (
    ORNEK_HIZI,
    PROJE_KOKU,
    lufs_olc,
    stereo_yap,
    true_peak_db,
    utf8_konsol,
    wav_oku,
)

FPS = 30
SR = ORNEK_HIZI
KARE_W = 108
KARE_H = 192
LUFS_HEDEF = -14.0
LUFS_TOL = 0.7
EKRAN_MAKS_SATIR = 8
RAPOR_SON_NOT = "Bu ölçüm sesin güzel olduğunu göstermez; son karar kulağının."
_EG_KAYMALAR = np.arange(-12, 13, dtype=np.float64) / FPS


def _bulgu(duzey: str, metin: str, cozum: str | None = None) -> dict[str, Any]:
    return {"duzey": duzey, "metin": metin, "cozum": cozum}


def _mono(veri: np.ndarray) -> np.ndarray:
    x = np.asarray(veri, dtype=np.float64)
    if x.size == 0:
        return np.zeros(0, dtype=np.float64)
    if x.ndim == 1:
        return x
    return x.mean(axis=1)


def _json_temiz(deger: Any) -> Any:
    if isinstance(deger, dict):
        return {str(k): _json_temiz(v) for k, v in deger.items()}
    if isinstance(deger, (list, tuple)):
        return [_json_temiz(v) for v in deger]
    if isinstance(deger, (bool, np.bool_)):
        return bool(deger)
    if isinstance(deger, (np.floating, float)):
        v = float(deger)
        return v if math.isfinite(v) else None
    if isinstance(deger, (np.integer, int)):
        return int(deger)
    if isinstance(deger, np.ndarray):
        return _json_temiz(deger.tolist())
    return deger


def _stderr_ozet(veri: bytes) -> str:
    satirlar = [s for s in veri.decode("utf-8", errors="replace").splitlines() if s.strip()]
    return " | ".join(satirlar[-4:])


def mp4_ses_coz(mp4: Path) -> np.ndarray:
    """MP4 dosyasının sesini 48 kHz stereo float64 dizisine çözer."""
    yol = Path(mp4).resolve()
    if not yol.is_file():
        raise FileNotFoundError(f"MP4 dosyası bulunamadı: {yol}")
    ff = str(parca.FF / "ffmpeg.exe")
    r = subprocess.run(
        [ff, "-v", "error", "-i", str(yol), "-vn", "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", "-f", "wav", "-"],
        capture_output=True,
        cwd=parca.FF,
    )
    if r.returncode != 0:
        raise RuntimeError(f"MP4 sesi çözülemedi ({yol.name}): {_stderr_ozet(r.stderr)}")
    b = r.stdout
    i = b.find(b"data")
    if i < 0 or i + 8 > len(b):
        raise RuntimeError(f"MP4 ses verisi okunamadı ({yol.name}).")
    ham = b[i + 8 :]
    cerceve = len(ham) // 4
    if cerceve == 0:
        return np.zeros((0, 2), dtype=np.float64)
    return np.frombuffer(ham[: cerceve * 4], "<i2").reshape(-1, 2).astype(np.float64) / 32768.0


def kareleri_oku(mp4: Path) -> np.ndarray:
    """MP4 karelerini (n, 192, 108) uint8 gri dizi olarak okur."""
    yol = Path(mp4).resolve()
    if not yol.is_file():
        raise FileNotFoundError(f"MP4 dosyası bulunamadı: {yol}")
    ff = str(parca.FF / "ffmpeg.exe")
    r = subprocess.run(
        [
            ff,
            "-v",
            "error",
            "-i",
            str(yol),
            "-an",
            "-vf",
            f"scale={KARE_W}:{KARE_H}:flags=area,format=gray",
            "-fps_mode",
            "passthrough",
            "-c:v",
            "rawvideo",
            "-f",
            "image2pipe",
            "-",
        ],
        capture_output=True,
        cwd=parca.FF,
    )
    if r.returncode != 0:
        raise RuntimeError(f"MP4 kareleri okunamadı ({yol.name}): {_stderr_ozet(r.stderr)}")
    kare_boyut = KARE_H * KARE_W
    n = len(r.stdout) // kare_boyut
    if n == 0:
        return np.zeros((0, KARE_H, KARE_W), dtype=np.uint8)
    return np.frombuffer(r.stdout[: n * kare_boyut], dtype=np.uint8).reshape(n, KARE_H, KARE_W)


def gorsel_olaylar(kareler: np.ndarray) -> np.ndarray:
    """(n, 192, 108) uint8 karelerden görsel hareket başlangıç anlarını (saniye) döndürür."""
    if kareler.size == 0 or kareler.shape[0] < 3:
        return np.zeros(0, dtype=np.float64)
    egri = sfxwright_olcum.hareket_egrisi(kareler)
    olaylar = sfxwright_olcum.motion_events(egri, FPS)
    return np.asarray(olaylar, dtype=np.float64) / FPS


def xc(a: np.ndarray, b: np.ndarray, m: int = SR) -> tuple[int, float]:
    """İki tek kanallı sinyalin ±m örnek aralığında çapraz ilintisini hesaplar.

    b, a'ya göre geç ise lag artıdır.
    """
    m = max(1, min(int(m), len(a), len(b)))
    n = 1 << (len(a) + len(b)).bit_length()
    c = np.fft.irfft(np.conj(np.fft.rfft(a, n)) * np.fft.rfft(b, n), n)
    c = np.concatenate([c[-m:], c[: m + 1]])
    lag = int(np.argmax(np.abs(c))) - m
    payda = float(np.sqrt(float(np.dot(a, a)) * float(np.dot(b, b))))
    r = float(c.max() / payda) if payda > 0.0 else 0.0
    return lag, r


def _ortak_benzerlik(a: np.ndarray, b: np.ndarray, lag: int) -> float:
    """b'yi a'ya lag örnek kadar hizaladıktan sonra ortak bölümde normalize benzerliği verir."""
    if lag >= 0:
        uz = min(len(a), len(b) - lag)
        if uz <= 0:
            return 0.0
        ao = a[:uz]
        bo = b[lag : lag + uz]
    else:
        k = -lag
        uz = min(len(b), len(a) - k)
        if uz <= 0:
            return 0.0
        ao = a[k : k + uz]
        bo = b[:uz]
    payda = float(np.sqrt(float(np.dot(ao, ao)) * float(np.dot(bo, bo))))
    if payda <= 1e-18:
        return 0.0
    return float(np.dot(ao, bo) / payda)


def mp4_kaymasi(miks: np.ndarray, mp4: np.ndarray, vid: str = "") -> dict[str, Any]:
    """Ölçüm 1: MP4 sesinin mikse göre kaymasını (ms) ve benzerliğini (r) ölçer."""
    a = _mono(miks)
    b = _mono(mp4)
    bulgular: list[dict[str, Any]] = []

    if a.size == 0 or b.size == 0 or float(np.dot(a, a)) <= 1e-12 or float(np.dot(b, b)) <= 1e-12:
        bulgular.append(_bulgu("hata", "Ses sessiz"))
        return {"kayma_ms": None, "r": 0.0, "bulgular": bulgular}

    lag, _ = xc(a, b, SR)
    r = _ortak_benzerlik(a, b, lag)
    kayma_ms = lag / (SR / 1000.0)
    cozum = f"npm run parca -- ses {vid}" if vid else None

    if r < 0.95:
        bulgular.append(_bulgu("hata", "MP4'te eski ya da başka miks var", cozum))
        return {"kayma_ms": None, "r": round(r, 5), "bulgular": bulgular}

    if r < 0.995:
        bulgular.append(_bulgu("uyari", f"MP4 sesi miksten biraz farklı (r={r:.4f})", cozum))

    if abs(kayma_ms) > 33.4:
        yon = "geç" if kayma_ms > 0 else "erken"
        bulgular.append(_bulgu("hata", f"MP4 sesi mikse göre {abs(kayma_ms):.1f} ms {yon}", cozum))
    elif abs(kayma_ms) > 5.0:
        yon = "geç" if kayma_ms > 0 else "erken"
        bulgular.append(_bulgu("uyari", f"MP4 sesi mikse göre {abs(kayma_ms):.1f} ms {yon}", cozum))

    return {"kayma_ms": round(kayma_ms, 3), "r": round(r, 5), "bulgular": bulgular}


def olc(
    stem: np.ndarray,
    miks: np.ndarray,
    t: float,
    uz: float = 0.5,
    m: float = 0.25,
    off: float = 0.0,
) -> tuple[float, float]:
    """Tek bir efekt olayının miks içindeki kaymasını (ms) ve beyazlatılmış z skorunu ölçer."""
    a0 = max(0, int((t - 0.02) * SR))
    s = stem[a0 : a0 + int(uz * SR)]
    if s.size == 0 or float(np.dot(s, s)) <= 1e-18:
        return 0.0, 0.0

    b0 = a0 + int(off * SR)
    M = int(m * SR)
    lo = b0 - M
    seg = np.zeros(len(s) + 2 * M, dtype=np.float64)
    x0 = max(0, lo)
    x = miks[x0 : max(x0, b0 + len(s) + M)]
    if x.size > 0:
        seg[x0 - lo : x0 - lo + len(x)] = x
    if float(np.dot(seg, seg)) <= 1e-18:
        return 0.0, 0.0

    N = 1 << (len(seg) + len(s)).bit_length()
    Aa = np.fft.rfft(s, N)
    B = np.fft.rfft(seg, N)
    f = np.fft.rfftfreq(N, 1.0 / SR)
    W = (f > 60.0) & (f < 12000.0)
    P = np.convolve(np.abs(B) ** 2, np.ones(201, dtype=np.float64) / 201.0, "same") + 1e-9
    c = np.fft.irfft(np.conj(Aa) * B * W / P, N)[: 2 * M + 1]
    i = int(np.argmax(c))
    z = float(c[i] / (np.sqrt(float(np.mean(c ** 2))) + 1e-12))
    return (i - M) / (SR / 1000.0), z


def plan_uyumu(
    stem: np.ndarray,
    miks: np.ndarray,
    olaylar: list[dict[str, Any]],
    vid: str = "",
    seslendirmeli: bool = False,
) -> dict[str, Any]:
    """Ölçüm 2: Miks içindeki efektlerin ses planına göre doğru yerde olup olmadığını ölçer."""
    s_mono = _mono(stem)
    m_mono = _mono(miks)
    olcumler: list[dict[str, Any]] = []
    bulgular: list[dict[str, Any]] = []

    for o in olaylar:
        t = float(o["t"])
        efekt = str(o.get("efekt", ""))
        kayma_ms, z = olc(s_mono, m_mono, t)
        olcumler.append({
            "t": round(t, 3),
            "efekt": efekt,
            "kayma_ms": round(float(kayma_ms), 2),
            "z": round(float(z), 2),
        })

    bulundu = [x for x in olcumler if x["z"] >= 8.0 and abs(x["kayma_ms"]) <= 5.0]
    kaymis = [x for x in olcumler if x["z"] >= 8.0 and abs(x["kayma_ms"]) > 5.0]
    bulunamadi = [x for x in olcumler if x["z"] < 8.0]

    # Birbirine ±5 ms yakın en kalabalık kaymış ses kümesi
    en_iyi_kume: list[dict[str, Any]] = []
    for aday in kaymis:
        kume = [x for x in kaymis if abs(x["kayma_ms"] - aday["kayma_ms"]) <= 5.0]
        if (len(kume), sum(x["z"] for x in kume)) > (len(en_iyi_kume), sum(x["z"] for x in en_iyi_kume)):
            en_iyi_kume = kume

    toplu_kayma_ms: float | None = None
    toplu_hata = False
    kume_idleri: set[int] = set()
    if len(en_iyi_kume) >= 3 and len(en_iyi_kume) > len(bulundu):
        toplu_hata = True
        toplu_kayma_ms = round(float(np.median([x["kayma_ms"] for x in en_iyi_kume])), 1)
        yon = "geç" if toplu_kayma_ms > 0 else "erken"
        cozum = None
        if vid:
            ses_ek = f" --ses seslendirme/{vid}.wav" if seslendirmeli else ""
            cozum = f"npm run ses -- {vid}{ses_ek}, sonra npm run parca -- ses {vid}"
        bulgular.append(
            _bulgu("hata", f"Sesler plana göre {abs(toplu_kayma_ms):.0f} ms {yon}; miks eski", cozum)
        )
        kume_idleri = {id(x) for x in en_iyi_kume}

    for x in kaymis:
        if id(x) in kume_idleri:
            continue
        if x["z"] >= 15.0:
            yon = "geç" if x["kayma_ms"] > 0 else "erken"
            bulgular.append(
                _bulgu("uyari", f"{x['t']:.2f} sn'deki {x['efekt']} {abs(x['kayma_ms']):.0f} ms {yon}")
            )

    if not toplu_hata and len(olaylar) >= 5 and (len(bulundu) / len(olaylar)) < 0.25:
        cozum = None
        if vid:
            ses_ek = f" --ses seslendirme/{vid}.wav" if seslendirmeli else ""
            cozum = f"npm run ses -- {vid}{ses_ek}, sonra npm run parca -- ses {vid}"
        bulgular.append(_bulgu("uyari", "Plan olaylarının çoğu mikste bulunamadı; miks eski olabilir", cozum))

    if bulunamadi:
        bulgular.append(_bulgu("bilgi", f"{len(bulunamadi)} ses müziğin altında kaldığı için ölçülemedi"))

    return {
        "olaylar": olcumler,
        "bulundu": len(bulundu),
        "bulunamadi": len(bulunamadi),
        "toplu_kayma_ms": toplu_kayma_ms,
        "bulgular": bulgular,
    }


def _klavye_birlestir(olaylar: list[dict[str, Any]]) -> np.ndarray:
    """Ardışık 0.3 sn'den yakın klavye olaylarını ilk olayda birleştirip zaman dizisi döndürür."""
    sirali = sorted(olaylar, key=lambda o: float(o["t"]))
    sonuc: list[float] = []
    son_klavye: float | None = None
    for o in sirali:
        t = float(o["t"])
        if str(o.get("efekt", "")) == "klavye":
            if son_klavye is not None and (t - son_klavye) < 0.3:
                continue
            son_klavye = t
            sonuc.append(t)
        else:
            son_klavye = None
            sonuc.append(t)
    return np.asarray(sonuc, dtype=np.float64)


def eg(ev: np.ndarray, ts: np.ndarray) -> tuple[float, float, float, list[dict[str, float]]]:
    """Görüntü olayları ile plan olayları arasında gauss çekirdekli (-12..12 kare) kayma eğrisi.

    Dönen s_ms artıysa görüntü plandan sonradır (ses erkendir).
    """
    y = np.array(
        [
            float(np.mean(np.exp(-((np.abs(ev[None, :] - (ts[:, None] + s)).min(axis=1)) / 0.045) ** 2)))
            for s in _EG_KAYMALAR
        ],
        dtype=np.float64,
    )
    i = int(np.argmax(y))
    egri = [
        {"kayma_ms": round(float(-s * 1000.0), 1), "skor": round(float(v), 4)}
        for s, v in zip(_EG_KAYMALAR, y)
    ]
    return float(_EG_KAYMALAR[i] * 1000.0), float(y[i]), float(np.median(y)), egri


def gorsel_uyum(gorsel: np.ndarray, olaylar: list[dict[str, Any]]) -> dict[str, Any]:
    """Ölçüm 3: Görsel hareket anları ile ses planı arasındaki uyumu ölçer."""
    ev = np.asarray(gorsel, dtype=np.float64)
    ts = _klavye_birlestir(olaylar)
    bulgular: list[dict[str, Any]] = []

    if ev.size == 0 or ts.size < 8:
        bulgular.append(_bulgu("bilgi", "Görüntüyle karşılaştırma için yeterli işaret yok; karar verilemedi"))
        return {
            "kayma_ms": None,
            "tepe": 0.0,
            "ortanca": 0.0,
            "guvenli": False,
            "olay_sayisi": int(ts.size),
            "gorsel_olay_sayisi": int(ev.size),
            "egri": [],
            "bulgular": bulgular,
        }

    s_ms, tepe, ortanca, egri = eg(ev, ts)
    kayma_ms = -s_ms
    guvenli = (ts.size >= 8) and (tepe >= 0.35) and (tepe >= 3.0 * max(ortanca, 0.02))

    if not guvenli:
        bulgular.append(_bulgu("bilgi", "Görüntüyle karşılaştırma için yeterli işaret yok; karar verilemedi"))
    elif abs(kayma_ms) > 67.0:
        yon = "geç" if kayma_ms > 0 else "erken"
        bulgular.append(_bulgu("uyari", f"Ses planı görüntüye göre {abs(kayma_ms):.0f} ms {yon}"))

    return {
        "kayma_ms": round(kayma_ms, 1),
        "tepe": round(tepe, 4),
        "ortanca": round(ortanca, 4),
        "guvenli": bool(guvenli),
        "olay_sayisi": int(ts.size),
        "gorsel_olay_sayisi": int(ev.size),
        "egri": egri,
        "bulgular": bulgular,
    }


# --- TSX Yazı Hareketi Okuyucu ---

def _yorum_sil(kod: str) -> str:
    """JS/TSX kodundan tek satırlık ve çok satırlı yorumları stringleri koruyarak siler."""
    cikti: list[str] = []
    n = len(kod)
    i = 0
    tirnak: str | None = None
    while i < n:
        ch = kod[i]
        if tirnak is not None:
            cikti.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                cikti.append(kod[i])
            elif ch == tirnak or (ch == "\n" and tirnak != "`"):  # düz yazıdaki kesme işareti satırı aşmasın
                tirnak = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            tirnak = ch
            cikti.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n:
            nxt = kod[i + 1]
            if nxt == "/":
                i += 2
                while i < n and kod[i] != "\n":
                    i += 1
                continue
            if nxt == "*":
                i += 2
                while i + 1 < n and not (kod[i] == "*" and kod[i + 1] == "/"):
                    if kod[i] == "\n":
                        cikti.append("\n")
                    i += 1
                i += 2
                continue
        cikti.append(ch)
        i += 1
    return "".join(cikti)


def _etiket_oku(kod: str, bas: int) -> tuple[str, int, bool] | None:
    """<Ad ...> etiketinin özellik metnini, bitiş indeksini ve kendini kapatan olup olmadığını okur."""
    n = len(kod)
    i = bas
    # Etiket adını atla
    while i < n and kod[i] not in " \t\r\n/>":
        i += 1
    oz_bas = i
    derinlik = 0
    tirnak: str | None = None
    while i < n:
        ch = kod[i]
        if tirnak is not None:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == tirnak:
                tirnak = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            tirnak = ch
            i += 1
            continue
        if ch == "{":
            derinlik += 1
        elif ch == "}":
            derinlik = max(0, derinlik - 1)
        elif ch == ">" and derinlik == 0:
            oz = kod[oz_bas:i]
            kendini_kapatan = oz.rstrip().endswith("/")
            if kendini_kapatan:
                oz = oz.rstrip()[:-1]
            return oz, i + 1, kendini_kapatan
        i += 1
    return None


def _string_literal_coz(metin: str) -> str | None:
    """Tek bir sabit string literalini ('...' veya "...") çözer; değilse None döner."""
    s = metin.strip()
    if len(s) < 2 or s[0] not in ("'", '"') or s[-1] != s[0]:
        return None
    try:
        deger = ast.literal_eval(s)
    except Exception:
        return None
    return deger if isinstance(deger, str) else None


def _ozellikleri_ayristir(oz: str) -> dict[str, tuple[str, str]]:
    """JSX etiket özelliklerini {ad: (tip, deger)} biçiminde ayrıştırır."""
    sonuc: dict[str, tuple[str, str]] = {}
    n = len(oz)
    i = 0

    def _bosluk_atla() -> None:
        nonlocal i
        while i < n and oz[i] in " \t\r\n":
            i += 1

    while i < n:
        _bosluk_atla()
        if i >= n:
            break
        # {...spread} atla
        if oz[i] == "{":
            derinlik = 1
            i += 1
            tirnak: str | None = None
            while i < n and derinlik > 0:
                ch = oz[i]
                if tirnak is not None:
                    if ch == "\\" and i + 1 < n:
                        i += 2
                        continue
                    if ch == tirnak:
                        tirnak = None
                elif ch in ("'", '"', "`"):
                    tirnak = ch
                elif ch == "{":
                    derinlik += 1
                elif ch == "}":
                    derinlik -= 1
                i += 1
            continue

        ad_bas = i
        while i < n and (oz[i].isalnum() or oz[i] in "_-"):
            i += 1
        ad = oz[ad_bas:i]
        if not ad:
            i += 1
            continue

        _bosluk_atla()
        if i >= n or oz[i] != "=":
            sonuc[ad] = ("bool", "true")
            continue

        i += 1  # '=' atla
        _bosluk_atla()
        if i >= n:
            break

        if oz[i] in ("'", '"'):
            t = oz[i]
            j = i + 1
            while j < n:
                if oz[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if oz[j] == t:
                    break
                j += 1
            ham = oz[i : j + 1]
            cozulen = _string_literal_coz(ham)
            sonuc[ad] = ("str", cozulen if cozulen is not None else oz[i + 1 : j])
            i = j + 1
        elif oz[i] == "{":
            j = i + 1
            derinlik = 1
            tirnak = None
            while j < n and derinlik > 0:
                ch = oz[j]
                if tirnak is not None:
                    if ch == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if ch == tirnak:
                        tirnak = None
                elif ch in ("'", '"', "`"):
                    tirnak = ch
                elif ch == "{":
                    derinlik += 1
                elif ch == "}":
                    derinlik -= 1
                j += 1
            ic = oz[i + 1 : j - 1].strip()
            str_val = _string_literal_coz(ic)
            if str_val is not None:
                sonuc[ad] = ("str", str_val)
            else:
                sonuc[ad] = ("expr", ic)
            i = j
        else:
            j = i
            while j < n and oz[j] not in " \t\r\n":
                j += 1
            sonuc[ad] = ("expr", oz[i:j])
            i = j

    return sonuc


def _etiketleri_bul(kod: str, etiket_adi: str) -> list[tuple[int, int, str, bool]]:
    """Verilen JSX etiketinin tüm açılışlarını (bas, son, ozellikler, kendini_kapatan) döndürür."""
    desen = re.compile(rf"<{re.escape(etiket_adi)}(?=[\s/>])")
    sonuc: list[tuple[int, int, str, bool]] = []
    pos = 0
    while True:
        m = desen.search(kod, pos)
        if not m:
            break
        okunan = _etiket_oku(kod, m.start() + 1)
        if okunan is None:
            pos = m.end()
            continue
        oz, son, kapatan = okunan
        sonuc.append((m.start(), son, oz, kapatan))
        pos = son
    return sonuc


def yazi_anlari(klasor: Path) -> dict[str, Any]:
    """Video.tsx içindeki HareketliYazi bileşenlerinin sahne zamanlı anlarını okur."""
    klasor = Path(klasor)
    vid_yol = klasor / "Video.tsx"
    if not vid_yol.is_file():
        raise FileNotFoundError(f"Video.tsx bulunamadı: {vid_yol}")

    sabitler = parca.sabitleri_oku(klasor)
    kod = _yorum_sil(vid_yol.read_text(encoding="utf-8"))
    # Import satırlarını çıkar
    kod = "\n".join(s for s in kod.splitlines() if not re.match(r"^\s*import\b", s))

    # <Sahne ...> ... </Sahne> aralıklarını bul
    sahne_araliklari: list[tuple[int, int, float | None]] = []
    for bas, ic_bas, oz, kapatan in _etiketleri_bul(kod, "Sahne"):
        if kapatan:
            continue
        m_son = re.search(r"</Sahne\s*>", kod[ic_bas:])
        if not m_son:
            continue
        ic_son = ic_bas + m_son.start()
        oz_map = _ozellikleri_ayristir(oz)
        sahne_bas: float | None = None
        if "bas" in oz_map and oz_map["bas"][0] == "expr":
            try:
                sahne_bas = parca.ifade_coz(oz_map["bas"][1], sabitler)
            except parca.ParcaHata:
                sahne_bas = None
        sahne_araliklari.append((ic_bas, ic_son, sahne_bas))

    yazilar: list[dict[str, Any]] = []
    okunamayan = 0

    for bas, _son, oz, _kapatan in _etiketleri_bul(kod, "HareketliYazi"):
        bulunan_sahne: tuple[int, int, float | None] | None = None
        for aralik in sahne_araliklari:
            if aralik[0] <= bas < aralik[1]:
                bulunan_sahne = aralik
                break
        if bulunan_sahne is None or bulunan_sahne[2] is None:
            okunamayan += 1
            continue

        oz_map = _ozellikleri_ayristir(oz)
        tur_bilgi = oz_map.get("tur")
        if tur_bilgi is None or tur_bilgi[0] != "str" or tur_bilgi[1] not in yazi_ses.SURE:
            okunamayan += 1
            continue
        tur = tur_bilgi[1]

        if "bas" not in oz_map:
            yazi_bas = 0.0
        elif oz_map["bas"][0] == "expr":
            try:
                yazi_bas = parca.ifade_coz(oz_map["bas"][1], sabitler)
            except parca.ParcaHata:
                okunamayan += 1
                continue
        else:
            okunamayan += 1
            continue

        if "sure" not in oz_map:
            sure = float(yazi_ses.SURE[tur])
        elif oz_map["sure"][0] == "expr":
            try:
                sure = parca.ifade_coz(oz_map["sure"][1], sabitler)
            except parca.ParcaHata:
                okunamayan += 1
                continue
            if sure <= 0.0:
                okunamayan += 1
                continue
        else:
            okunamayan += 1
            continue

        yazilar.append({
            "tur": tur,
            "t": round(float(bulunan_sahne[2] + yazi_bas), 6),
            "sure": round(float(sure), 6),
        })

    return {"yazilar": yazilar, "okunamayan": okunamayan}


def yazi_eslestir(yazilar: list[dict[str, Any]], ham_olaylar: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Koddan okunan yazılar ile ham ses.json yazı olaylarını tür bazında zaman sırasıyla eşleştirir."""
    kod_gruplari: dict[str, list[dict[str, Any]]] = {}
    turler: list[str] = []
    for y in yazilar:
        tur = str(y["tur"])
        if tur not in kod_gruplari:
            kod_gruplari[tur] = []
            turler.append(tur)
        kod_gruplari[tur].append({
            "t": float(y["t"]),
            "sure": float(y.get("sure", yazi_ses.SURE.get(tur, 0.0))),
        })

    plan_gruplari: dict[str, list[dict[str, Any]]] = {}
    for sira, o in enumerate(ham_olaylar):
        if "yazi" not in o:
            continue
        tur = str(o["yazi"])
        if tur not in plan_gruplari:
            plan_gruplari[tur] = []
            if tur not in kod_gruplari:
                turler.append(tur)
        plan_gruplari[tur].append({
            "sira": sira,
            "t": float(o["t"]),
            "sure": float(o.get("sure", yazi_ses.SURE.get(tur, 0.0))),
        })

    sonuc: list[dict[str, Any]] = []
    for tur in turler:
        k_liste = sorted(kod_gruplari.get(tur, []), key=lambda x: x["t"])
        p_liste = sorted(plan_gruplari.get(tur, []), key=lambda x: x["t"])
        uz = max(len(k_liste), len(p_liste))
        for i in range(uz):
            k = k_liste[i] if i < len(k_liste) else None
            p = p_liste[i] if i < len(p_liste) else None
            sonuc.append({
                "sira": p["sira"] if p is not None else None,
                "tur": tur,
                "kod_t": k["t"] if k is not None else None,
                "plan_t": p["t"] if p is not None else None,
                "kod_sure": k["sure"] if k is not None else None,
                "plan_sure": p["sure"] if p is not None else None,
            })

    sonuc.sort(key=lambda x: x["kod_t"] if x["kod_t"] is not None else x["plan_t"])
    return sonuc


def yazi_uyumu(yazi_sonuc: dict[str, Any], ham_olaylar: list[dict[str, Any]]) -> dict[str, Any]:
    """Ölçüm 4: Video.tsx yazı hareketleri ile ham ses.json yazı olaylarını karşılaştırır."""
    yazilar = list(yazi_sonuc.get("yazilar", []))
    okunamayan = int(yazi_sonuc.get("okunamayan", 0))
    eslesmeler = yazi_eslestir(yazilar, ham_olaylar)
    bulgular: list[dict[str, Any]] = []

    for e in eslesmeler:
        tur = e["tur"]
        if e["plan_t"] is None:
            bulgular.append(_bulgu("uyari", f"{e['kod_t']:.2f} sn'deki '{tur}' yazısının ses.json'da karşılığı yok"))
        elif e["kod_t"] is None:
            bulgular.append(_bulgu("uyari", f"{e['plan_t']:.2f} sn'deki '{tur}' yazı olayının Video.tsx'te karşılığı yok"))
        else:
            fark_ms = (e["plan_t"] - e["kod_t"]) * 1000.0
            if abs(fark_ms) > 34.0:
                yon = "geç" if fark_ms > 0 else "erken"
                bulgular.append(_bulgu("uyari", f"{e['kod_t']:.2f} sn'deki '{tur}' yazı sesi {abs(fark_ms):.0f} ms {yon}"))
            if abs(e["plan_sure"] - e["kod_sure"]) > 0.034:
                bulgular.append(
                    _bulgu(
                        "uyari",
                        f"{e['kod_t']:.2f} sn'deki '{tur}' yazı süresi farklı (kod {e['kod_sure']:.2f} sn, plan {e['plan_sure']:.2f} sn)",
                    )
                )

    if okunamayan > 0:
        bulgular.append(_bulgu("bilgi", f"{okunamayan} yazı hareketi okunamadı"))

    return {"eslesmeler": eslesmeler, "okunamayan": okunamayan, "bulgular": bulgular}


def teknik_olc(mp4_ses: np.ndarray, kare_sayisi: int | None = None) -> dict[str, Any]:
    """Ölçüm 5, 6, 7: LUFS, True Peak, mono kaybı ve ses/görüntü süresi farkı."""
    x = stereo_yap(mp4_ses) if mp4_ses.size > 0 else np.zeros((0, 2), dtype=np.float64)
    bulgular: list[dict[str, Any]] = []

    lufs = lufs_olc(x, SR)
    tp = true_peak_db(x, SR)
    mono_kayip = sfxwright_olcum.mono_loss(x)
    ses_sure = len(x) / SR

    if not math.isfinite(lufs):
        bulgular.append(_bulgu("hata", "Ses yüksekliği ölçülemedi (sessiz)"))
    elif abs(lufs - LUFS_HEDEF) > LUFS_TOL:
        bulgular.append(_bulgu("hata", f"Ses yüksekliği hedef dışında: {lufs:.2f} LUFS (hedef -14.0 ±0.7)"))

    if tp > 0.0:
        bulgular.append(_bulgu("hata", f"Ses tepesi kırpılıyor: {tp:.2f} dBTP (> 0.0)"))
    elif tp > -1.0:
        bulgular.append(_bulgu("uyari", f"Ses tepesi yüksek: {tp:.2f} dBTP (> -1.0)"))

    if mono_kayip > 3.0:
        bulgular.append(_bulgu("uyari", f"Tek hoparlörde ses kaybı yüksek: {mono_kayip:.1f} dB (> 3.0 dB)"))

    video_sure: float | None = None
    sure_fark: float | None = None
    if kare_sayisi is not None:
        video_sure = kare_sayisi / FPS
        sure_fark = abs(ses_sure - video_sure)
        if sure_fark > 0.15:
            bulgular.append(
                _bulgu(
                    "hata",
                    f"Ses ve görüntü süresi uyuşmuyor: ses {ses_sure:.2f} sn, görüntü {video_sure:.2f} sn (fark {sure_fark:.2f} sn)",
                )
            )

    return {
        "lufs": round(lufs, 2) if math.isfinite(lufs) else None,
        "true_peak_db": round(tp, 2),
        "mono_kayip_db": round(mono_kayip, 2),
        "ses_sure_sn": round(ses_sure, 3),
        "video_sure_sn": round(video_sure, 3) if video_sure is not None else None,
        "sure_fark_sn": round(sure_fark, 3) if sure_fark is not None else None,
        "bulgular": bulgular,
    }


def video_olc(vid: str, mp4_yolu: Path | None = None, miks_yolu: Path | None = None) -> tuple[dict[str, Any], bool]:
    """Tek bir video için tüm ölçümleri çalıştırır; (rapor, hata_var_mi) döndürür."""
    bas_zaman = time.perf_counter()
    mp4 = Path(mp4_yolu) if mp4_yolu is not None else PROJE_KOKU / "cikti" / f"{vid}.mp4"
    miks_p = Path(miks_yolu) if miks_yolu is not None else PROJE_KOKU / "public" / "ses" / "miks" / f"{vid}.wav"
    klasor = PROJE_KOKU / "src" / "videolar" / vid
    seslendirmeli = (PROJE_KOKU / "seslendirme" / f"{vid}.wav").is_file()

    bulgular: list[dict[str, Any]] = []
    mp4_sonuc: dict[str, Any] = {}
    plan_sonuc: dict[str, Any] = {}
    gorsel_sonuc: dict[str, Any] = {}
    yazi_sonuc: dict[str, Any] = {}
    teknik_sonuc: dict[str, Any] = {}

    miks_ses: np.ndarray | None = None
    mp4_ses: np.ndarray | None = None
    kareler: np.ndarray | None = None

    try:
        miks_ham, miks_sr = wav_oku(miks_p)
        if miks_sr != SR:
            raise ValueError(f"Miks örnekleme hızı {SR} Hz olmalı (bulunan: {miks_sr} Hz)")
        miks_ses = stereo_yap(miks_ham)
    except Exception as e:
        bulgular.append(_bulgu("hata", f"Miks okunamadı: {e}"))

    try:
        mp4_ses = mp4_ses_coz(mp4)
    except Exception as e:
        bulgular.append(_bulgu("hata", f"MP4 sesi okunamadı: {e}"))

    try:
        kareler = kareleri_oku(mp4)
    except Exception as e:
        bulgular.append(_bulgu("hata", f"MP4 görüntüsü okunamadı: {e}"))

    # 1. MP4 sesinin kayması
    if miks_ses is not None and mp4_ses is not None:
        mp4_sonuc = mp4_kaymasi(miks_ses, mp4_ses, vid=vid)
        bulgular.extend(mp4_sonuc["bulgular"])

    # 2. Miksin plana uyması ve 3. Görüntü ile plan
    plan: dict[str, Any] | None = None
    try:
        plan = ses_tasarim.plan_oku(vid, seslendirmeli)
    except Exception as e:
        bulgular.append(_bulgu("hata", f"Ses planı okunamadı: {e}"))

    oncu_olaylar = [o for o in plan["olaylar"] if not o.get("katman")] if plan is not None else []
    if plan is not None and miks_ses is not None:
        try:
            toplam_ornek = int(round(float(plan["veri"]["sureSn"]) * SR))
            efekt_st, an_st = ses_tasarim.efekt_kanallari(plan, toplam_ornek, sr=SR)
            stem = efekt_st if an_st is None else efekt_st + an_st
            plan_sonuc = plan_uyumu(stem, miks_ses, oncu_olaylar, vid=vid, seslendirmeli=seslendirmeli)
            bulgular.extend(plan_sonuc["bulgular"])
        except Exception as e:
            bulgular.append(_bulgu("hata", f"Efekt kanalı oluşturulamadı: {e}"))

    if plan is not None and kareler is not None:
        ev = gorsel_olaylar(kareler)
        gorsel_olaylar_list = [{**o, "t": o["anT"]} if "anT" in o else o for o in oncu_olaylar]
        gorsel_sonuc = gorsel_uyum(ev, gorsel_olaylar_list)
        bulgular.extend(gorsel_sonuc["bulgular"])

    # 4. Yazı hareketi ile ses (ham ses.json, sahne zamanı)
    ham_json = klasor / "ses.json"
    vid_tsx = klasor / "Video.tsx"
    if ham_json.is_file() and vid_tsx.is_file():
        try:
            ham_veri = json.loads(ham_json.read_text(encoding="utf-8"))
            y_oku = yazi_anlari(klasor)
            yazi_sonuc = yazi_uyumu(y_oku, list(ham_veri.get("olaylar", [])))
            bulgular.extend(yazi_sonuc["bulgular"])
        except Exception as e:
            bulgular.append(_bulgu("hata", f"Yazı hareketi ölçülemedi: {e}"))

    # 5, 6, 7. Teknik ölçümler
    if mp4_ses is not None:
        kare_sayisi = int(kareler.shape[0]) if kareler is not None else None
        teknik_sonuc = teknik_olc(mp4_ses, kare_sayisi=kare_sayisi)
        bulgular.extend(teknik_sonuc["bulgular"])

    hata_var = any(b["duzey"] == "hata" for b in bulgular)
    uyari_var = any(b["duzey"] == "uyari" for b in bulgular)
    durum = "hata" if hata_var else ("uyari" if uyari_var else "tamam")

    rapor = {
        "vid": vid,
        "durum": durum,
        "olcum_suresi_sn": round(time.perf_counter() - bas_zaman, 2),
        "bulgular": bulgular,
        "mp4_kaymasi": {k: v for k, v in mp4_sonuc.items() if k != "bulgular"},
        "plan_uyumu": {k: v for k, v in plan_sonuc.items() if k != "bulgular"},
        "gorsel_uyum": {k: v for k, v in gorsel_sonuc.items() if k != "bulgular"},
        "yazi_uyumu": {k: v for k, v in yazi_sonuc.items() if k != "bulgular"},
        "teknik": {k: v for k, v in teknik_sonuc.items() if k != "bulgular"},
    }
    return rapor, hata_var


def _ozet_satiri(rapor: dict[str, Any]) -> str | None:
    if rapor["durum"] == "hata":
        return None
    kayma = rapor.get("mp4_kaymasi", {}).get("kayma_ms")
    if kayma is None:
        return None
    ms = "0 ms" if abs(kayma) < 0.5 else f"{kayma:+.1f} ms"
    if rapor["durum"] == "uyari":
        return f"Videodaki ses miksle aynı ({ms}); uyarılara bak."
    return f"Ses videoda doğru yerde ({ms})."


def _bulgu_satirlari(bulgular: list[dict[str, Any]]) -> list[str]:
    sira = {"hata": 0, "uyari": 1, "bilgi": 2}
    etiket = {"hata": "HATA: ", "uyari": "UYARI: ", "bilgi": ""}
    satirlar: list[str] = []
    for b in sorted(bulgular, key=lambda x: sira.get(x["duzey"], 3)):
        satir = f"{etiket.get(b['duzey'], '')}{b['metin']}"
        if b.get("cozum"):
            satir += f" -> {b['cozum']}"
        satirlar.append(satir)
    return satirlar


def _rapor_yaz(vid: str, rapor: dict[str, Any]) -> tuple[Path, Path]:
    hedef_klasor = PROJE_KOKU / "cikti" / "denetim" / vid
    hedef_klasor.mkdir(parents=True, exist_ok=True)
    json_yol = hedef_klasor / "ses.json"
    md_yol = hedef_klasor / "ses.md"

    json_yol.write_text(
        json.dumps(_json_temiz(rapor), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    satirlar = [f"# Ses Ölçümü: {vid}", ""]
    ozet = _ozet_satiri(rapor)
    if ozet:
        satirlar.append(ozet)
        satirlar.append("")

    bulgu_s = _bulgu_satirlari(rapor["bulgular"])
    if bulgu_s:
        satirlar.append("## Bulgular")
        for s in bulgu_s:
            satirlar.append(f"- {s}")
        satirlar.append("")

    t = rapor.get("teknik", {})
    m = rapor.get("mp4_kaymasi", {})
    g = rapor.get("gorsel_uyum", {})
    p = rapor.get("plan_uyumu", {})

    satirlar.append("## Sayılar")
    if m:
        satirlar.append(f"- MP4 kayması: {m.get('kayma_ms')} ms (r={m.get('r')})")
    if p:
        satirlar.append(f"- Plan uyumu: {p.get('bulundu', 0)} bulundu, {p.get('bulunamadi', 0)} ölçülemedi")
    if g:
        satirlar.append(
            f"- Görüntü uyumu: kayma={g.get('kayma_ms')} ms, tepe={g.get('tepe')}, ortanca={g.get('ortanca')}, güvenli={g.get('guvenli')}"
        )
    if t:
        satirlar.append(
            f"- Teknik: LUFS={t.get('lufs')}, TP={t.get('true_peak_db')} dBTP, mono kayıp={t.get('mono_kayip_db')} dB"
        )
        satirlar.append(
            f"- Süre: ses={t.get('ses_sure_sn')} sn, görüntü={t.get('video_sure_sn')} sn (fark {t.get('sure_fark_sn')} sn)"
        )
    satirlar.append(f"- Ölçüm süresi: {rapor.get('olcum_suresi_sn')} sn")
    satirlar.append("")
    satirlar.append(RAPOR_SON_NOT)
    satirlar.append("")

    md_yol.write_text("\n".join(satirlar), encoding="utf-8")
    return md_yol, json_yol


def _ekrana_yaz(vid: str, rapor: dict[str, Any], md_yol: Path) -> None:
    satirlar = [vid]
    ozet = _ozet_satiri(rapor)
    if ozet:
        satirlar.append(ozet)
    satirlar.extend(_bulgu_satirlari(rapor["bulgular"]))

    if len(satirlar) > EKRAN_MAKS_SATIR:
        kalan = len(satirlar) - (EKRAN_MAKS_SATIR - 1)
        satirlar = satirlar[: EKRAN_MAKS_SATIR - 1]
        satirlar.append(f"… {kalan} satır daha: {md_yol}")

    for s in satirlar:
        print(s)


def _arguman_ayristir(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ses_olc.py",
        description="Bitmiş videoda ses senkronunu ve teknik sağlamlığı ölçer.",
    )
    parser.add_argument("hedef", help="Video kimliği veya 'hepsi'")
    parser.add_argument("--mp4", dest="mp4_yolu", default=None, help="Özel MP4 yolu")
    parser.add_argument("--miks", dest="miks_yolu", default=None, help="Özel miks WAV yolu")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    args = _arguman_ayristir(sys.argv[1:] if argv is None else argv)

    if args.hedef == "hepsi":
        miks_klasor = PROJE_KOKU / "public" / "ses" / "miks"
        cikti_klasor = PROJE_KOKU / "cikti"
        videolar = sorted(
            p.stem
            for p in miks_klasor.glob("*.wav")
            if (cikti_klasor / f"{p.stem}.mp4").is_file()
        )
        if not videolar:
            print("HATA: Ölçülecek video bulunamadı (public/ses/miks/*.wav ve cikti/<vid>.mp4).", file=sys.stderr)
            return 1
        genel_hata = False
        with ProcessPoolExecutor(min(4, len(videolar))) as havuz:
            sonuclar = list(havuz.map(video_olc, videolar))
        for vid, (rapor, hata_var) in zip(videolar, sonuclar):
            md_yol, _ = _rapor_yaz(vid, rapor)
            _ekrana_yaz(vid, rapor, md_yol)
            if hata_var:
                genel_hata = True
        return 1 if genel_hata else 0

    vid = str(args.hedef)
    mp4_yolu = Path(args.mp4_yolu) if args.mp4_yolu else None
    miks_yolu = Path(args.miks_yolu) if args.miks_yolu else None
    rapor, hata_var = video_olc(vid, mp4_yolu=mp4_yolu, miks_yolu=miks_yolu)
    md_yol, _ = _rapor_yaz(vid, rapor)
    _ekrana_yaz(vid, rapor, md_yol)
    return 1 if hata_var else 0


if __name__ == "__main__":
    sys.exit(main())
