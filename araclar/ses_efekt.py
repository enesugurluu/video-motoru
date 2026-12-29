"""Profesyonel prosedürel ses efektleri ve ortak sentez/DSP araçları (48 kHz stereo)."""

from __future__ import annotations

import math
from typing import Callable

import numpy as np

from ses_ortak import (
    ORNEK_HIZI,
    biquad_bandpass,
    biquad_highpass,
    biquad_highshelf,
    biquad_lowpass,
    biquad_uygula,
    db_to_lin,
    stereo_yap,
)

EFEKT_ADLARI: tuple[str, ...] = (
    "vurus",
    "kesik",
    "whoosh",
    "whoosh_uzun",
    "tik",
    "pop",
    "riser",
    "dusus",
    "damga",
    "fren",
    "para",
    "glitch",
    "uyari",
    "klavye",
    "saat",
    "imza",
)


# ---------------------------------------------------------------------------
# Ortak Vektörel DSP & Sentez Yardımcıları (ses_muzik.py ile paylaşılır)
# ---------------------------------------------------------------------------


def gecis_uygula(
    x: np.ndarray,
    giris_ms: float = 3.0,
    cikis_ms: float = 8.0,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """Tıklama önleyici yükseltilmiş kosinüs giriş/çıkış rampaları uygular."""
    y = np.asarray(x, dtype=np.float64).copy()
    n = y.shape[0]
    if n == 0:
        return y
    n_in = min(n // 2, int(round(giris_ms * 1e-3 * sr)))
    n_out = min(n // 2, int(round(cikis_ms * 1e-3 * sr)))
    if n_in > 0:
        r = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, n_in)))
        if y.ndim == 2:
            y[:n_in] *= r[:, None]
        else:
            y[:n_in] *= r
    if n_out > 0:
        r = 0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, n_out)))
        if y.ndim == 2:
            y[-n_out:] *= r[:, None]
        else:
            y[-n_out:] *= r
    return y


def pan_uygula(x: np.ndarray, pan: float | np.ndarray) -> np.ndarray:
    """Sabit güçlü (constant-power) stereo pan (-1 sol, 0 orta, +1 sağ)."""
    arr = np.asarray(x, dtype=np.float64)
    p = np.clip(np.asarray(pan, dtype=np.float64), -1.0, 1.0)
    aci = (p + 1.0) * (0.25 * math.pi)
    g_sol = np.cos(aci)
    g_sag = np.sin(aci)
    if arr.ndim == 1:
        return np.column_stack([arr * g_sol, arr * g_sag])
    # Stereo girişte pan dengesi (orta konumda birlik kazanç için sqrt(2) ölçekli)
    olcek = math.sqrt(2.0)
    return np.column_stack([arr[:, 0] * g_sol * olcek, arr[:, 1] * g_sag * olcek])


def stereo_gurultu(
    rng: np.random.Generator, n: int, genislik: float = 0.45
) -> np.ndarray:
    """Korele orta + yan bileşenli kontrollü stereo gürültü."""
    orta = rng.standard_normal(n)
    yan = rng.standard_normal(n) * float(genislik)
    return np.column_stack([orta + yan, orta - yan]) * (1.0 / math.sqrt(1.0 + genislik * genislik))


def alt_bas_doygunluk(
    x: np.ndarray,
    drive: float = 2.1,
    asym: float = 0.22,
    karisim: float = 0.72,
) -> np.ndarray:
    """Alt baslarda 2. (asimetrik) ve 3. (simetrik) harmonik doygunluk üretir.

    Telefon hoparlörlerinde (150 Hz altı yok) alt bas gövdesini duyulur kılar.
    """
    g = np.asarray(x, dtype=np.float64)
    d = max(0.2, float(drive))
    a = float(asym)
    doygun = np.tanh(d * g + a) - math.tanh(a)
    doygun /= max(1e-6, math.tanh(d))
    y = (1.0 - karisim) * g + karisim * doygun
    if y.ndim == 1:
        return y - np.mean(y)
    return y - np.mean(y, axis=0, keepdims=True)


def yumusak_doygunluk(x: np.ndarray, drive: float = 1.4) -> np.ndarray:
    """Şeffaf simetrik analog doygunluk."""
    g = np.asarray(x, dtype=np.float64)
    d = max(0.1, float(drive))
    return np.tanh(d * g) / d


def zamanla_filtre(
    x: np.ndarray,
    fc_fn: Callable[[np.ndarray], np.ndarray],
    q_fn: Callable[[np.ndarray], np.ndarray] | float = 1.4,
    tur: str = "bandpass",
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """STFT tabanlı tam vektörel zamanla değişen RBJ biquad filtresi (döngüsüz OLA).

    tur: 'bandpass' | 'lowpass' | 'highpass'
    """
    st = stereo_yap(x)
    n = st.shape[0]
    if n == 0:
        return st.copy()

    win_len = 512
    hop = 128  # %75 örtüşme -> periyodik Hann toplamı tam 2.0
    n_fft = 1024  # 8 * hop, filtre kuyruğu taşmasını engeller

    pad_l = win_len
    n_min = n + 2 * win_len
    extra = (hop - ((n_min - win_len) % hop)) % hop
    xp = np.pad(st, ((pad_l, win_len + extra), (0, 0)), mode="constant")

    # (n_frames, 2, win_len)
    cerceveler = np.lib.stride_tricks.sliding_window_view(xp, win_len, axis=0)[::hop]
    n_frames = cerceveler.shape[0]

    win = 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(win_len, dtype=np.float64) / win_len)
    merkez = (np.arange(n_frames, dtype=np.float64) * hop - pad_l + 0.5 * win_len) / max(1, n)
    u = np.clip(merkez, 0.0, 1.0)

    fc = np.clip(np.asarray(fc_fn(u), dtype=np.float64), 28.0, sr * 0.44)
    if callable(q_fn):
        q = np.clip(np.asarray(q_fn(u), dtype=np.float64), 0.35, 14.0)
    else:
        q = np.full(n_frames, max(0.35, min(14.0, float(q_fn))), dtype=np.float64)

    w = 2.0 * np.pi * np.fft.rfftfreq(n_fft, d=1.0)
    z1 = np.exp(-1j * w)[None, :]
    z2 = z1 * z1

    w0 = (2.0 * np.pi * fc / sr)[:, None]
    cw = np.cos(w0)
    sw = np.sin(w0)
    alpha = sw / (2.0 * q[:, None])

    if tur == "bandpass":
        b0 = alpha
        b1 = np.zeros_like(alpha)
        b2 = -alpha
    elif tur == "lowpass":
        b0 = (1.0 - cw) * 0.5
        b1 = 1.0 - cw
        b2 = b0
    elif tur == "highpass":
        b0 = (1.0 + cw) * 0.5
        b1 = -(1.0 + cw)
        b2 = b0
    else:
        raise ValueError(f"Desteklenmeyen filtre türü: {tur}")

    a0 = 1.0 + alpha
    a1 = -2.0 * cw
    a2 = 1.0 - alpha

    h = (b0 + b1 * z1 + b2 * z2) / (a0 + a1 * z1 + a2 * z2)
    spec = np.fft.rfft(cerceveler * win[None, None, :], n=n_fft, axis=-1)
    cikti_cer = np.fft.irfft(spec * h[:, None, :], n=n_fft, axis=-1)

    # 8-fazlı vektörel örtüşme-toplama (n_fft == 8 * hop)
    of = np.transpose(cikti_cer, (0, 2, 1))  # (n_frames, 1024, 2)
    y = np.zeros(((n_frames + 7) * hop, 2), dtype=np.float64)
    for k in range(8):
        blok = of[:, k * hop : (k + 1) * hop, :].reshape(n_frames * hop, 2)
        y[k * hop : (n_frames + k) * hop] += blok

    return y[pad_l : pad_l + n] * 0.5


def oda_reverb_ir(
    rng: np.random.Generator,
    sure_sn: float = 0.85,
    rt60_alt: float = 0.90,
    rt60_orta: float = 0.62,
    rt60_ust: float = 0.30,
    on_gecikme_ms: float = 12.0,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """Frekans bağımlı sönümlü, erken yansımalı stereo oda dürtü yanıtı (birim enerji)."""
    n = max(128, int(round(sure_sn * sr)))
    t = np.arange(n, dtype=np.float64) / sr

    ham = rng.standard_normal((n, 2))
    alt = biquad_uygula(ham, [biquad_highpass(170.0, sr), biquad_lowpass(950.0, sr)])
    orta = biquad_uygula(ham, biquad_bandpass(1900.0, sr, q=0.65))
    ust = biquad_uygula(ham, [biquad_highpass(3400.0, sr), biquad_lowpass(10500.0, sr)])

    e_alt = np.exp(-6.9078 * t / max(0.05, rt60_alt))
    e_orta = np.exp(-6.9078 * t / max(0.05, rt60_orta))
    e_ust = np.exp(-6.9078 * t / max(0.04, rt60_ust))

    on_sn = max(0.0, on_gecikme_ms * 1e-3)
    acilis = np.where(t >= on_sn, 1.0 - np.exp(-np.maximum(0.0, t - on_sn) / 0.014), 0.0)
    kuyruk = (alt * e_alt[:, None] * 0.85 + orta * e_orta[:, None] * 1.0 + ust * e_ust[:, None] * 0.55) * acilis[:, None]

    # Erken oda yansımaları (10-58 ms arası doğal stereo dağılım)
    erken = np.zeros((n, 2), dtype=np.float64)
    er_zamanlar = [0.009, 0.014, 0.019, 0.024, 0.031, 0.037, 0.044, 0.053, 0.061]
    er_panlar = [-0.65, 0.55, -0.35, 0.72, -0.58, 0.30, -0.70, 0.62, -0.25]
    for i, (ez, ep) in enumerate(zip(er_zamanlar, er_panlar)):
        idx = int(round((ez + rng.uniform(-0.0012, 0.0012)) * sr))
        if 1 <= idx < n - 8:
            kaz = (0.68 ** (i * 0.45)) * (1.0 if i % 2 == 0 else -1.0)
            aci = (ep + 1.0) * 0.25 * math.pi
            erken[idx, 0] += kaz * math.cos(aci)
            erken[idx, 1] += kaz * math.sin(aci)
    erken = biquad_uygula(erken, [biquad_highpass(220.0, sr), biquad_lowpass(5200.0, sr)])

    ir = kuyruk + erken * 0.45
    ir = gecis_uygula(ir, giris_ms=1.0, cikis_ms=35.0, sr=sr)
    enerji = math.sqrt(float(np.sum(ir * ir)) * 0.5)
    if enerji > 1e-12:
        ir /= enerji
    return ir


def fft_konvolusyon(x: np.ndarray, ir: np.ndarray) -> np.ndarray:
    """Hızlı stereo FFT konvolüsyonu (giriş uzunluğunu korur)."""
    st = stereo_yap(x)
    h = stereo_yap(ir)
    n = st.shape[0]
    m = h.shape[0]
    if n == 0 or m == 0:
        return np.zeros((n, 2), dtype=np.float64)
    n_fft = 1 << (n + m - 1).bit_length()
    y = np.fft.irfft(
        np.fft.rfft(st, n=n_fft, axis=0) * np.fft.rfft(h, n=n_fft, axis=0),
        n=n_fft,
        axis=0,
    )[:n]
    return y


def karplus_strong(
    frek: float,
    sure_sn: float,
    rng: np.random.Generator,
    sonum: float = 0.994,
    parlaklik: float = 0.55,
    vurgu_konum: float = 0.22,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """Blok-vektörel, tam akortlu Karplus-Strong telli sentez (mono)."""
    n_hedef = max(1, int(round(sure_sn * sr)))
    f0 = max(28.0, min(float(frek), sr * 0.22))
    p_tam = sr / f0
    uz = max(8, int(round(p_tam)))
    a = float(np.clip(parlaklik, 0.12, 0.94))
    g = float(np.clip(sonum, 0.90, 0.9996))

    # 1-kutumlu sönümleme filtresinin faz gecikmesi (1 - a) örnek ekler
    oran = (uz + (1.0 - a)) / p_tam
    n_ham = max(uz * 2, int(math.ceil(n_hedef * oran)) + uz)
    n_periyot = (n_ham + uz - 1) // uz

    # Pena/parmak vurgu konumlu tarak-filtreli uyarma darbesi
    uyarma = rng.standard_normal(uz)
    tarak = max(1, min(uz - 1, int(round(uz * np.clip(vurgu_konum, 0.05, 0.45)))))
    uyarma = uyarma - 0.85 * np.roll(uyarma, tarak)
    # Hafif sıcaklık yumuşatması
    yumusak = 0.25 * np.roll(uyarma, -1) + 0.50 * uyarma + 0.25 * np.roll(uyarma, 1)
    uyarma = (0.35 + 0.65 * a) * uyarma + (0.65 - 0.65 * a) * yumusak
    uyarma -= np.mean(uyarma)

    cikti = np.empty((n_periyot, uz), dtype=np.float64)
    buf = uyarma.copy()
    onceki_son = 0.0
    kaydir = np.empty(uz, dtype=np.float64)
    for m in range(n_periyot):
        cikti[m] = buf
        kaydir[0] = onceki_son
        kaydir[1:] = buf[:-1]
        onceki_son = float(buf[-1])
        buf = g * (a * buf + (1.0 - a) * kaydir)

    ham = cikti.ravel()
    idx = np.arange(n_hedef, dtype=np.float64) * oran
    sonuc = np.interp(idx, np.arange(ham.size, dtype=np.float64), ham)
    sonuc -= np.mean(sonuc)
    tepe = float(np.max(np.abs(sonuc)))
    if tepe > 1e-12:
        sonuc /= tepe
    return gecis_uygula(sonuc, giris_ms=1.5, cikis_ms=min(18.0, sure_sn * 250.0), sr=sr)


def bant_sinirli_testere(
    frek: float | np.ndarray,
    sure_sn: float,
    sr: int = ORNEK_HIZI,
    parlaklik_tau: float | None = None,
    taban_parlaklik: float = 0.15,
    faz0: float = 0.0,
    maks_harmonik: int = 20,
) -> np.ndarray:
    """Örtüşmesiz (Lanczos sigma) bant sınırlı testere; isteğe bağlı harmonik zarfıyla."""
    n = max(1, int(round(sure_sn * sr)))
    t = np.arange(n, dtype=np.float64) / sr
    if np.ndim(frek) == 0:
        f_maks = float(frek)
        faz = 2.0 * np.pi * f_maks * t + faz0
    else:
        f_dizi = np.asarray(frek, dtype=np.float64)
        f_maks = float(np.max(f_dizi))
        faz = 2.0 * np.pi * np.cumsum(f_dizi) / sr + faz0

    nyq_sinir = max(1, int((0.40 * sr) / max(20.0, f_maks)))
    k_maks = max(1, min(int(maks_harmonik), nyq_sinir))

    y = np.zeros(n, dtype=np.float64)
    for k in range(1, k_maks + 1):
        # Lanczos sigma faktörü Gibbs çınlamasını azaltır
        sigma = math.sin(math.pi * k / (k_maks + 1)) / (math.pi * k / (k_maks + 1))
        katsayi = (2.0 / math.pi) * ((-1.0) ** (k + 1)) * sigma / float(k)
        if parlaklik_tau is not None and k > 1:
            tau_k = max(0.008, parlaklik_tau / (1.0 + 0.55 * (k - 1)))
            zarf_k = taban_parlaklik + (1.0 - taban_parlaklik) * np.exp(-t / tau_k)
            y += katsayi * zarf_k * np.sin(k * faz)
        else:
            y += katsayi * np.sin(k * faz)
    return y


def _efekt_sonlandir(
    x: np.ndarray,
    hedef_db: float = -3.0,
    giris_ms: float = 2.0,
    cikis_ms: float = 10.0,
    hpf_hz: float = 26.0,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """DC temizliği, klik-siz uçlar ve dengeli tepe seviyesi."""
    y = stereo_yap(x)
    y = y - np.mean(y, axis=0, keepdims=True)
    if hpf_hz > 0.0:
        y = biquad_uygula(y, biquad_highpass(hpf_hz, sr, q=0.70710678))
    y = gecis_uygula(y, giris_ms=giris_ms, cikis_ms=cikis_ms, sr=sr)
    tepe = float(np.max(np.abs(y)))
    hedef = db_to_lin(hedef_db)
    if tepe > 1e-12:
        y *= hedef / tepe
    return y


# ---------------------------------------------------------------------------
# 16 Profesyonel Ses Efekti
# ---------------------------------------------------------------------------


def _vurus_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Sinematik darbe: alçalan alt bas (2.+3. harm) + orta gövde + transient + kısa oda kuyruğu."""
    sure = 0.92
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    perde = float(rng.uniform(0.95, 1.05))
    pan = float(rng.uniform(-0.08, 0.08))

    # 1) Alçalan alt bas (118 Hz -> 39 Hz) + 2. ve 3. harmonik doygunluk
    f_alt = (39.0 + 79.0 * np.exp(-t / 0.055) + 45.0 * np.exp(-t / 0.008)) * perde
    faz_alt = 2.0 * np.pi * np.cumsum(f_alt) / sr
    env_alt = (1.0 - np.exp(-t / 0.003)) * np.exp(-t / 0.24)
    alt = (
        0.78 * np.sin(faz_alt)
        + 0.26 * np.sin(2.0 * faz_alt) * np.exp(-t / 0.16)
        + 0.14 * np.sin(3.0 * faz_alt) * np.exp(-t / 0.11)
    ) * env_alt
    alt = alt_bas_doygunluk(alt, drive=2.3, asym=0.24, karisim=0.78)

    # 2) Orta gövde (telefon hoparlöründe göğüs vuruşu: 155-320 Hz)
    f_orta = (155.0 + 170.0 * np.exp(-t / 0.022)) * perde
    faz_orta = 2.0 * np.pi * np.cumsum(f_orta) / sr
    govde = np.sin(faz_orta) * (1.0 - np.exp(-t / 0.002)) * np.exp(-t / 0.075)
    govde_gur = stereo_gurultu(rng, n, genislik=0.35)
    govde_gur = biquad_uygula(govde_gur, biquad_bandpass(420.0 * perde, sr, q=0.9))
    govde_gur *= np.exp(-t / 0.042)[:, None]

    # 3) Kısa keskin transient (1.6-4.5 kHz vurgu)
    tr_gur = stereo_gurultu(rng, n, genislik=0.55)
    tr = biquad_uygula(tr_gur, [biquad_highpass(1500.0, sr), biquad_lowpass(5500.0, sr)])
    tr *= ((1.0 - np.exp(-t / 0.0007)) * np.exp(-t / 0.009))[:, None]

    kuru = pan_uygula(alt * 1.05 + govde * 0.62, pan * 0.4) + govde_gur * 0.55 + pan_uygula(tr * 0.72, pan)

    # 4) Kısa sinematik oda kuyruğu
    ir = oda_reverb_ir(rng, sure_sn=0.55, rt60_alt=0.52, rt60_orta=0.36, rt60_ust=0.18, on_gecikme_ms=10.0, sr=sr)
    oda = fft_konvolusyon(kuru, ir)
    oda = biquad_uygula(oda, biquad_lowpass(2400.0, sr))
    toplam = kuru + oda * 0.42
    return _efekt_sonlandir(toplam, hedef_db=-2.5, giris_ms=1.2, cikis_ms=35.0, sr=sr)


def _kesik_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Makas/kâğıt kesiği: iki hızlı metalik-kâğıtsı parlak geçiş, stereo soldan sağa."""
    sure = 0.30
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    perde = float(rng.uniform(0.95, 1.06))
    pan_kayma = float(rng.uniform(-0.08, 0.08))

    toplam = np.zeros((n, 2), dtype=np.float64)
    # İki hızlı bıçak/kâğıt kesiği (ilk daha hacimli, ikinci daha keskin ve sağda)
    darbeler = [
        (0.004, 0.105, -0.58 + pan_kayma, 0.12 + pan_kayma, 0.92, 1.00),
        (0.072, 0.115, -0.08 + pan_kayma, 0.72 + pan_kayma, 1.08, 1.14),
    ]
    for bas_sn, uz_sn, pan0, pan1, guc, parlak in darbeler:
        bas = int(round(bas_sn * sr))
        m = min(n - bas, int(round(uz_sn * sr)))
        if m <= 16:
            continue
        ts = np.arange(m, dtype=np.float64) / sr
        u = ts / max(1e-6, uz_sn)

        # Kâğıtsı parlak kesik gürültüsü (yukarı süpüren bant geçiren)
        gur = stereo_gurultu(rng, m, genislik=0.50)
        kagit = zamanla_filtre(
            gur,
            fc_fn=lambda x, p=perde * parlak: (1800.0 + 4600.0 * (x ** 0.75)) * p,
            q_fn=lambda x: 1.5 + 1.8 * x,
            tur="bandpass",
            sr=sr,
        )
        kagit_zarf = (1.0 - np.exp(-ts / 0.0025)) * np.exp(-ts / (uz_sn * 0.34))
        kagit *= kagit_zarf[:, None]

        # Metalik makas bıçağı sürtünme kısmi sesleri
        f_tab = 2850.0 * perde * parlak
        kayma = 1.0 + 0.18 * (u ** 1.2)
        metal = np.zeros(m, dtype=np.float64)
        for oran, amp, tau in ((1.0, 0.45, 0.028), (1.63, 0.35, 0.022), (2.37, 0.28, 0.017), (3.19, 0.18, 0.013)):
            faz = 2.0 * np.pi * np.cumsum(f_tab * oran * kayma) / sr
            metal += amp * np.sin(faz) * np.exp(-ts / tau)
        metal *= (1.0 - np.exp(-ts / 0.0012))

        # Sıkı orta gövde kesim dokusu (telefon için 700-1400 Hz)
        govde = biquad_uygula(gur, biquad_bandpass(950.0 * perde, sr, q=1.4)) * np.exp(-ts / 0.018)[:, None]

        pan_dizi = np.linspace(pan0, pan1, m)
        parca = pan_uygula(kagit * 1.15 + govde * 0.55, pan_dizi) + pan_uygula(metal * 0.48, pan_dizi)
        toplam[bas : bas + m] += parca * guc

    toplam = biquad_uygula(toplam, [biquad_highpass(340.0, sr), biquad_lowpass(11800.0, sr)])
    return _efekt_sonlandir(toplam, hedef_db=-3.0, giris_ms=1.5, cikis_ms=18.0, hpf_hz=120.0, sr=sr)


def _whoosh_temel(
    rng: np.random.Generator,
    sure: float,
    fc_min: float,
    fc_maks: float,
    doppler_f0: float,
    sr: int,
) -> np.ndarray:
    """Bant geçiren süpürme + Doppler hava tonu + stereo geçiş."""
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    u = t / max(1e-6, sure)
    perde = float(rng.uniform(0.93, 1.08))
    yon = 1.0 if rng.random() >= 0.5 else -1.0

    # Hava akışı gürültüsü: tepe ortada, Q ortada keskinleşir
    gur = stereo_gurultu(rng, n, genislik=0.58)
    egri_genlik = np.sin(np.pi * u) ** 1.55

    # Ana bant geçiren süpürme (logaritmik frekans kemeri)
    def _fc_ana(x: np.ndarray) -> np.ndarray:
        kemer = np.sin(np.pi * np.clip(x, 0.0, 1.0)) ** 1.35
        return (fc_min * ((fc_maks / fc_min) ** kemer)) * perde

    ana = zamanla_filtre(gur, fc_fn=_fc_ana, q_fn=lambda x: 1.1 + 1.8 * np.sin(np.pi * x), tur="bandpass", sr=sr)

    # İkincil parlak rüzgâr katmanı
    ust = zamanla_filtre(
        gur,
        fc_fn=lambda x: (fc_min * 2.4) * ((fc_maks * 1.9 / (fc_min * 2.4)) ** (np.sin(np.pi * x) ** 1.6)) * perde,
        q_fn=1.6,
        tur="bandpass",
        sr=sr,
    )

    # Doppler alçalan hava gövdesi (merkez geçişte perde düşer)
    doppler_oran = 1.24 - 0.44 * (0.5 * (1.0 + np.tanh(4.5 * (u - 0.5))))
    f_dop = doppler_f0 * perde * doppler_oran
    faz = 2.0 * np.pi * np.cumsum(f_dop) / sr
    dop_ton = (0.65 * np.sin(faz) + 0.28 * np.sin(2.0 * faz)) * (np.sin(np.pi * u) ** 2.0)
    dop_ton = alt_bas_doygunluk(dop_ton, drive=1.8, asym=0.18, karisim=0.6)

    karisim = (ana * 1.25 + ust * 0.55) * egri_genlik[:, None] + stereo_yap(dop_ton * 0.42)
    pan_dizi = yon * np.linspace(-0.72, 0.72, n)
    karisim = pan_uygula(karisim, pan_dizi)
    karisim = biquad_uygula(karisim, biquad_lowpass(9500.0, sr))
    return _efekt_sonlandir(karisim, hedef_db=-3.5, giris_ms=15.0, cikis_ms=25.0, hpf_hz=45.0, sr=sr)


def _whoosh_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    return _whoosh_temel(rng, sure=0.42, fc_min=220.0, fc_maks=2400.0, doppler_f0=210.0, sr=sr)


def _whoosh_uzun_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    return _whoosh_temel(rng, sure=0.96, fc_min=150.0, fc_maks=1950.0, doppler_f0=145.0, sr=sr)


def _tik_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Tok ahşap/mekanik tık: modal ahşap rezonansları + sıcak alt-orta gövde + kısa tokmak."""
    sure = 0.11
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    perde = float(rng.uniform(0.94, 1.07))
    pan = float(rng.uniform(-0.18, 0.18))

    # Ahşap blok modal frekansları (uyumsuz doğal oranlar)
    f0 = 510.0 * perde
    ahsap = (
        0.55 * np.sin(2.0 * np.pi * f0 * t) * np.exp(-t / 0.016)
        + 0.42 * np.sin(2.0 * np.pi * (f0 * 2.24) * t + 0.4) * np.exp(-t / 0.011)
        + 0.24 * np.sin(2.0 * np.pi * (f0 * 3.92) * t + 1.1) * np.exp(-t / 0.0065)
    )
    # Tok gövde (220 -> 175 Hz kısa düşüş)
    f_tok = (175.0 + 65.0 * np.exp(-t / 0.006)) * perde
    tok = np.sin(2.0 * np.pi * np.cumsum(f_tok) / sr) * np.exp(-t / 0.014)

    # Mikro darbe tıkırtısı
    gur = rng.standard_normal(n)
    darbe = biquad_uygula(gur, biquad_bandpass(2400.0 * perde, sr, q=1.5)) * np.exp(-t / 0.0025)

    mono = yumusak_doygunluk(ahsap * 0.85 + tok * 0.65 + darbe * 0.55, drive=1.5)
    st = pan_uygula(mono, pan)
    return _efekt_sonlandir(st, hedef_db=-3.0, giris_ms=0.6, cikis_ms=10.0, hpf_hz=90.0, sr=sr)


def _pop_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Yuvarlak perde düşüşü: modern hareket tasarımı 'pop/bloop'."""
    sure = 0.16
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    perde = float(rng.uniform(0.93, 1.08))
    pan = float(rng.uniform(-0.20, 0.20))

    # Çok kısa yükseliş sonrası yuvarlak düşüş (daha organik ve dokunsal)
    f_pop = (170.0 + 460.0 * np.exp(-t / 0.022) - 120.0 * np.exp(-t / 0.003)) * perde
    f_pop = np.maximum(80.0, f_pop)
    faz = 2.0 * np.pi * np.cumsum(f_pop) / sr
    zarf = (1.0 - np.exp(-t / 0.0028)) * np.exp(-t / 0.032)
    govde = (0.82 * np.sin(faz) + 0.22 * np.sin(2.0 * faz)) * zarf
    govde = alt_bas_doygunluk(govde, drive=1.7, asym=0.16, karisim=0.55)

    # Hafif hava kabarcığı fısıltısı
    hava = biquad_uygula(rng.standard_normal(n), biquad_bandpass(1150.0 * perde, sr, q=1.8))
    hava *= (1.0 - np.exp(-t / 0.0015)) * np.exp(-t / 0.008) * 0.22

    st = pan_uygula(govde + hava, pan)
    return _efekt_sonlandir(st, hedef_db=-3.2, giris_ms=1.2, cikis_ms=12.0, hpf_hz=65.0, sr=sr)


def _riser_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """1.5 sn gerilim yükselişi: tepe sonda, kesik biter."""
    sure = 1.50
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    u = t / sure
    perde = float(rng.uniform(0.97, 1.03))
    pan = float(rng.uniform(-0.08, 0.08))

    # 1) Yükselen rezonant bant-geçiren hava süpürmesi (220 Hz -> 6800 Hz)
    gur = stereo_gurultu(rng, n, genislik=0.65)
    supurme = zamanla_filtre(
        gur,
        fc_fn=lambda x: (220.0 * ((6800.0 / 220.0) ** (x ** 1.45))) * perde,
        q_fn=lambda x: 1.2 + 3.2 * (x ** 1.6),
        tur="bandpass",
        sr=sr,
    )
    supurme *= (0.10 + 0.90 * (u ** 1.9))[:, None]

    # 2) Yükselen Re-minör gerilim detune testere katmanı (+1 oktav süpürme)
    f_taban = 146.83 * perde * (2.0 ** (u ** 1.6))
    tes_l = bant_sinirli_testere(f_taban * 0.996, sure, sr=sr, maks_harmonik=12)
    tes_r = bant_sinirli_testere(f_taban * 1.004, sure, sr=sr, maks_harmonik=12)
    tes_besli = bant_sinirli_testere(f_taban * 1.498, sure, sr=sr, maks_harmonik=8)
    sentez = np.column_stack([tes_l + 0.55 * tes_besli, tes_r + 0.55 * tes_besli])
    sentez = zamanla_filtre(
        sentez,
        fc_fn=lambda x: 400.0 * ((6500.0 / 400.0) ** (x ** 1.3)),
        q_fn=1.2,
        tur="lowpass",
        sr=sr,
    )
    # Sona doğru hızlanan hafif nabız (4 Hz -> 16 Hz)
    nabiz_faz = 2.0 * np.pi * np.cumsum(4.0 + 12.0 * (u ** 2.0)) / sr
    nabiz = 1.0 - (0.28 * (u ** 1.5)) * (0.5 - 0.5 * np.cos(nabiz_faz))
    sentez *= ((u ** 1.7) * nabiz)[:, None]

    # 3) Yükselen alt bas şişmesi (55 -> 110 Hz, 2. ve 3. harmonikli)
    f_alt = (55.0 + 55.0 * (u ** 1.8)) * perde
    alt = np.sin(2.0 * np.pi * np.cumsum(f_alt) / sr) * (u ** 1.6)
    alt = alt_bas_doygunluk(alt, drive=2.2, asym=0.22, karisim=0.72)

    # Genişleyen stereo alan
    toplam = supurme * 0.95 + sentez * 0.52 + pan_uygula(alt * 0.65, pan * 0.4)
    # Tepe sonda, kesik biter (yalnız 5 ms klik önleyici kesim!)
    return _efekt_sonlandir(toplam, hedef_db=-2.8, giris_ms=35.0, cikis_ms=5.0, hpf_hz=35.0, sr=sr)


def _dusus_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Güç kesilmesi / sinematik düşüş: alçalan alt bas + kapanan filtreli hava + FM sönüm."""
    sure = 0.78
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    u = t / sure
    perde = float(rng.uniform(0.95, 1.05))
    pan = float(rng.uniform(-0.12, 0.12))

    # 1) Alçalan alt bas (240 Hz -> 40 Hz) + 2./3. harmonik doygunluk
    f_alt = (40.0 + 200.0 * np.exp(-t / 0.18)) * perde
    faz_alt = 2.0 * np.pi * np.cumsum(f_alt) / sr
    env_alt = (1.0 - np.exp(-t / 0.008)) * np.exp(-t / 0.30)
    alt = (0.76 * np.sin(faz_alt) + 0.25 * np.sin(2.0 * faz_alt)) * env_alt
    alt = alt_bas_doygunluk(alt, drive=2.2, asym=0.22, karisim=0.75)

    # 2) Kapanan bant geçiren hava süpürmesi (4200 Hz -> 180 Hz)
    gur = stereo_gurultu(rng, n, genislik=0.55)
    hava = zamanla_filtre(
        gur,
        fc_fn=lambda x: (4200.0 * ((180.0 / 4200.0) ** (x ** 0.85))) * perde,
        q_fn=lambda x: 2.2 - 1.0 * x,
        tur="bandpass",
        sr=sr,
    )
    hava *= ((1.0 - np.exp(-t / 0.012)) * np.exp(-t / 0.26))[:, None]

    # 3) Alçalan detune testere sönüşü
    f_s = (320.0 * ((65.0 / 320.0) ** (u ** 0.75))) * perde
    sl = bant_sinirli_testere(f_s * 0.995, sure, sr=sr, parlaklik_tau=0.22, maks_harmonik=12)
    sr_v = bant_sinirli_testere(f_s * 1.005, sure, sr=sr, parlaklik_tau=0.22, maks_harmonik=12)
    sentez = np.column_stack([sl, sr_v]) * ((1.0 - np.exp(-t / 0.010)) * np.exp(-t / 0.28))[:, None]

    toplam = pan_uygula(alt * 0.95, pan * 0.4) + hava * 0.80 + sentez * 0.48
    return _efekt_sonlandir(toplam, hedef_db=-2.8, giris_ms=3.0, cikis_ms=35.0, hpf_hz=30.0, sr=sr)


def _damga_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Tok masa + kâğıt damgası: derin ahşap masa darbesi + kauçuk/kâğıt şaklaması."""
    sure = 0.44
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    perde = float(rng.uniform(0.95, 1.05))
    pan = float(rng.uniform(-0.10, 0.10))

    # 1) Tok masa alt gövdesi (72 -> 48 Hz) + 2./3. harmonik doygunluk
    f_masa = (48.0 + 24.0 * np.exp(-t / 0.08) + 42.0 * np.exp(-t / 0.007)) * perde
    faz = 2.0 * np.pi * np.cumsum(f_masa) / sr
    masa = (0.80 * np.sin(faz) + 0.30 * np.sin(2.0 * faz)) * (1.0 - np.exp(-t / 0.002)) * np.exp(-t / 0.095)
    masa = alt_bas_doygunluk(masa, drive=2.2, asym=0.24, karisim=0.72)

    # 2) Masa ahşap rezonansı (165 Hz & 335 Hz)
    tahta = (
        0.55 * np.sin(2.0 * np.pi * 165.0 * perde * t) * np.exp(-t / 0.032)
        + 0.35 * np.sin(2.0 * np.pi * 335.0 * perde * t + 0.6) * np.exp(-t / 0.018)
    ) * (1.0 - np.exp(-t / 0.0015))

    # 3) Kâğıt/kauçuk şaklama transienti
    gur = stereo_gurultu(rng, n, genislik=0.45)
    sak = biquad_uygula(gur, biquad_bandpass(1950.0 * perde, sr, q=1.15)) * np.exp(-t / 0.008)[:, None]
    kagit = biquad_uygula(gur, biquad_bandpass(3600.0 * perde, sr, q=1.3)) * np.exp(-t / 0.018)[:, None]
    kagit *= (1.0 - np.exp(-t / 0.001))[:, None]

    kuru = pan_uygula(masa * 1.05 + tahta * 0.65, pan * 0.5) + sak * 0.72 + kagit * 0.42
    ir = oda_reverb_ir(rng, sure_sn=0.28, rt60_alt=0.24, rt60_orta=0.18, rt60_ust=0.09, on_gecikme_ms=7.0, sr=sr)
    toplam = kuru + fft_konvolusyon(kuru, ir) * 0.28
    return _efekt_sonlandir(toplam, hedef_db=-2.8, giris_ms=1.2, cikis_ms=22.0, sr=sr)


def _fren_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Yumuşak lastik freni: kulak tırmalamayan sıcak kauçuk rezonansı + asfalt sürtünmesi."""
    sure = 0.60
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    u = t / sure
    perde = float(rng.uniform(0.94, 1.06))
    pan = float(rng.uniform(-0.18, 0.18))

    zarf = np.sin(np.pi * u) ** 1.3
    vib = 11.0 * np.sin(2.0 * np.pi * 6.2 * t)
    f1 = (1080.0 - 280.0 * u + vib) * perde
    f2 = (1460.0 - 360.0 * u - 0.6 * vib) * perde
    ton = (
        0.58 * np.sin(2.0 * np.pi * np.cumsum(f1) / sr)
        + 0.30 * np.sin(2.0 * np.pi * np.cumsum(f2) / sr)
    )
    puruz = 0.84 + 0.16 * np.sin(2.0 * np.pi * 18.0 * t)
    ton_st = np.column_stack([ton * puruz, np.roll(ton * puruz, int(0.009 * sr))])

    # Asfalt kauçuk sürtünmesi (aşağı süpüren sıcak bant geçiren)
    gur = stereo_gurultu(rng, n, genislik=0.52)
    asfalt = zamanla_filtre(
        gur,
        fc_fn=lambda x: (1250.0 - 680.0 * x) * perde,
        q_fn=0.95,
        tur="bandpass",
        sr=sr,
    )

    # Sonda yumuşak süspansiyon/durma oturması
    oturma_t = np.maximum(0.0, t - 0.36)
    oturma_mask = (t >= 0.36).astype(np.float64)
    oturma = np.sin(2.0 * np.pi * 78.0 * perde * oturma_t) * np.exp(-oturma_t / 0.065) * oturma_mask
    oturma = alt_bas_doygunluk(oturma, drive=1.7, asym=0.18, karisim=0.55)

    karisim = (ton_st * 0.28 + asfalt * 1.15) * zarf[:, None] + stereo_yap(oturma * 0.38)
    karisim = pan_uygula(karisim, np.linspace(pan - 0.18, pan + 0.18, n))
    karisim = biquad_uygula(karisim, biquad_lowpass(2400.0, sr, q=0.707))
    return _efekt_sonlandir(karisim, hedef_db=-3.5, giris_ms=22.0, cikis_ms=35.0, hpf_hz=45.0, sr=sr)


def _para_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Madeni para çınlaması: uyumsuz kısmi metalik modlar + ikinci mikro sekme."""
    sure = 0.68
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    perde = float(rng.uniform(0.95, 1.06))
    pan = float(rng.uniform(-0.25, 0.25))

    def _madeni_vurus(uz: int, f_tab: float, faz_sapma: float) -> np.ndarray:
        ts = np.arange(uz, dtype=np.float64) / sr
        # Disk titreşim modları (uyumsuz kısmi sesler)
        modlar = [
            (1.000, 0.42, 0.24),
            (1.594, 0.36, 0.20),
            (2.136, 0.30, 0.16),
            (2.653, 0.22, 0.13),
            (3.156, 0.18, 0.10),
            (3.892, 0.13, 0.075),
            (4.518, 0.09, 0.055),
        ]
        sol = np.zeros(uz, dtype=np.float64)
        sag = np.zeros(uz, dtype=np.float64)
        for i, (oran, amp, tau) in enumerate(modlar):
            f = f_tab * oran
            if f > sr * 0.42:
                continue
            # İnce stereo çarpıntı (para dönerken akustik parlama)
            det = 1.0 + (0.0018 if i % 2 == 0 else -0.0015)
            p0 = faz_sapma + i * 0.9
            env = (1.0 - np.exp(-ts / 0.0008)) * np.exp(-ts / tau)
            sol += amp * np.sin(2.0 * np.pi * f * ts + p0) * env
            sag += amp * np.sin(2.0 * np.pi * (f * det) * ts + p0 + 0.5) * env
        # Kısa metalik çarpma kıvılcımı
        darbe = biquad_uygula(rng.standard_normal(uz), biquad_bandpass(4600.0, sr, q=1.8)) * np.exp(-ts / 0.0035)
        return np.column_stack([sol + darbe * 0.28, sag + darbe * 0.28])

    f_ana = 2320.0 * perde
    st = _madeni_vurus(n, f_ana, float(rng.uniform(0.0, 2.0 * math.pi)))
    # İkinci kısa sekme (~58 ms sonra, daha hafif)
    sekme_bas = int(round(rng.uniform(0.048, 0.068) * sr))
    if sekme_bas < n - 64:
        st[sekme_bas:] += _madeni_vurus(n - sekme_bas, f_ana * 1.015, 1.3) * 0.36

    st = pan_uygula(st, pan)
    st = biquad_uygula(st, [biquad_highpass(750.0, sr), biquad_lowpass(13500.0, sr)])
    return _efekt_sonlandir(st, hedef_db=-3.2, giris_ms=0.8, cikis_ms=35.0, hpf_hz=400.0, sr=sr)


def _glitch_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Modern hareket tasarımı dijital kesinti: mikro dilimli FM + örnek-tutma + stereo ping."""
    sure = 0.24
    n = int(round(sure * sr))
    perde = float(rng.uniform(0.92, 1.09))
    pan_baz = float(rng.uniform(-0.15, 0.15))

    toplam = np.zeros((n, 2), dtype=np.float64)
    dilimler = [
        (0.000, 0.038, -0.55, 1.00, "fm"),
        (0.044, 0.030, 0.60, 0.85, "sh"),
        (0.082, 0.046, -0.35, 0.95, "sub"),
        (0.138, 0.036, 0.55, 0.80, "fm"),
        (0.184, 0.048, 0.05, 0.72, "sh"),
    ]
    for bas_sn, uz_sn, pan_rel, guc, tip in dilimler:
        bas = int(round(bas_sn * sr))
        m = min(n - bas, int(round(uz_sn * sr)))
        if m <= 32:
            continue
        ts = np.arange(m, dtype=np.float64) / sr
        if tip == "fm":
            fc = rng.uniform(520.0, 1450.0) * perde
            fm = fc * rng.choice([1.5, 2.5, 3.25])
            sig = np.sin(2.0 * np.pi * fc * ts + 4.2 * np.sin(2.0 * np.pi * fm * ts))
            sig = biquad_uygula(sig, biquad_bandpass(fc * 1.4, sr, q=1.2))
        elif tip == "sh":
            # Vektörel örnek-ve-tut (sample & hold) basamaklı doku
            tut = int(rng.integers(14, 42))
            blok_say = (m + tut - 1) // tut
            degerler = rng.uniform(-1.0, 1.0, size=blok_say)
            sig = np.repeat(degerler, tut)[:m]
            sig = biquad_uygula(sig, [biquad_highpass(900.0, sr), biquad_lowpass(6800.0, sr)])
        else:
            # Tok alt-orta mikro stutter
            f_sub = 115.0 * perde
            sig = np.sin(2.0 * np.pi * f_sub * ts) + 0.45 * np.sin(2.0 * np.pi * 2.0 * f_sub * ts)
            sig = alt_bas_doygunluk(sig, drive=2.4, asym=0.22, karisim=0.75)
            # Hızlı mikro kapı
            kapi = (np.sin(2.0 * np.pi * 55.0 * ts) > -0.2).astype(np.float64)
            sig *= 0.35 + 0.65 * kapi

        sig = gecis_uygula(sig, giris_ms=1.5, cikis_ms=2.0, sr=sr)
        toplam[bas : bas + m] += pan_uygula(sig * guc, np.clip(pan_baz + pan_rel, -0.85, 0.85))

    return _efekt_sonlandir(toplam, hedef_db=-3.2, giris_ms=1.2, cikis_ms=8.0, hpf_hz=45.0, sr=sr)


def _uyari_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Kibar iki notalı çan: sıcak FM elektrik-çan / çelesta (A4 -> D5), yumuşak tokmak."""
    sure = 0.72
    n = int(round(sure * sr))
    perde = float(rng.uniform(0.985, 1.015))
    pan = float(rng.uniform(-0.14, 0.14))

    def _can_nota(uz: int, f0: float) -> np.ndarray:
        ts = np.arange(uz, dtype=np.float64) / sr
        # Sıcak FM çan: hızlı sönen parlak çınlama + yumuşak temel gövde
        indeks = 1.35 * np.exp(-ts / 0.045) + 0.12 * np.exp(-ts / 0.25)
        ana = np.sin(2.0 * np.pi * f0 * ts + indeks * np.sin(2.0 * np.pi * (2.0 * f0) * ts))
        parlak = 0.22 * np.sin(2.0 * np.pi * (3.0 * f0) * ts) * np.exp(-ts / 0.08)
        isilti = 0.10 * np.sin(2.0 * np.pi * (5.42 * f0) * ts) * np.exp(-ts / 0.035)
        zarf = (1.0 - np.exp(-ts / 0.004)) * np.exp(-ts / 0.23)
        # Keçe tokmak yumuşak başlangıcı
        tokmak = biquad_uygula(rng.standard_normal(uz), biquad_bandpass(1600.0, sr, q=1.5)) * np.exp(-ts / 0.004) * 0.12
        return (ana + parlak + isilti) * zarf + tokmak

    toplam = np.zeros((n, 2), dtype=np.float64)
    # 1. nota: A4 (440 Hz), 2. nota: D5 (587.33 Hz) — Re minörle tam uyumlu kibar dörtlü
    n1 = _can_nota(n, 440.0 * perde)
    toplam += pan_uygula(n1 * 0.85, np.clip(pan - 0.16, -0.7, 0.7))

    bas2 = int(round(0.135 * sr))
    n2 = _can_nota(n - bas2, 587.33 * perde)
    toplam[bas2:] += pan_uygula(n2 * 1.00, np.clip(pan + 0.18, -0.7, 0.7))

    ir = oda_reverb_ir(rng, sure_sn=0.45, rt60_alt=0.42, rt60_orta=0.35, rt60_ust=0.20, on_gecikme_ms=10.0, sr=sr)
    toplam = toplam + fft_konvolusyon(toplam, ir) * 0.30
    return _efekt_sonlandir(toplam, hedef_db=-3.5, giris_ms=2.0, cikis_ms=40.0, hpf_hz=140.0, sr=sr)


def _klavye_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Mekanik klavye tuş basımı: üst tıklama + 16 ms sonra tok taban vuruşu ('thock')."""
    sure = 0.095
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    perde = float(rng.uniform(0.93, 1.08))
    pan = float(rng.uniform(-0.22, 0.22))

    # 1) Anahtar çıtlaması (t = 0)
    gur = rng.standard_normal(n)
    cit = biquad_uygula(gur, biquad_bandpass(3600.0 * perde, sr, q=1.6)) * np.exp(-t / 0.0024)
    kapak = (
        0.55 * np.sin(2.0 * np.pi * 820.0 * perde * t) * np.exp(-t / 0.006)
        + 0.35 * np.sin(2.0 * np.pi * 1650.0 * perde * t) * np.exp(-t / 0.004)
    )

    # 2) Taban tok vuruşu (t ~ 15 ms)
    taban_bas = int(round(rng.uniform(0.012, 0.019) * sr))
    taban = np.zeros(n, dtype=np.float64)
    if taban_bas < n - 32:
        m = n - taban_bas
        ts = np.arange(m, dtype=np.float64) / sr
        tok = (
            0.70 * np.sin(2.0 * np.pi * 310.0 * perde * ts) * np.exp(-ts / 0.011)
            + 0.35 * np.sin(2.0 * np.pi * 640.0 * perde * ts + 0.5) * np.exp(-ts / 0.007)
        )
        plastik = biquad_uygula(rng.standard_normal(m), biquad_bandpass(2100.0 * perde, sr, q=1.3)) * np.exp(-ts / 0.004)
        taban[taban_bas:] = (tok + plastik * 0.45) * 0.90

    mono = yumusak_doygunluk(cit * 0.72 + kapak * 0.48 + taban, drive=1.4)
    return _efekt_sonlandir(pan_uygula(mono, pan), hedef_db=-3.2, giris_ms=0.5, cikis_ms=8.0, hpf_hz=120.0, sr=sr)


def _saat_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """Mekanik saat eşapman tiki: çift mikro metalik darbe + küçük kasa rezonansı."""
    sure = 0.085
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    perde = float(rng.uniform(0.94, 1.07))
    pan = float(rng.uniform(-0.18, 0.18))

    def _disli(uz: int, f_olcek: float) -> np.ndarray:
        ts = np.arange(uz, dtype=np.float64) / sr
        metal = (
            0.50 * np.sin(2.0 * np.pi * 3450.0 * f_olcek * ts) * np.exp(-ts / 0.0055)
            + 0.38 * np.sin(2.0 * np.pi * 5920.0 * f_olcek * ts + 0.7) * np.exp(-ts / 0.0040)
            + 0.22 * np.sin(2.0 * np.pi * 8400.0 * f_olcek * ts + 1.4) * np.exp(-ts / 0.0028)
        )
        kasa = (
            0.48 * np.sin(2.0 * np.pi * 760.0 * f_olcek * ts) * np.exp(-ts / 0.009)
            + 0.30 * np.sin(2.0 * np.pi * 1380.0 * f_olcek * ts + 0.3) * np.exp(-ts / 0.006)
        )
        imp = biquad_uygula(rng.standard_normal(uz), biquad_bandpass(4500.0 * f_olcek, sr, q=2.0)) * np.exp(-ts / 0.0018)
        return metal + kasa * 0.85 + imp * 0.45

    mono = _disli(n, perde)
    # 6-8 ms sonra eşapman kilidi ikinci mikro tık
    ikinci = int(round(rng.uniform(0.0055, 0.0085) * sr))
    if ikinci < n - 16:
        mono[ikinci:] += _disli(n - ikinci, perde * 1.09) * 0.55

    return _efekt_sonlandir(pan_uygula(mono, pan), hedef_db=-3.2, giris_ms=0.4, cikis_ms=8.0, hpf_hz=220.0, sr=sr)


def _imza_uret(rng: np.random.Generator, sr: int) -> np.ndarray:
    """2.0 sn marka sesi (Re minör 9): kesik + sıcak Dm9 akoru + 2./3. harmonikli alt bas."""
    sure = 2.00
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    # Marka sesi akordu sabit kalmalı (yalnız çok ince ±%0.3 organik canlılık)
    perde = float(rng.uniform(0.997, 1.003))

    toplam = np.zeros((n, 2), dtype=np.float64)

    # 1) Girişte kesik (0.00 - 0.30 sn, soldan sağa marka hareketi)
    kesik = _kesik_uret(rng, sr)
    k_uz = min(n, kesik.shape[0])
    toplam[:k_uz] += kesik[:k_uz] * 0.72

    # 2) Sıcak Re minör 9 akoru (D3, A3, C4, E4, F4, A4, E5) — 0.13 sn'den itibaren açılır
    akor_bas = int(round(0.13 * sr))
    m_akor = n - akor_bas

    # Her nota hafif arpejli (0-85 ms) ve stereo dengeli
    dm9 = [
        (146.83, 0.000, -0.18, 0.52, 0.95),  # D3
        (220.00, 0.016, 0.22, 0.44, 0.92),   # A3
        (261.63, 0.032, -0.35, 0.42, 0.88),  # C4 (b7)
        (329.63, 0.048, 0.42, 0.44, 0.86),   # E4 (9)
        (349.23, 0.064, -0.45, 0.40, 0.84),  # F4 (b3)
        (440.00, 0.080, 0.30, 0.30, 0.78),   # A4
        (659.25, 0.098, 0.00, 0.18, 0.70),   # E5 (üst ışıltı)
    ]
    akor = np.zeros((m_akor, 2), dtype=np.float64)
    for frek, gecikme, pan_n, agirlik, tau in dm9:
        g_idx = int(round(gecikme * sr))
        uz = m_akor - g_idx
        if uz <= 32:
            continue
        ts = np.arange(uz, dtype=np.float64) / sr
        f = frek * perde
        # Sıcak FM Rhodes + ipeksi çift detune gövde
        ind = 1.15 * np.exp(-ts / 0.09) + 0.18 * np.exp(-ts / 0.55)
        rhodes = np.sin(2.0 * np.pi * f * ts + ind * np.sin(2.0 * np.pi * (2.0 * f) * ts))
        sicak_pad = (
            0.55 * np.sin(2.0 * np.pi * (f * 0.9985) * ts + 0.3)
            + 0.55 * np.sin(2.0 * np.pi * (f * 1.0015) * ts + 1.1)
            + 0.22 * np.sin(2.0 * np.pi * (2.0 * f) * ts) * np.exp(-ts / 0.45)
        )
        zarf = (1.0 - np.exp(-ts / 0.028)) * np.exp(-ts / tau)
        nota = (0.62 * rhodes + 0.52 * sicak_pad) * zarf * agirlik
        akor[g_idx:] += pan_uygula(nota, pan_n)

    # Sıcak analog parlaklık cilası
    akor = biquad_uygula(akor, [biquad_lowpass(5800.0, sr), biquad_highshelf(2400.0, sr, db=1.5, s=0.9)])
    toplam[akor_bas:] += akor * 0.55

    # 3) Alt bas (D1 36.71 Hz + D2 73.42 Hz) + zengin 2. ve 3. harmonik doygunluk
    alt_bas_idx = int(round(0.13 * sr))
    m_alt = n - alt_bas_idx
    tb = np.arange(m_alt, dtype=np.float64) / sr
    f_d2 = 73.416 * perde
    f_d1 = 36.708 * perde
    env_b = (1.0 - np.exp(-tb / 0.022)) * np.exp(-tb / 0.72)
    alt = (
        0.58 * np.sin(2.0 * np.pi * f_d1 * tb)
        + 0.62 * np.sin(2.0 * np.pi * f_d2 * tb)
        + 0.26 * np.sin(2.0 * np.pi * (2.0 * f_d2) * tb) * np.exp(-tb / 0.55)
        + 0.14 * np.sin(2.0 * np.pi * (3.0 * f_d2) * tb) * np.exp(-tb / 0.42)
    ) * env_b
    alt = alt_bas_doygunluk(alt, drive=2.1, asym=0.22, karisim=0.72)
    toplam[alt_bas_idx:] += stereo_yap(alt * 0.62)

    # 4) Geniş sinematik marka reverb kuyruğu
    ir = oda_reverb_ir(rng, sure_sn=0.95, rt60_alt=0.95, rt60_orta=0.72, rt60_ust=0.40, on_gecikme_ms=14.0, sr=sr)
    islak = fft_konvolusyon(toplam, ir)
    toplam = toplam + islak * 0.38

    return _efekt_sonlandir(toplam, hedef_db=-2.5, giris_ms=2.0, cikis_ms=140.0, hpf_hz=28.0, sr=sr)


_EFEKT_URETICILER: dict[str, Callable[[np.random.Generator, int], np.ndarray]] = {
    "vurus": _vurus_uret,
    "kesik": _kesik_uret,
    "whoosh": _whoosh_uret,
    "whoosh_uzun": _whoosh_uzun_uret,
    "tik": _tik_uret,
    "pop": _pop_uret,
    "riser": _riser_uret,
    "dusus": _dusus_uret,
    "damga": _damga_uret,
    "fren": _fren_uret,
    "para": _para_uret,
    "glitch": _glitch_uret,
    "uyari": _uyari_uret,
    "klavye": _klavye_uret,
    "saat": _saat_uret,
    "imza": _imza_uret,
}


def efekt_uret(ad: str, rng: np.random.Generator, sr: int = ORNEK_HIZI) -> np.ndarray:
    """Adı verilen efekti tohumlu hafif perde/pan varyasyonuyla üretir (48 kHz stereo)."""
    if ad not in _EFEKT_URETICILER:
        gecerli = ", ".join(EFEKT_ADLARI)
        raise ValueError(f"Bilinmeyen efekt adı: '{ad}'. Geçerli efektler: {gecerli}")
    return _EFEKT_URETICILER[ad](rng, sr)
