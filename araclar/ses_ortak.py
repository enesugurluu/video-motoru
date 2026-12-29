"""Video motoru ses araçları için ortak numpy ses işleme modülü."""

from __future__ import annotations

import math
import struct
import sys
from pathlib import Path

import numpy as np

PROJE_KOKU = Path(__file__).resolve().parent.parent
ORNEK_HIZI = 48000

# ITU-R BS.1770-4 K-ağırlıklandırma katsayıları (48 kHz)
_K_PRE = (
    1.53512485958697,
    -2.69169618940638,
    1.19839281085285,
    1.0,
    -1.69065929318241,
    0.73248077421585,
)
_K_RLB = (
    1.0,
    -2.0,
    1.0,
    1.0,
    -1.99004745483398,
    0.99007225036621,
)


def utf8_konsol() -> None:
    """Windows konsolunda UTF-8 çıktıyı garanti altına alır."""
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            try:
                akis.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def lin_to_db(lin: float, taban: float = -120.0) -> float:
    if lin <= 0.0:
        return taban
    return float(20.0 * math.log10(lin))


def stereo_yap(veri: np.ndarray) -> np.ndarray:
    """Veriyi (N, 2) float64 stereo biçimine dönüştürür."""
    x = np.asarray(veri, dtype=np.float64)
    if x.ndim == 1:
        return np.column_stack([x, x])
    if x.shape[1] == 1:
        return np.repeat(x, 2, axis=1)
    if x.shape[1] == 2:
        return x
    return x[:, :2]


def wav_oku(yol: str | Path) -> tuple[np.ndarray, int]:
    """PCM (8/16/24/32-bit) ve IEEE float (32/64-bit) WAV dosyasını okur.

    Dönüş: (veri[(N, C) float64, -1..1], ornek_hizi)
    """
    p = Path(yol)
    if not p.is_file():
        raise FileNotFoundError(f"WAV dosyası bulunamadı: {p}")

    ham = p.read_bytes()
    if len(ham) < 12 or ham[:4] != b"RIFF" or ham[8:12] != b"WAVE":
        raise ValueError(f"Geçersiz WAV başlığı: {p}")

    pos = 12
    fmt_tag = None
    kanallar = 0
    sr = 0
    block_align = 0
    bit_derinligi = 0
    veri_bayt = None

    while pos + 8 <= len(ham):
        cid = ham[pos : pos + 4]
        cboyut = struct.unpack_from("<I", ham, pos + 4)[0]
        bas = pos + 8
        son = min(len(ham), bas + cboyut)
        parca = ham[bas:son]
        pos = bas + cboyut + (cboyut & 1)

        if cid == b"fmt ":
            if len(parca) < 16:
                raise ValueError(f"Bozuk WAV fmt bloğu: {p}")
            fmt_tag, kanallar, sr, _, block_align, bit_derinligi = struct.unpack_from(
                "<HHIIHH", parca, 0
            )
            if fmt_tag == 0xFFFE and len(parca) >= 40:
                fmt_tag = struct.unpack_from("<H", parca, 24)[0]
        elif cid == b"data":
            veri_bayt = parca

    if fmt_tag is None or veri_bayt is None or kanallar <= 0 or sr <= 0:
        raise ValueError(f"Eksik WAV verisi (fmt/data bulunamadı): {p}")

    cerceve = len(veri_bayt) // block_align if block_align > 0 else 0
    veri_bayt = veri_bayt[: cerceve * block_align]

    if fmt_tag == 1:  # PCM
        if bit_derinligi == 8:
            ornekler = (np.frombuffer(veri_bayt, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
        elif bit_derinligi == 16:
            ornekler = np.frombuffer(veri_bayt, dtype="<i2").astype(np.float64) / 32768.0
        elif bit_derinligi == 24:
            b = np.frombuffer(veri_bayt, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
            v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
            v = (v ^ 0x800000) - 0x800000
            ornekler = v.astype(np.float64) / 8388608.0
        elif bit_derinligi == 32:
            ornekler = np.frombuffer(veri_bayt, dtype="<i4").astype(np.float64) / 2147483648.0
        else:
            raise ValueError(f"Desteklenmeyen PCM bit derinliği ({bit_derinligi}): {p}")
    elif fmt_tag == 3:  # IEEE float
        if bit_derinligi == 32:
            ornekler = np.frombuffer(veri_bayt, dtype="<f4").astype(np.float64)
        elif bit_derinligi == 64:
            ornekler = np.frombuffer(veri_bayt, dtype="<f8").astype(np.float64)
        else:
            raise ValueError(f"Desteklenmeyen float bit derinliği ({bit_derinligi}): {p}")
    else:
        raise ValueError(f"Desteklenmeyen WAV biçim kodu ({fmt_tag}): {p}")

    return ornekler.reshape(-1, kanallar), int(sr)


def wav_yaz(yol: str | Path, veri: np.ndarray, sr: int = ORNEK_HIZI, bit: int = 16) -> None:
    """Float [-1, 1] dizisini 16/24-bit PCM ya da 32-bit IEEE float WAV olarak yazar."""
    p = Path(yol)
    p.parent.mkdir(parents=True, exist_ok=True)

    x = np.asarray(veri, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    x = np.ascontiguousarray(x)
    kanallar = x.shape[1]

    if bit == 16:
        fmt_tag = 1
        bayt_ornek = 2
        q = np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2")
        govde = q.tobytes()
    elif bit == 24:
        fmt_tag = 1
        bayt_ornek = 3
        q = np.clip(np.round(x * 8388607.0), -8388608, 8388607).astype("<i4")
        govde = q.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    elif bit == 32:
        fmt_tag = 3
        bayt_ornek = 4
        govde = x.astype("<f4").tobytes()
    else:
        raise ValueError(f"Desteklenmeyen çıkış bit derinliği: {bit} (16, 24 veya 32 olmalı)")

    block_align = kanallar * bayt_ornek
    byte_rate = sr * block_align
    veri_boyut = len(govde)
    pad = b"\x00" if (veri_boyut & 1) else b""
    riff_boyut = 36 + veri_boyut + len(pad)

    baslik = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        riff_boyut,
        b"WAVE",
        b"fmt ",
        16,
        fmt_tag,
        kanallar,
        sr,
        byte_rate,
        block_align,
        bit,
        b"data",
        veri_boyut,
    )
    with p.open("wb") as f:
        f.write(baslik)
        f.write(govde)
        if pad:
            f.write(pad)


def yeniden_ornekle(veri: np.ndarray, kaynak_sr: int, hedef_sr: int = ORNEK_HIZI) -> np.ndarray:
    """FFT tabanlı yüksek kaliteli yeniden örnekleme."""
    x = np.asarray(veri, dtype=np.float64)
    if kaynak_sr == hedef_sr or x.shape[0] == 0:
        return x.copy()

    n_in = x.shape[0]
    n_out = max(1, int(round(n_in * hedef_sr / kaynak_sr)))
    spec_in = np.fft.rfft(x, axis=0)
    n_bins_out = n_out // 2 + 1
    spec_out = np.zeros((n_bins_out,) + x.shape[1:], dtype=np.complex128)
    m = min(spec_in.shape[0], n_bins_out)
    spec_out[:m] = spec_in[:m]
    if n_out > n_in and n_in % 2 == 0:
        spec_out[n_in // 2] *= 0.5
    elif n_out < n_in and n_out % 2 == 0:
        spec_out[n_out // 2] = np.real(spec_out[n_out // 2])
    return np.fft.irfft(spec_out, n=n_out, axis=0) * (n_out / n_in)


# --- RBJ Biquad Filtreleri ---

def biquad_highpass(fc: float, sr: int = ORNEK_HIZI, q: float = 0.70710678) -> tuple[float, ...]:
    w0 = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    return ((1.0 + cw) / 2.0, -(1.0 + cw), (1.0 + cw) / 2.0, 1.0 + alpha, -2.0 * cw, 1.0 - alpha)


def biquad_lowpass(fc: float, sr: int = ORNEK_HIZI, q: float = 0.70710678) -> tuple[float, ...]:
    w0 = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    return ((1.0 - cw) / 2.0, 1.0 - cw, (1.0 - cw) / 2.0, 1.0 + alpha, -2.0 * cw, 1.0 - alpha)


def biquad_bandpass(fc: float, sr: int = ORNEK_HIZI, q: float = 1.0) -> tuple[float, ...]:
    w0 = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    return (alpha, 0.0, -alpha, 1.0 + alpha, -2.0 * cw, 1.0 - alpha)


def biquad_peaking(fc: float, sr: int = ORNEK_HIZI, db: float = 0.0, q: float = 1.0) -> tuple[float, ...]:
    w0 = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    a = 10.0 ** (db / 40.0)
    return (1.0 + alpha * a, -2.0 * cw, 1.0 - alpha * a, 1.0 + alpha / a, -2.0 * cw, 1.0 - alpha / a)


def biquad_highshelf(fc: float, sr: int = ORNEK_HIZI, db: float = 0.0, s: float = 1.0) -> tuple[float, ...]:
    w0 = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w0), math.sin(w0)
    a = 10.0 ** (db / 40.0)
    alpha = (sw / 2.0) * math.sqrt((a + 1.0 / a) * (1.0 / s - 1.0) + 2.0)
    sqa = 2.0 * math.sqrt(a) * alpha
    b0 = a * ((a + 1.0) + (a - 1.0) * cw + sqa)
    b1 = -2.0 * a * ((a - 1.0) + (a + 1.0) * cw)
    b2 = a * ((a + 1.0) + (a - 1.0) * cw - sqa)
    a0 = (a + 1.0) - (a - 1.0) * cw + sqa
    a1 = 2.0 * ((a - 1.0) - (a + 1.0) * cw)
    a2 = (a + 1.0) - (a - 1.0) * cw - sqa
    return (b0, b1, b2, a0, a1, a2)


def biquad_uygula(veri: np.ndarray, katsayilar: tuple[float, ...] | list[tuple[float, ...]]) -> np.ndarray:
    """Bir veya birden fazla nedensel biquad filtresini FFT üzerinden uygular."""
    x = np.asarray(veri, dtype=np.float64)
    if x.shape[0] == 0:
        return x.copy()

    if isinstance(katsayilar, tuple) and len(katsayilar) == 6 and not isinstance(katsayilar[0], (tuple, list)):
        zincir = [katsayilar]
    else:
        zincir = list(katsayilar)

    n = x.shape[0]
    pad = max(8192, min(n, 24000))
    n_fft = 1 << (n + pad - 1).bit_length()
    w = 2.0 * np.pi * np.fft.rfftfreq(n_fft, d=1.0)
    z1 = np.exp(-1j * w)
    z2 = z1 * z1

    h = np.ones_like(z1)
    for b0, b1, b2, a0, a1, a2 in zincir:
        h *= (b0 + b1 * z1 + b2 * z2) / (a0 + a1 * z1 + a2 * z2)

    if x.ndim == 2:
        h = h[:, None]

    spec = np.fft.rfft(x, n=n_fft, axis=0)
    return np.fft.irfft(spec * h, n=n_fft, axis=0)[:n]


# --- ITU-R BS.1770-4 LUFS & 4x True Peak ---

def lufs_olc(veri: np.ndarray, sr: int = ORNEK_HIZI) -> float:
    """ITU-R BS.1770-4 kapılı bütünleşik gürlük (LUFS) ölçümü."""
    x = np.asarray(veri, dtype=np.float64)
    if x.shape[0] == 0:
        return float("-inf")
    if x.ndim == 1:
        x = x[:, None]
    if sr != ORNEK_HIZI:
        x = yeniden_ornekle(x, sr, ORNEK_HIZI)
        sr = ORNEK_HIZI

    y = biquad_uygula(x, [_K_PRE, _K_RLB])
    n_kanal = y.shape[1]
    agirlik = np.ones(n_kanal, dtype=np.float64)
    if n_kanal >= 4:
        agirlik[3:] = 1.41

    guc = np.sum((y * y) * agirlik[None, :], axis=1)
    blok_uz = int(round(0.4 * sr))
    adim = int(round(0.1 * sr))

    if len(guc) < blok_uz:
        ort = float(np.mean(guc))
        return float("-inf") if ort <= 0.0 else float(-0.691 + 10.0 * math.log10(ort))

    cs = np.concatenate(([0.0], np.cumsum(guc)))
    baslar = np.arange(0, len(guc) - blok_uz + 1, adim)
    blok_guc = (cs[baslar + blok_uz] - cs[baslar]) / float(blok_uz)

    pozitif = blok_guc > 0.0
    if not np.any(pozitif):
        return float("-inf")

    blok_lufs = np.full_like(blok_guc, -np.inf)
    blok_lufs[pozitif] = -0.691 + 10.0 * np.log10(blok_guc[pozitif])

    # Mutlak kapı: -70 LUFS
    mutlak_maske = blok_lufs > -70.0
    if not np.any(mutlak_maske):
        return float("-inf")

    ort_mutlak = float(np.mean(blok_guc[mutlak_maske]))
    goreli_esik = -0.691 + 10.0 * math.log10(ort_mutlak) - 10.0

    # Göreli kapı: -10 LU
    goreli_maske = mutlak_maske & (blok_lufs > goreli_esik)
    if not np.any(goreli_maske):
        return float("-inf")

    ort_goreli = float(np.mean(blok_guc[goreli_maske]))
    return float(-0.691 + 10.0 * math.log10(ort_goreli))


def true_peak_zarf(veri: np.ndarray) -> np.ndarray:
    """4x çok-fazlı sinc ara değerleme ile örnek başına kanal üstü gerçek tepe zarfı."""
    x = np.asarray(veri, dtype=np.float64)
    if x.shape[0] == 0:
        return np.zeros(0, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]

    tepe = np.max(np.abs(x), axis=1)
    for faz in (1, 2, 3):
        idx = np.arange(-6, 6, dtype=np.float64) + (faz / 4.0)
        pencere = 0.5 * (1.0 + np.cos(np.pi * idx / 6.5))
        h = np.sinc(idx) * pencere
        h /= np.sum(h)
        for k in range(x.shape[1]):
            ara = np.convolve(x[:, k], h, mode="same")
            tepe = np.maximum(tepe, np.abs(ara))
    return tepe


def true_peak_db(veri: np.ndarray, sr: int = ORNEK_HIZI) -> float:
    """4x örneklemeli gerçek tepe (dBTP)."""
    del sr  # 4x aşırı örnekleme doğrudan giriş hızında uygulanır
    zarf = true_peak_zarf(veri)
    if zarf.size == 0:
        return -120.0
    return lin_to_db(float(np.max(zarf)))


def _kendi_sinama() -> int:
    utf8_konsol()
    t = np.arange(3 * ORNEK_HIZI, dtype=np.float64) / ORNEK_HIZI
    sinus = np.sin(2.0 * np.pi * 997.0 * t)
    lufs = lufs_olc(sinus, ORNEK_HIZI)
    tp = true_peak_db(sinus, ORNEK_HIZI)
    print(f"Öz-sınama (997 Hz, 0 dBFS, tek kanal): LUFS = {lufs:.2f} (hedef ~ -3.01), TP = {tp:.2f} dBTP")
    if abs(lufs - (-3.01)) > 0.15 or abs(tp - 0.0) > 0.15:
        print("HATA: Öz-sınama ölçümü beklenen aralık dışında.", file=sys.stderr)
        return 1
    print("Öz-sınama başarılı.")
    return 0


if __name__ == "__main__":
    sys.exit(_kendi_sinama())
