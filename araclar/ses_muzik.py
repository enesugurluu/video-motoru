"""BPM ızgaralı, 4 tarzlı prosedürel müzik motoru (tekno, funk, noir, gerilim)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ses_efekt import (
    alt_bas_doygunluk,
    bant_sinirli_testere,
    fft_konvolusyon,
    gecis_uygula,
    karplus_strong,
    oda_reverb_ir,
    pan_uygula,
    stereo_gurultu,
    yumusak_doygunluk,
)
from ses_ortak import (
    ORNEK_HIZI,
    biquad_bandpass,
    biquad_highpass,
    biquad_highshelf,
    biquad_lowpass,
    biquad_peaking,
    biquad_uygula,
    db_to_lin,
    lufs_olc,
    stereo_yap,
)

TARZ_ADLARI: tuple[str, ...] = ("tekno", "funk", "noir", "gerilim")


def _midi_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((float(midi) - 69.0) / 12.0))


def _ekle(hedef: np.ndarray, parca: np.ndarray, bas_sn: float, sr: int, kazanc: float = 1.0) -> None:
    """Stereo veya mono parçayı hedef stereo tampona sınır-güvenli toplar."""
    n = hedef.shape[0]
    bas = int(round(bas_sn * sr))
    if bas >= n:
        return
    p = stereo_yap(parca)
    if bas < 0:
        kes = -bas
        if kes >= p.shape[0]:
            return
        p = p[kes:]
        bas = 0
    uz = min(n - bas, p.shape[0])
    if uz <= 0:
        return
    hedef[bas : bas + uz] += p[:uz] * float(kazanc)


def _kayan_ort_1d(x: np.ndarray, pencere: int) -> np.ndarray:
    n = x.shape[0]
    w = max(1, int(pencere))
    if n == 0 or w == 1:
        return x.copy()
    sol = w // 2
    sag = w - 1 - sol
    xp = np.pad(x, (sol, sag), mode="edge")
    cs = np.concatenate(([0.0], np.cumsum(xp)))
    return (cs[w:] - cs[:-w]) / float(w)


def _yogunluk_zarflari(
    n: int,
    sure_sn: float,
    bolumler: list[dict[str, Any]] | None,
    sr: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Bölüm yoğunluğundan (0..3) 4 katman için tıklamasız geçiş zarfları üretir.

    Dönüş: (m_atm, m_bas_hat, m_davul, m_melodi)
    """
    if not bolumler:
        return (
            np.full(n, 0.78, dtype=np.float64),
            np.ones(n, dtype=np.float64),
            np.ones(n, dtype=np.float64),
            np.ones(n, dtype=np.float64),
        )

    yogunluk = np.zeros(n, dtype=np.float64)
    kapsam = np.zeros(n, dtype=bool)
    for b in bolumler:
        bas = max(0, min(n, int(round(float(b.get("bas", 0.0)) * sr))))
        son = max(0, min(n, int(round(float(b.get("son", sure_sn)) * sr))))
        if son <= bas:
            continue
        y_val = float(np.clip(float(b.get("yogunluk", 1)), 0.0, 3.0))
        yogunluk[bas:son] = y_val
        kapsam[bas:son] = True

    # Kapsanmayan boşluklar varsa 0 (yalnız atmosfer) olarak kalır
    m_atm = np.where(
        kapsam,
        np.where(yogunluk < 0.5, 1.0, np.where(yogunluk < 1.5, 0.86, np.where(yogunluk < 2.5, 0.78, 0.74))),
        0.85,
    )
    m_bas_hat = (yogunluk >= 0.5).astype(np.float64)
    m_davul = (yogunluk >= 1.5).astype(np.float64)
    m_melodi = (yogunluk >= 2.5).astype(np.float64)

    # 70 ms yumuşak geçiş (bölüm sınırlarında sıfır tıklama)
    yum = max(1, int(round(0.070 * sr)))
    return (
        _kayan_ort_1d(m_atm, yum),
        _kayan_ort_1d(m_bas_hat, yum),
        _kayan_ort_1d(m_davul, yum),
        _kayan_ort_1d(m_melodi, yum),
    )


def _sus_maskesi(
    n: int,
    sure_sn: float,
    sus_listesi: list[dict[str, Any]] | None,
    sr: int,
) -> np.ndarray:
    """'sus' aralıklarında 8 ms yükseltilmiş kosinüs kesim maskesi (1=açık, 0=sessiz)."""
    maske = np.ones(n, dtype=np.float64)
    if not sus_listesi:
        return maske

    fade_n = max(1, int(round(0.008 * sr)))  # 8 ms
    for aralik in sus_listesi:
        bas_sn = max(0.0, min(sure_sn, float(aralik.get("bas", 0.0))))
        son_sn = max(0.0, min(sure_sn, float(aralik.get("son", 0.0))))
        if son_sn <= bas_sn:
            continue
        bas = int(round(bas_sn * sr))
        son = int(round(son_sn * sr))
        if son <= bas:
            continue

        yerel = np.ones(n, dtype=np.float64)
        aralik_uz = son - bas
        if aralik_uz <= 2 * fade_n:
            yari = max(1, aralik_uz // 2)
            yerel[bas : bas + yari] = 0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, yari)))
            kalan = son - (bas + yari)
            if kalan > 0:
                yerel[bas + yari : son] = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, kalan)))
        else:
            # bas noktasında 8 ms'de kesilir, son noktasında 8 ms'de açılır
            yerel[bas : bas + fade_n] = 0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, fade_n)))
            yerel[bas + fade_n : son] = 0.0
            cik_bit = min(n, son + fade_n)
            if cik_bit > son:
                yerel[son:cik_bit] = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, cik_bit - son)))

        maske = np.minimum(maske, yerel)
    return maske


def _kick_yan_zincir_kazanci(
    n: int,
    kick_zamanlari: list[float],
    m_davul: np.ndarray,
    derinlik_db: float,
    salinim_sn: float,
    sr: int,
) -> np.ndarray:
    """Kick vuruşlarından tempo uyumlu temiz yan-zincir pompası eğrisi."""
    if not kick_zamanlari or derinlik_db <= 0.0:
        return np.ones(n, dtype=np.float64)

    atak_n = max(1, int(round(0.004 * sr)))
    rel_n = max(atak_n + 1, int(round(salinim_sn * sr)))
    pencere = np.empty(atak_n + rel_n, dtype=np.float64)
    pencere[:atak_n] = np.linspace(0.0, 1.0, atak_n)
    t_rel = np.arange(rel_n, dtype=np.float64) / sr
    pencere[atak_n:] = np.exp(-t_rel / max(0.015, salinim_sn * 0.34))

    duck_env = np.zeros(n, dtype=np.float64)
    for t_k in kick_zamanlari:
        idx = int(round(t_k * sr))
        if idx < 0 or idx >= n:
            continue
        aktif = float(m_davul[idx])
        if aktif < 0.05:
            continue
        uz = min(n - idx, pencere.size)
        duck_env[idx : idx + uz] = np.maximum(duck_env[idx : idx + uz], pencere[:uz] * aktif)

    return 10.0 ** ((-derinlik_db * duck_env) / 20.0)


def _stereo_genislik(x: np.ndarray, genislik: float = 1.24, sr: int = ORNEK_HIZI) -> np.ndarray:
    """150 Hz altını mono merkezde tutar, üstünü M/S ile genişletir."""
    st = stereo_yap(x)
    alt = biquad_uygula(st, biquad_lowpass(150.0, sr, q=0.70710678))
    ust = st - alt
    alt_mono = 0.5 * (alt[:, 0] + alt[:, 1])
    orta = 0.5 * (ust[:, 0] + ust[:, 1])
    yan = 0.5 * (ust[:, 0] - ust[:, 1]) * float(genislik)
    return np.column_stack([alt_mono + orta + yan, alt_mono + orta - yan])


# ---------------------------------------------------------------------------
# Ortak Enstrüman ve Davul Üreticileri
# ---------------------------------------------------------------------------


def _kick_uret(
    rng: np.random.Generator,
    f_taban: float = 48.0,
    f_tepe: float = 155.0,
    uzunluk: float = 0.34,
    tik_gucu: float = 0.45,
    drive: float = 2.2,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """2. ve 3. harmonik doygunluklu modern punchy kick (telefon hoparlöründe de net)."""
    n = int(round(uzunluk * sr))
    t = np.arange(n, dtype=np.float64) / sr
    f = f_taban + (f_tepe - f_taban) * np.exp(-t / 0.024) + 70.0 * np.exp(-t / 0.0045)
    faz = 2.0 * np.pi * np.cumsum(f) / sr
    env = (1.0 - np.exp(-t / 0.0018)) * np.exp(-t / (uzunluk * 0.32))
    govde = (
        0.82 * np.sin(faz)
        + 0.24 * np.sin(2.0 * faz) * np.exp(-t / 0.075)
        + 0.12 * np.sin(3.0 * faz) * np.exp(-t / 0.045)
    ) * env
    govde = alt_bas_doygunluk(govde, drive=drive, asym=0.22, karisim=0.72)

    # Tokmak tıklaması (2-4 kHz)
    gur = rng.standard_normal(n)
    tik = biquad_uygula(gur, biquad_bandpass(2850.0, sr, q=1.2)) * np.exp(-t / 0.0042) * tik_gucu
    mono = govde + tik
    mono = biquad_uygula(mono, biquad_highpass(28.0, sr))
    mono = gecis_uygula(mono, giris_ms=0.5, cikis_ms=14.0, sr=sr)
    tepe = float(np.max(np.abs(mono)))
    if tepe > 1e-12:
        mono /= tepe
    return stereo_yap(mono)


def _hihat_uret(
    rng: np.random.Generator,
    acik: bool = False,
    parlaklik: float = 1.0,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """FM metalik kısmi sesler + şekillendirilmiş hava dokulu hi-hat (çıplak beyaz gürültü yok)."""
    sure = 0.24 if acik else 0.055
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    # 808/909 tarzı 6 uyumsuz metalik frekans
    frekler = [3120.0, 4180.0, 5430.0, 6890.0, 8150.0, 9920.0]
    metal = np.zeros(n, dtype=np.float64)
    for i, f in enumerate(frekler):
        fp = f * parlaklik
        if fp < sr * 0.43:
            metal += (0.28 / (1.0 + 0.12 * i)) * np.tanh(1.8 * np.sin(2.0 * np.pi * fp * t + i * 1.1))

    hava = stereo_gurultu(rng, n, genislik=0.55)
    hava = biquad_uygula(hava, [biquad_highpass(5800.0 * parlaklik, sr), biquad_lowpass(13800.0, sr)])
    tau = 0.072 if acik else 0.015
    zarf = (1.0 - np.exp(-t / 0.0008)) * np.exp(-t / tau)
    st = (stereo_yap(metal * 0.65) + hava * 0.60) * zarf[:, None]
    st = biquad_uygula(st, biquad_highpass(4200.0, sr))
    st = gecis_uygula(st, giris_ms=0.4, cikis_ms=8.0, sr=sr)
    tepe = float(np.max(np.abs(st)))
    if tepe > 1e-12:
        st /= tepe
    return st


def _clap_uret(rng: np.random.Generator, sr: int = ORNEK_HIZI) -> np.ndarray:
    """Çok katmanlı organik el çırpma (4 mikro gecikmeli darbe + sıcak gövde)."""
    sure = 0.24
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    gur = stereo_gurultu(rng, n, genislik=0.65)
    bant = biquad_uygula(gur, [biquad_bandpass(1450.0, sr, q=0.85), biquad_highpass(550.0, sr)])
    ust = biquad_uygula(gur, [biquad_highpass(2600.0, sr), biquad_lowpass(9200.0, sr)])

    zarf = np.zeros(n, dtype=np.float64)
    for gecikme, amp, tau in ((0.0, 0.85, 0.006), (0.009, 0.78, 0.006), (0.019, 0.92, 0.007), (0.028, 1.0, 0.045)):
        ts = np.maximum(0.0, t - gecikme)
        m = (t >= gecikme).astype(np.float64)
        zarf += amp * np.exp(-ts / tau) * m

    govde = np.sin(2.0 * np.pi * 230.0 * t) * np.exp(-t / 0.016) * 0.35
    st = (bant * 0.95 + ust * 0.45) * zarf[:, None] + stereo_yap(govde)
    st = gecis_uygula(st, giris_ms=0.6, cikis_ms=18.0, sr=sr)
    tepe = float(np.max(np.abs(st)))
    if tepe > 1e-12:
        st /= tepe
    return st


def _firca_trampet_uret(rng: np.random.Generator, vurus_tip: str = "swirl", sr: int = ORNEK_HIZI) -> np.ndarray:
    """Noir caz fırça trampet: yumuşak süpürme ('swirl') veya aksanlı dokunuş ('tap')."""
    sure = 0.32 if vurus_tip == "swirl" else 0.14
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    gur = stereo_gurultu(rng, n, genislik=0.52)
    if vurus_tip == "swirl":
        firca = biquad_uygula(gur, [biquad_bandpass(4200.0, sr, q=0.75), biquad_lowpass(10200.0, sr)])
        zarf = np.sin(np.pi * np.clip(t / sure, 0.0, 1.0)) ** 1.3
        st = firca * zarf[:, None]
    else:
        firca = biquad_uygula(gur, [biquad_bandpass(3600.0, sr, q=0.9), biquad_lowpass(9800.0, sr)])
        deri = np.sin(2.0 * np.pi * 195.0 * t) * np.exp(-t / 0.024) * 0.38
        zarf = (1.0 - np.exp(-t / 0.002)) * np.exp(-t / 0.036)
        st = firca * zarf[:, None] + stereo_yap(deri)
    st = gecis_uygula(st, giris_ms=2.0, cikis_ms=16.0, sr=sr)
    tepe = float(np.max(np.abs(st)))
    if tepe > 1e-12:
        st /= tepe
    return st


def _tom_dolgu_uret(rng: np.random.Generator, f0: float = 105.0, sr: int = ORNEK_HIZI) -> np.ndarray:
    """Geçiş dolguları için sıcak alçalan tom/perküsyon."""
    sure = 0.24
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    f = f0 * (0.78 + 0.55 * np.exp(-t / 0.032))
    faz = 2.0 * np.pi * np.cumsum(f) / sr
    env = (1.0 - np.exp(-t / 0.002)) * np.exp(-t / 0.068)
    govde = (0.82 * np.sin(faz) + 0.25 * np.sin(2.0 * faz)) * env
    govde = alt_bas_doygunluk(govde, drive=1.9, asym=0.20, karisim=0.65)
    deri = biquad_uygula(rng.standard_normal(n), biquad_bandpass(1800.0, sr, q=1.3)) * np.exp(-t / 0.006) * 0.30
    mono = gecis_uygula(govde + deri, giris_ms=0.8, cikis_ms=14.0, sr=sr)
    tepe = float(np.max(np.abs(mono)))
    if tepe > 1e-12:
        mono /= tepe
    return mono


def _saat_tik_uret(rng: np.random.Generator, vurgu: bool = False, sr: int = ORNEK_HIZI) -> np.ndarray:
    """Gerilim tarzı için sıkı 16'lık mekanik saat tiki."""
    sure = 0.048
    n = int(round(sure * sr))
    t = np.arange(n, dtype=np.float64) / sr
    f_olcek = 1.12 if vurgu else 0.96
    metal = (
        0.52 * np.sin(2.0 * np.pi * 3650.0 * f_olcek * t) * np.exp(-t / 0.0042)
        + 0.36 * np.sin(2.0 * np.pi * 6200.0 * f_olcek * t + 0.8) * np.exp(-t / 0.0030)
    )
    kasa = 0.45 * np.sin(2.0 * np.pi * 920.0 * f_olcek * t) * np.exp(-t / 0.0068)
    imp = biquad_uygula(rng.standard_normal(n), biquad_bandpass(4600.0, sr, q=1.8)) * np.exp(-t / 0.0018) * 0.35
    mono = gecis_uygula(metal + kasa + imp, giris_ms=0.3, cikis_ms=5.0, sr=sr)
    tepe = float(np.max(np.abs(mono)))
    if tepe > 1e-12:
        mono /= tepe
    return mono


def _rhodes_nota(f0: float, sure_sn: float, sr: int = ORNEK_HIZI) -> np.ndarray:
    """Sıcak FM Rhodes elektrik piyano notası."""
    n = max(16, int(round(sure_sn * sr)))
    t = np.arange(n, dtype=np.float64) / sr
    # Klasik Rhodes: 1:1 sıcak gövde + hafif 14:1 metal çubuk (tine) başlangıcı
    ind_govde = 0.85 * np.exp(-t / 0.28) + 0.14
    govde = np.sin(2.0 * np.pi * f0 * t + ind_govde * np.sin(2.0 * np.pi * f0 * t))
    tine = 0.16 * np.sin(2.0 * np.pi * min(sr * 0.40, f0 * 7.0) * t) * np.exp(-t / 0.045)
    iki = 0.22 * np.sin(2.0 * np.pi * (2.0 * f0) * t) * np.exp(-t / 0.38)
    zarf = (1.0 - np.exp(-t / 0.008)) * np.exp(-t / max(0.25, sure_sn * 0.55))
    y = (govde + tine + iki) * zarf
    return gecis_uygula(y, giris_ms=2.0, cikis_ms=min(40.0, sure_sn * 200.0), sr=sr)


def _pad_akor_uret(
    notalar_hz: list[float],
    sure_sn: float,
    sr: int,
    parlak: float = 0.22,
    testere: bool = False,
    faz_tohum: float = 0.0,
) -> np.ndarray:
    """Zengin detune stereo atmosfer/pad akoru."""
    sure_sn = max(float(sure_sn), 32.0 / sr)
    n = int(round(sure_sn * sr))
    t = np.arange(n, dtype=np.float64) / sr
    sol = np.zeros(n, dtype=np.float64)
    sag = np.zeros(n, dtype=np.float64)
    olcek = 1.0 / max(1.0, math.sqrt(len(notalar_hz)))

    for i, f0 in enumerate(notalar_hz):
        det = 0.0028 + 0.0007 * (i % 3)
        p0 = faz_tohum + i * 1.37
        if testere:
            s_l = bant_sinirli_testere(f0 * (1.0 - det), sure_sn, sr=sr, parlaklik_tau=sure_sn * 0.85, taban_parlaklik=parlak, faz0=p0, maks_harmonik=10)
            s_r = bant_sinirli_testere(f0 * (1.0 + det), sure_sn, sr=sr, parlaklik_tau=sure_sn * 0.85, taban_parlaklik=parlak, faz0=p0 + 0.9, maks_harmonik=10)
        else:
            s_l = (
                0.70 * np.sin(2.0 * np.pi * (f0 * (1.0 - det)) * t + p0)
                + 0.24 * np.sin(2.0 * np.pi * (2.0 * f0 * (1.0 - det)) * t + p0)
                + parlak * 0.20 * np.sin(2.0 * np.pi * (3.0 * f0) * t + p0)
            )
            s_r = (
                0.70 * np.sin(2.0 * np.pi * (f0 * (1.0 + det)) * t + p0 + 0.8)
                + 0.24 * np.sin(2.0 * np.pi * (2.0 * f0 * (1.0 + det)) * t + p0 + 0.8)
                + parlak * 0.20 * np.sin(2.0 * np.pi * (3.0 * f0) * t + p0 + 0.4)
            )
        sol += s_l * olcek
        sag += s_r * olcek

    # Yavaş nefes alan genlik hareketi
    nefes = 0.86 + 0.14 * np.sin(2.0 * np.pi * (0.35 / max(1.0, sure_sn * 0.25)) * t + faz_tohum)
    st = np.column_stack([sol * nefes, sag * nefes])
    return gecis_uygula(st, giris_ms=min(180.0, sure_sn * 180.0), cikis_ms=min(220.0, sure_sn * 200.0), sr=sr)


# ---------------------------------------------------------------------------
# 4 Müzik Tarzı Üreticisi
# ---------------------------------------------------------------------------


def _tekno_uret(
    n: int, sure_sn: float, bpm: float, rng: np.random.Generator, sr: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[float]]:
    """Tekno (Re minör): 4/4 kick, yuvarlanan bas, off-beat hat, karanlık stab + hipnotik arp."""
    beat_sn = 60.0 / bpm
    adim16 = beat_sn / 4.0
    n_adim = int(math.ceil(sure_sn / adim16)) + 1

    kat_kick = np.zeros((n, 2), dtype=np.float64)
    kat_bas = np.zeros((n, 2), dtype=np.float64)
    kat_hat = np.zeros((n, 2), dtype=np.float64)
    kat_davul = np.zeros((n, 2), dtype=np.float64)
    kat_pad = np.zeros((n, 2), dtype=np.float64)
    kat_melodi = np.zeros((n, 2), dtype=np.float64)
    kick_zamanlari: list[float] = []

    kick_hit = _kick_uret(rng, f_taban=47.0, f_tepe=165.0, uzunluk=min(0.36, beat_sn * 0.72), tik_gucu=0.52, drive=2.3, sr=sr)
    hat_kap = _hihat_uret(rng, acik=False, parlaklik=1.02, sr=sr)
    hat_acik = _hihat_uret(rng, acik=True, parlaklik=0.98, sr=sr)
    clap_hit = _clap_uret(rng, sr=sr)
    tom_alt = _tom_dolgu_uret(rng, f0=96.0, sr=sr)
    tom_ust = _tom_dolgu_uret(rng, f0=142.0, sr=sr)

    # Atmosfer: karanlık 8-vuruşluk Re minör evrilen pad (Dm9 -> Bbmaj7 -> Gm7 -> A7sus4)
    akorlar = [
        [_midi_hz(m) for m in (50, 57, 60, 64)],  # Dm9
        [_midi_hz(m) for m in (46, 53, 57, 62)],  # Bbmaj7
        [_midi_hz(m) for m in (43, 50, 55, 58)],  # Gm7
        [_midi_hz(m) for m in (45, 52, 57, 62)],  # A7sus4
    ]
    olcu_sn = 8.0 * beat_sn
    n_olcu = int(math.ceil(sure_sn / olcu_sn)) + 1
    for m_idx in range(n_olcu):
        t0 = m_idx * olcu_sn
        pad = _pad_akor_uret(akorlar[m_idx % len(akorlar)], olcu_sn + 0.30, sr=sr, parlak=0.20, testere=True, faz_tohum=m_idx * 0.9)
        _ekle(kat_pad, pad, t0, sr, kazanc=0.38)

    # Önbellekli sentez fonksiyonları (yüksek hız için)
    bas_cache: dict[tuple[int, int], np.ndarray] = {}
    stab_cache: dict[int, np.ndarray] = {}
    arp_cache: dict[tuple[int, int], np.ndarray] = {}

    def _tekno_bas_nota(midi: int, vurgu_tip: int) -> np.ndarray:
        key = (midi, vurgu_tip)
        if key not in bas_cache:
            f0 = _midi_hz(midi)
            dur = adim16 * (1.15 if vurgu_tip == 1 else 0.92)
            tau = 0.055 if vurgu_tip == 1 else 0.036
            tes = bant_sinirli_testere(f0, dur, sr=sr, parlaklik_tau=tau, taban_parlaklik=0.14, maks_harmonik=16)
            t = np.arange(tes.size, dtype=np.float64) / sr
            sub = np.sin(2.0 * np.pi * f0 * t) * 0.65
            env = (1.0 - np.exp(-t / 0.004)) * np.exp(-t / (dur * 0.62))
            nota = alt_bas_doygunluk((tes * 0.72 + sub) * env, drive=2.2, asym=0.22, karisim=0.72)
            bas_cache[key] = gecis_uygula(nota, giris_ms=1.5, cikis_ms=12.0, sr=sr)
        return bas_cache[key]

    def _tekno_stab(akor_idx: int) -> np.ndarray:
        if akor_idx not in stab_cache:
            dur = beat_sn * 0.68
            notalar = akorlar[akor_idx % len(akorlar)]
            n_s = int(round(dur * sr))
            t = np.arange(n_s, dtype=np.float64) / sr
            sol = np.zeros(n_s, dtype=np.float64)
            sag = np.zeros(n_s, dtype=np.float64)
            for j, f0 in enumerate(notalar):
                f_hi = f0 * 2.0
                sl = bant_sinirli_testere(f_hi * 0.996, dur, sr=sr, parlaklik_tau=0.065, taban_parlaklik=0.08, faz0=j * 0.7, maks_harmonik=12)
                sr_v = bant_sinirli_testere(f_hi * 1.004, dur, sr=sr, parlaklik_tau=0.065, taban_parlaklik=0.08, faz0=j * 1.3, maks_harmonik=12)
                sol += sl * 0.30
                sag += sr_v * 0.30
            env = (1.0 - np.exp(-t / 0.005)) * np.exp(-t / 0.12)
            st = np.column_stack([sol * env, sag * env])
            stab_cache[akor_idx] = gecis_uygula(st, giris_ms=2.0, cikis_ms=20.0, sr=sr)
        return stab_cache[akor_idx]

    def _tekno_arp(midi: int, v: int) -> np.ndarray:
        key = (midi, v)
        if key not in arp_cache:
            f0 = _midi_hz(midi)
            dur = adim16 * 1.35
            n_a = int(round(dur * sr))
            t = np.arange(n_a, dtype=np.float64) / sr
            ind = (2.2 if v == 1 else 1.4) * np.exp(-t / 0.045)
            fm = np.sin(2.0 * np.pi * f0 * t + ind * np.sin(2.0 * np.pi * (2.0 * f0) * t))
            tes = bant_sinirli_testere(f0, dur, sr=sr, parlaklik_tau=0.045, taban_parlaklik=0.10, maks_harmonik=10)
            env = (1.0 - np.exp(-t / 0.0025)) * np.exp(-t / (dur * 0.48))
            arp_cache[key] = gecis_uygula((0.58 * fm + 0.48 * tes) * env, giris_ms=1.0, cikis_ms=12.0, sr=sr)
        return arp_cache[key]

    bas_kokler = [38, 38, 34, 31, 33, 38, 36, 33]  # D2, D2, Bb1, G1, A1...
    arp_dizi = [62, 65, 69, 72, 74, 69, 65, 67, 62, 69, 72, 76, 74, 72, 69, 65]  # Re minör 9

    for adim in range(n_adim):
        t0 = adim * adim16
        if t0 >= sure_sn:
            break
        vurus = adim // 4
        ic = adim % 4
        v4 = vurus % 4
        v8 = vurus % 8
        olcu_idx = vurus // 8
        kok = bas_kokler[(vurus // 4) % len(bas_kokler)]

        # 4/4 Kick + 8 vuruşta bir geçiş dolgusu (v8 == 7)
        if ic == 0:
            if not (v8 == 7 and vurus > 0):
                _ekle(kat_kick, kick_hit, t0, sr, kazanc=0.98)
                kick_zamanlari.append(t0)
            else:
                # 8. vuruşta hafif kick + geçiş dolgusu
                _ekle(kat_kick, kick_hit, t0, sr, kazanc=0.88)
                kick_zamanlari.append(t0)
        elif v8 == 7 and ic in (2, 3):
            # 8 vuruşta bir hızlı dolgu (tom + çift kick pickup)
            _ekle(kat_davul, pan_uygula(tom_ust if ic == 2 else tom_alt, -0.35 if ic == 2 else 0.35), t0, sr, kazanc=0.58)
            if ic == 3:
                _ekle(kat_kick, kick_hit, t0, sr, kazanc=0.68)
                kick_zamanlari.append(t0)

        # 2 ve 4. vuruşlarda sıkı clap (4 vuruşta bir küçük hayalet vurgu)
        if ic == 0 and v4 in (1, 3):
            _ekle(kat_davul, clap_hit, t0, sr, kazanc=0.56)
        elif v4 == 3 and ic == 3:
            _ekle(kat_davul, clap_hit, t0, sr, kazanc=0.22)

        # Off-beat açık hi-hat (ic == 2) + 16'lık ince kapalı hat
        if ic == 2:
            pan_h = -0.22 if (vurus % 2 == 0) else 0.22
            _ekle(kat_hat, pan_uygula(hat_acik, pan_h), t0, sr, kazanc=0.40 if v8 != 7 else 0.28)
        elif ic in (1, 3):
            _ekle(kat_hat, pan_uygula(hat_kap, 0.28 if ic == 1 else -0.28), t0, sr, kazanc=0.22)

        # Yuvarlanan 16'lık tekno bası (kick üzerinde hafif, offbeat güçlü)
        if ic in (1, 2, 3):
            bas_midi = kok + (12 if (v4 == 3 and ic == 3) else 0)
            vel = (0.68, 0.94, 0.78)[ic - 1]
            _ekle(kat_bas, _tekno_bas_nota(bas_midi, 1 if ic == 2 else 0), t0, sr, kazanc=0.62 * vel)

        # Karanlık senkoplu stab (her 4 vuruşta bir varyasyonlu)
        if (v4 == 0 and ic == 3) or (v4 == 2 and ic == 2) or (v8 == 6 and ic == 3):
            _ekle(kat_melodi, _tekno_stab(olcu_idx), t0, sr, kazanc=0.56)

        # Yoğunluk 3: hipnotik 16'lık arp (stereo ping-pong)
        if ic != 0 or (vurus % 2 == 1):
            nota_m = arp_dizi[adim % len(arp_dizi)]
            if v8 >= 6:
                nota_m += 2 if nota_m == 69 else 0
            pan_a = -0.45 if (adim % 2 == 0) else 0.45
            _ekle(kat_melodi, pan_uygula(_tekno_arp(nota_m, 1 if ic == 2 else 0), pan_a), t0, sr, kazanc=0.34)

    kat_pad = biquad_uygula(kat_pad, [biquad_highpass(160.0, sr), biquad_lowpass(2400.0, sr)])
    kat_bas = biquad_uygula(kat_bas, [biquad_highpass(32.0, sr), biquad_lowpass(1900.0, sr)])
    kat_melodi = biquad_uygula(kat_melodi, [biquad_highpass(220.0, sr), biquad_lowpass(7200.0, sr)])
    return kat_kick, kat_bas, kat_hat, kat_davul, kat_pad, kat_melodi, kick_zamanlari


def _funk_uret(
    n: int, sure_sn: float, bpm: float, rng: np.random.Generator, sr: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[float]]:
    """Funk (Re Dorian): oyuncu Karplus-Strong pluck bas, clap, swing hat, mızıkamsı/pizzicato melodi."""
    beat_sn = 60.0 / bpm
    adim16 = beat_sn / 4.0
    n_adim = int(math.ceil(sure_sn / adim16)) + 1

    kat_kick = np.zeros((n, 2), dtype=np.float64)
    kat_bas = np.zeros((n, 2), dtype=np.float64)
    kat_hat = np.zeros((n, 2), dtype=np.float64)
    kat_davul = np.zeros((n, 2), dtype=np.float64)
    kat_pad = np.zeros((n, 2), dtype=np.float64)
    kat_melodi = np.zeros((n, 2), dtype=np.float64)
    kick_zamanlari: list[float] = []

    kick_hit = _kick_uret(rng, f_taban=54.0, f_tepe=170.0, uzunluk=0.25, tik_gucu=0.58, drive=2.0, sr=sr)
    hat_kap = _hihat_uret(rng, acik=False, parlaklik=1.08, sr=sr)
    hat_acik = _hihat_uret(rng, acik=True, parlaklik=1.04, sr=sr)
    clap_hit = _clap_uret(rng, sr=sr)
    tom_hit = _tom_dolgu_uret(rng, f0=128.0, sr=sr)

    # Atmosfer: sıcak Dm9 -> G13 elektrik piyano/org pad
    akorlar = [
        [_midi_hz(m) for m in (50, 57, 60, 64)],  # Dm9
        [_midi_hz(m) for m in (55, 59, 62, 65)],  # G7/13
    ]
    olcu_sn = 4.0 * beat_sn
    for m_idx in range(int(math.ceil(sure_sn / olcu_sn)) + 1):
        pad = _pad_akor_uret(akorlar[m_idx % 2], olcu_sn + 0.25, sr=sr, parlak=0.26, testere=False, faz_tohum=m_idx * 1.1)
        _ekle(kat_pad, pad, m_idx * olcu_sn, sr, kazanc=0.36)

    bas_cache: dict[tuple[int, int], np.ndarray] = {}
    pizz_cache: dict[int, np.ndarray] = {}
    mizika_cache: dict[int, np.ndarray] = {}

    def _funk_bas(midi: int, slap: int) -> np.ndarray:
        key = (midi, slap)
        if key not in bas_cache:
            f0 = _midi_hz(midi)
            dur = adim16 * (2.2 if slap == 0 else 1.35)
            ks = karplus_strong(f0, dur, rng, sonum=0.992, parlaklik=0.72 if slap else 0.56, vurgu_konum=0.16, sr=sr)
            t = np.arange(ks.size, dtype=np.float64) / sr
            sub = np.sin(2.0 * np.pi * f0 * t) * np.exp(-t / (dur * 0.55)) * 0.55
            nota = alt_bas_doygunluk(ks * 0.85 + sub, drive=2.1, asym=0.24, karisim=0.68)
            bas_cache[key] = gecis_uygula(nota, giris_ms=1.0, cikis_ms=14.0, sr=sr)
        return bas_cache[key]

    def _pizz_nota(midi: int) -> np.ndarray:
        if midi not in pizz_cache:
            f0 = _midi_hz(midi)
            dur = adim16 * 1.75
            ks = karplus_strong(f0, dur, rng, sonum=0.988, parlaklik=0.62, vurgu_konum=0.24, sr=sr)
            pizz_cache[midi] = gecis_uygula(ks, giris_ms=0.8, cikis_ms=16.0, sr=sr)
        return pizz_cache[midi]

    def _mizika_nota(midi: int) -> np.ndarray:
        """Kısa mızıkamsı/clavinet FM kamışlı melodi notası."""
        if midi not in mizika_cache:
            f0 = _midi_hz(midi)
            dur = adim16 * 2.1
            n_m = int(round(dur * sr))
            t = np.arange(n_m, dtype=np.float64) / sr
            vib = 1.0 + 0.008 * np.sin(2.0 * np.pi * 6.2 * t)
            f_t = f0 * vib
            faz = 2.0 * np.pi * np.cumsum(f_t) / sr
            # Kamışlı 1.+2.+3.+5. harmonik + hafif FM ısırığı
            sig = np.sin(faz + 0.9 * np.exp(-t / 0.06) * np.sin(2.0 * faz))
            sig += 0.36 * np.sin(3.0 * faz) + 0.18 * np.sin(5.0 * faz)
            env = (1.0 - np.exp(-t / 0.014)) * np.exp(-t / (dur * 0.55))
            sig = yumusak_doygunluk(sig * env, drive=1.6)
            mizika_cache[midi] = gecis_uygula(sig, giris_ms=2.0, cikis_ms=18.0, sr=sr)
        return mizika_cache[midi]

    # 16 adımlık (4 vuruşluk) senkoplu funk bas kalıpları (A ve B varyasyonu)
    bas_a = {0: (38, 0), 3: (38, 1), 6: (41, 0), 8: (43, 0), 10: (45, 1), 12: (50, 1), 14: (48, 0)}
    bas_b = {0: (38, 0), 2: (50, 1), 6: (43, 0), 7: (45, 0), 10: (48, 1), 12: (45, 0), 14: (43, 0), 15: (41, 1)}

    # Oyuncu pizzicato ve mızıka motifleri (16 adım)
    pizz_kalip = {0: 69, 3: 72, 6: 74, 10: 72, 12: 69, 14: 67}
    mizika_kalip = {2: 74, 5: 77, 8: 76, 11: 72, 14: 74}

    swing = 0.20 * adim16  # Gerçek swing 16'lık gecikmesi

    for adim in range(n_adim):
        ic = adim % 4
        t0 = adim * adim16 + (swing if (adim % 2 == 1) else 0.0)
        if t0 >= sure_sn:
            break
        vurus = adim // 4
        v4 = vurus % 4
        v8 = vurus % 8
        bar_adim = adim % 16
        ikinci_bar = (vurus // 4) % 2 == 1

        # Senkoplu funk kick
        if bar_adim in (0, 7, 10) or (ikinci_bar and bar_adim == 14):
            _ekle(kat_kick, kick_hit, t0, sr, kazanc=0.95)
            kick_zamanlari.append(t0)

        # 2 ve 4'te net clap + 8 vuruşta bir geçiş dolgusu
        if bar_adim in (4, 12):
            _ekle(kat_davul, clap_hit, t0, sr, kazanc=0.68)
        elif v8 == 7 and ic in (1, 2, 3):
            if ic == 1:
                _ekle(kat_davul, clap_hit, t0, sr, kazanc=0.35)
            else:
                _ekle(kat_davul, pan_uygula(tom_hit, -0.35 if ic == 2 else 0.35), t0, sr, kazanc=0.52)

        # Swing hi-hat (16'lık dans eden aksanlar + bar sonu açık hat)
        if bar_adim == 14:
            _ekle(kat_hat, pan_uygula(hat_acik, 0.30), t0, sr, kazanc=0.34)
        else:
            vel_h = 0.30 if (ic == 0) else (0.24 if ic == 2 else 0.14)
            _ekle(kat_hat, pan_uygula(hat_kap, 0.25 if adim % 2 == 0 else -0.25), t0, sr, kazanc=vel_h)

        # Oyuncu pluck bas
        kalip = bas_b if ikinci_bar else bas_a
        if bar_adim in kalip:
            midi, slap = kalip[bar_adim]
            _ekle(kat_bas, _funk_bas(midi, slap), t0, sr, kazanc=0.68)

        # Yoğunluk 3: pizzicato + kısa mızıkamsı soru-cevap
        if bar_adim in pizz_kalip:
            nota_m = pizz_kalip[bar_adim] + (2 if ikinci_bar and bar_adim == 14 else 0)
            _ekle(kat_melodi, pan_uygula(_pizz_nota(nota_m), -0.36), t0, sr, kazanc=0.52)
        if ikinci_bar and bar_adim in mizika_kalip:
            _ekle(kat_melodi, pan_uygula(_mizika_nota(mizika_kalip[bar_adim]), 0.38), t0, sr, kazanc=0.40)

    kat_pad = biquad_uygula(kat_pad, [biquad_highpass(180.0, sr), biquad_lowpass(3200.0, sr)])
    kat_bas = biquad_uygula(kat_bas, [biquad_highpass(35.0, sr), biquad_lowpass(2600.0, sr)])
    kat_melodi = biquad_uygula(kat_melodi, [biquad_highpass(260.0, sr), biquad_lowpass(7800.0, sr)])
    return kat_kick, kat_bas, kat_hat, kat_davul, kat_pad, kat_melodi, kick_zamanlari


def _noir_uret(
    n: int, sure_sn: float, bpm: float, rng: np.random.Generator, sr: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[float]]:
    """Noir (Re minör caz): kontrbasımsı bas, fırça trampet, Rhodes akorları, yavaş arpej."""
    beat_sn = 60.0 / bpm
    adim8 = beat_sn / 2.0
    n_vurus = int(math.ceil(sure_sn / beat_sn)) + 1

    kat_kick = np.zeros((n, 2), dtype=np.float64)
    kat_bas = np.zeros((n, 2), dtype=np.float64)
    kat_hat = np.zeros((n, 2), dtype=np.float64)
    kat_davul = np.zeros((n, 2), dtype=np.float64)
    kat_pad = np.zeros((n, 2), dtype=np.float64)
    kat_melodi = np.zeros((n, 2), dtype=np.float64)
    kick_zamanlari: list[float] = []

    kick_hit = _kick_uret(rng, f_taban=50.0, f_tepe=112.0, uzunluk=0.30, tik_gucu=0.14, drive=1.7, sr=sr)
    firca_swirl = _firca_trampet_uret(rng, "swirl", sr=sr)
    firca_tap = _firca_trampet_uret(rng, "tap", sr=sr)

    # Caz-noir akor ilerleyişi (her biri 4 vuruş): Dm9 -> Dm9/C -> Bbmaj7 -> A7b9
    akor_midiler = [
        (50, 57, 60, 64, 65),  # Dm9
        (48, 57, 62, 64, 65),  # Dm9/C
        (46, 53, 57, 62, 64),  # Bbmaj7#11
        (45, 52, 55, 58, 61),  # A7b9
    ]
    # Yürüyen kontrbas (her 4 vuruşluk ölçü için 4 vuruşluk yürüyüş)
    bas_yuruyus = [
        [38, 41, 45, 43],  # D2 - F2 - A2 - G2
        [36, 40, 43, 41],  # C2 - E2 - G2 - F2
        [34, 38, 41, 40],  # Bb1 - D2 - F2 - E2
        [33, 37, 40, 39],  # A1 - C#2 - E2 - Eb2 (kromatik dönüş)
    ]

    # Atmosfer: dumanlı kadife noir pad
    olcu_sn = 4.0 * beat_sn
    for m_idx in range(int(math.ceil(sure_sn / olcu_sn)) + 1):
        notalar = [_midi_hz(m) for m in akor_midiler[m_idx % 4][:4]]
        pad = _pad_akor_uret(notalar, olcu_sn + 0.40, sr=sr, parlak=0.14, testere=False, faz_tohum=m_idx * 1.4)
        _ekle(kat_pad, pad, m_idx * olcu_sn, sr, kazanc=0.38)

    kontrbas_cache: dict[int, np.ndarray] = {}
    rhodes_cache: dict[int, np.ndarray] = {}
    arp_cache: dict[int, np.ndarray] = {}

    def _kontrbas_nota(midi: int) -> np.ndarray:
        if midi not in kontrbas_cache:
            f0 = _midi_hz(midi)
            dur = beat_sn * 1.05
            ks = karplus_strong(f0, dur, rng, sonum=0.994, parlaklik=0.34, vurgu_konum=0.32, sr=sr)
            t = np.arange(ks.size, dtype=np.float64) / sr
            # Ahşap gövde rezonansı + sıcak temel
            govde = (
                0.70 * np.sin(2.0 * np.pi * f0 * t) * np.exp(-t / (dur * 0.65))
                + 0.25 * np.sin(2.0 * np.pi * (2.0 * f0) * t) * np.exp(-t / (dur * 0.35))
            )
            nota = alt_bas_doygunluk(ks * 0.65 + govde * 0.85, drive=1.8, asym=0.18, karisim=0.60)
            kontrbas_cache[midi] = gecis_uygula(nota, giris_ms=4.0, cikis_ms=28.0, sr=sr)
        return kontrbas_cache[midi]

    def _noir_rhodes(akor_idx: int) -> np.ndarray:
        if akor_idx not in rhodes_cache:
            dur = olcu_sn * 0.92
            n_r = int(round(dur * sr))
            st = np.zeros((n_r, 2), dtype=np.float64)
            panlar = [-0.42, -0.18, 0.05, 0.24, 0.44]
            for j, m in enumerate(akor_midiler[akor_idx % 4]):
                gec = int(round(j * 0.022 * sr))
                if gec >= n_r - 32:
                    continue
                nota = _rhodes_nota(_midi_hz(m), (n_r - gec) / sr, sr=sr)
                uz = min(n_r - gec, nota.size)
                st[gec : gec + uz] += pan_uygula(nota[:uz] * 0.26, panlar[j % len(panlar)])
            # Klasik stereo Rhodes tremolo
            t = np.arange(n_r, dtype=np.float64) / sr
            f_tr = (bpm / 60.0) * 0.75
            st[:, 0] *= 0.82 + 0.18 * np.sin(2.0 * np.pi * f_tr * t)
            st[:, 1] *= 0.82 - 0.18 * np.sin(2.0 * np.pi * f_tr * t)
            rhodes_cache[akor_idx] = st
        return rhodes_cache[akor_idx]

    def _noir_arp(midi: int) -> np.ndarray:
        if midi not in arp_cache:
            f0 = _midi_hz(midi)
            dur = beat_sn * 1.45
            ks = karplus_strong(f0, dur, rng, sonum=0.994, parlaklik=0.46, vurgu_konum=0.28, sr=sr)
            rh = _rhodes_nota(f0, dur, sr=sr)
            arp_cache[midi] = gecis_uygula(ks * 0.55 + rh * 0.55, giris_ms=3.0, cikis_ms=35.0, sr=sr)
        return arp_cache[midi]

    swing8 = 0.30 * adim8  # Caz üçleme swing hissi
    arp_sirasi = [62, 65, 69, 72, 76, 74, 72, 69]

    for v in range(n_vurus):
        t0 = v * beat_sn
        if t0 >= sure_sn:
            break
        v4 = v % 4
        v8 = v % 8
        bar_idx = (v // 4) % 4

        # Yürüyen kontrbas (yoğunluk >= 1)
        bas_midi = bas_yuruyus[bar_idx][v4]
        _ekle(kat_bas, _kontrbas_nota(bas_midi), t0, sr, kazanc=0.72)
        # 8 vuruşta bir yumuşak geçiş çekmesi (skip note)
        if v8 == 7:
            _ekle(kat_bas, _kontrbas_nota(bas_midi - 1), t0 + adim8 + swing8, sr, kazanc=0.42)

        # Fırça trampet kalıbı (yoğunluk >= 1 hat/fırça, yoğunluk >= 2 davul)
        _ekle(kat_hat, pan_uygula(firca_swirl, -0.18 if v % 2 == 0 else 0.18), t0, sr, kazanc=0.32)
        if v4 in (1, 3):
            _ekle(kat_davul, pan_uygula(firca_tap, 0.12), t0, sr, kazanc=0.50)
            _ekle(kat_hat, pan_uygula(firca_tap, -0.25), t0 + adim8 + swing8, sr, kazanc=0.22)
        elif v8 == 7:
            _ekle(kat_davul, pan_uygula(firca_swirl, 0.0), t0 + adim8, sr, kazanc=0.46)

        # Yumuşak caz kick
        if v4 == 0 or (v8 == 6 and v > 0):
            _ekle(kat_kick, kick_hit, t0, sr, kazanc=0.68)
            kick_zamanlari.append(t0)

        # Rhodes akorları (ölçü başında + 4. vuruşun swing yarısında hafif senkop)
        if v4 == 0:
            _ekle(kat_melodi, _noir_rhodes(bar_idx), t0, sr, kazanc=0.74)
        elif v8 == 3:
            parca_rh = _noir_rhodes((bar_idx + 1) % 4)[: int(beat_sn * 1.1 * sr)]
            _ekle(kat_melodi, gecis_uygula(parca_rh, giris_ms=2.0, cikis_ms=25.0, sr=sr), t0 + adim8 + swing8, sr, kazanc=0.36)

        # Yavaş arpej (her 2 vuruşta bir gezinen notalar)
        if v % 2 == 1:
            m_arp = arp_sirasi[(v // 2) % len(arp_sirasi)]
            pan_a = -0.38 if (v % 4 == 1) else 0.38
            _ekle(kat_melodi, pan_uygula(_noir_arp(m_arp), pan_a), t0 + (0.0 if v4 == 1 else adim8 * 0.5), sr, kazanc=0.42)

    kat_pad = biquad_uygula(kat_pad, [biquad_highpass(150.0, sr), biquad_lowpass(2200.0, sr)])
    kat_bas = biquad_uygula(kat_bas, [biquad_highpass(34.0, sr), biquad_lowpass(1400.0, sr)])
    kat_melodi = biquad_uygula(kat_melodi, [biquad_highpass(180.0, sr), biquad_lowpass(5800.0, sr)])
    return kat_kick, kat_bas, kat_hat, kat_davul, kat_pad, kat_melodi, kick_zamanlari


def _gerilim_uret(
    n: int, sure_sn: float, bpm: float, rng: np.random.Generator, sr: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[float]]:
    """Gerilim (Re Frigyen): 16'lık saat tiki, titreşen bas, dizonans yaylı pad, kick dolguları."""
    beat_sn = 60.0 / bpm
    adim16 = beat_sn / 4.0
    n_adim = int(math.ceil(sure_sn / adim16)) + 1

    kat_kick = np.zeros((n, 2), dtype=np.float64)
    kat_bas = np.zeros((n, 2), dtype=np.float64)
    kat_hat = np.zeros((n, 2), dtype=np.float64)
    kat_davul = np.zeros((n, 2), dtype=np.float64)
    kat_pad = np.zeros((n, 2), dtype=np.float64)
    kat_melodi = np.zeros((n, 2), dtype=np.float64)
    kick_zamanlari: list[float] = []

    kick_hit = _kick_uret(rng, f_taban=44.0, f_tepe=145.0, uzunluk=0.40, tik_gucu=0.42, drive=2.4, sr=sr)
    tom_derin = _tom_dolgu_uret(rng, f0=84.0, sr=sr)
    tom_orta = _tom_dolgu_uret(rng, f0=124.0, sr=sr)
    tik_vurgu = _saat_tik_uret(rng, vurgu=True, sr=sr)
    tik_normal = _saat_tik_uret(rng, vurgu=False, sr=sr)

    # Atmosfer: dizonans yaylı pad (yakın minör-ikili sürtünmeler: D + Eb, A + Bb)
    dizonans_akorlar = [
        [_midi_hz(m) for m in (50, 57, 62, 63, 70)],  # D3, A3, D4, Eb4, Bb4
        [_midi_hz(m) for m in (50, 56, 62, 65, 69)],  # D3, Ab3, D4, F4, A4
    ]
    olcu_sn = 8.0 * beat_sn
    for m_idx in range(int(math.ceil(sure_sn / olcu_sn)) + 1):
        pad = _pad_akor_uret(dizonans_akorlar[m_idx % 2], olcu_sn + 0.40, sr=sr, parlak=0.34, testere=True, faz_tohum=m_idx * 1.7)
        _ekle(kat_pad, pad, m_idx * olcu_sn, sr, kazanc=0.42)

    bas_cache: dict[tuple[int, int], np.ndarray] = {}
    ost_cache: dict[int, np.ndarray] = {}

    def _gerilim_bas(midi: int, vurgu: int) -> np.ndarray:
        key = (midi, vurgu)
        if key not in bas_cache:
            f0 = _midi_hz(midi)
            dur = adim16 * (1.85 if vurgu else 1.15)
            s1 = bant_sinirli_testere(f0 * 0.994, dur, sr=sr, parlaklik_tau=0.075, taban_parlaklik=0.16, maks_harmonik=14)
            s2 = bant_sinirli_testere(f0 * 1.006, dur, sr=sr, parlaklik_tau=0.075, taban_parlaklik=0.16, maks_harmonik=14)
            t = np.arange(s1.size, dtype=np.float64) / sr
            sub = np.sin(2.0 * np.pi * f0 * t) * 0.72
            env = (1.0 - np.exp(-t / 0.005)) * np.exp(-t / (dur * 0.60))
            nota = alt_bas_doygunluk((0.45 * (s1 + s2) + sub) * env, drive=2.3, asym=0.24, karisim=0.76)
            bas_cache[key] = gecis_uygula(nota, giris_ms=1.5, cikis_ms=12.0, sr=sr)
        return bas_cache[key]

    def _spiccato_nota(midi: int) -> np.ndarray:
        if midi not in ost_cache:
            f0 = _midi_hz(midi)
            dur = adim16 * 1.25
            ks = karplus_strong(f0, dur, rng, sonum=0.985, parlaklik=0.72, vurgu_konum=0.15, sr=sr)
            tes = bant_sinirli_testere(f0, dur, sr=sr, parlaklik_tau=0.035, taban_parlaklik=0.12, maks_harmonik=12)
            t = np.arange(ks.size, dtype=np.float64) / sr
            env = (1.0 - np.exp(-t / 0.004)) * np.exp(-t / (dur * 0.42))
            ost_cache[midi] = gecis_uygula((0.55 * ks + 0.55 * tes[: ks.size]) * env, giris_ms=1.0, cikis_ms=10.0, sr=sr)
        return ost_cache[midi]

    bas_kokler = [38, 38, 39, 38, 38, 36, 34, 37]  # D2, D2, Eb2, D2, D2, C2, Bb1, C#2
    ostinato = [62, 63, 62, 69, 62, 63, 65, 63, 62, 63, 62, 70, 69, 65, 63, 62]

    for adim in range(n_adim):
        t0 = adim * adim16
        if t0 >= sure_sn:
            break
        vurus = adim // 4
        ic = adim % 4
        v4 = vurus % 4
        v8 = vurus % 8
        kok = bas_kokler[(vurus // 4) % len(bas_kokler)]

        # 16'lık mekanik saat tiki (sürekli nabız + stereo hareket)
        pan_t = -0.32 if (adim % 2 == 0) else 0.32
        if ic == 0:
            _ekle(kat_hat, pan_uygula(tik_vurgu, pan_t * 0.5), t0, sr, kazanc=0.46)
        else:
            _ekle(kat_hat, pan_uygula(tik_normal, pan_t), t0, sr, kazanc=0.28 if ic == 2 else 0.20)

        # Titreşen 8'lik/16'lık gerilim bası
        if ic in (0, 2) or (v4 == 3 and ic == 3):
            vel_b = 0.92 if ic == 0 else (0.72 if ic == 2 else 0.58)
            _ekle(kat_bas, _gerilim_bas(kok, 1 if ic == 0 else 0), t0, sr, kazanc=0.66 * vel_b)

        # Kalp atışı kick + 4 ve 8 vuruşta dramatik kick/tom dolguları
        if (v4 == 0 and ic == 0) or (v4 == 0 and ic == 3) or (v4 == 2 and ic == 0):
            _ekle(kat_kick, kick_hit, t0, sr, kazanc=0.96 if ic == 0 else 0.72)
            kick_zamanlari.append(t0)
        if v4 == 3 and ic in (2, 3):
            _ekle(kat_davul, pan_uygula(tom_derin, -0.25 if ic == 2 else 0.25), t0, sr, kazanc=0.58)
        if v8 == 7 and ic in (0, 1, 2, 3):
            # 8. vuruşta yükselen sinematik kick/tom dolgu dizisi
            guc = 0.45 + 0.16 * ic
            _ekle(kat_davul, pan_uygula(tom_orta if ic < 2 else tom_derin, -0.4 + 0.26 * ic), t0, sr, kazanc=guc)
            if ic in (2, 3):
                _ekle(kat_kick, kick_hit, t0, sr, kazanc=0.80)
                kick_zamanlari.append(t0)

        # Yoğunluk 3: acil staccato Frigyen yaylı ostinato
        m_ost = ostinato[adim % len(ostinato)]
        if v8 >= 6 and ic == 0:
            m_ost += 12  # 8 vuruş sonunda bir oktav sıçrama
        pan_o = -0.35 if (adim % 4 in (0, 1)) else 0.35
        _ekle(kat_melodi, pan_uygula(_spiccato_nota(m_ost), pan_o), t0, sr, kazanc=0.40 if ic == 0 else 0.28)

    kat_pad = biquad_uygula(kat_pad, [biquad_highpass(180.0, sr), biquad_lowpass(3600.0, sr)])
    kat_bas = biquad_uygula(kat_bas, [biquad_highpass(30.0, sr), biquad_lowpass(1750.0, sr)])
    kat_melodi = biquad_uygula(kat_melodi, [biquad_highpass(240.0, sr), biquad_lowpass(7400.0, sr)])
    return kat_kick, kat_bas, kat_hat, kat_davul, kat_pad, kat_melodi, kick_zamanlari


_TARZ_URETICILER = {
    "tekno": _tekno_uret,
    "funk": _funk_uret,
    "noir": _noir_uret,
    "gerilim": _gerilim_uret,
}

# Tarza özgü yan-zincir derinliği (dB), reverb oranı ve stereo genişlik
_TARZ_PARAM = {
    "tekno": (4.8, 0.22, 1.24, 0.80),
    "funk": (2.8, 0.17, 1.20, 0.55),
    "noir": (1.8, 0.28, 1.26, 1.15),
    "gerilim": (3.4, 0.25, 1.28, 1.00),
}


def muzik_uret(
    sure_sn: float,
    bpm: float,
    tarz: str,
    bolumler: list[dict[str, Any]] | None,
    sus: list[dict[str, Any]] | None,
    rng: np.random.Generator,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """Tarza, BPM'e, bölüm yoğunluğuna ve sus aralıklarına tam uyumlu stereo müzik üretir."""
    if tarz not in _TARZ_URETICILER:
        gecerli = ", ".join(TARZ_ADLARI)
        raise ValueError(f"Bilinmeyen müzik tarzı: '{tarz}'. Geçerli tarzlar: {gecerli}")
    if sure_sn <= 0.0:
        raise ValueError(f"Geçersiz süre (sureSn > 0 olmalı): {sure_sn}")
    if bpm <= 0.0:
        raise ValueError(f"Geçersiz BPM (bpm > 0 olmalı): {bpm}")

    n = int(round(sure_sn * sr))
    m_atm, m_bas_hat, m_davul, m_melodi = _yogunluk_zarflari(n, sure_sn, bolumler, sr)

    kat_kick, kat_bas, kat_hat, kat_davul, kat_pad, kat_melodi, kick_zamanlari = _TARZ_URETICILER[tarz](
        n, sure_sn, bpm, rng, sr
    )

    sc_db, wet_oran, genislik, rev_rt = _TARZ_PARAM[tarz]
    beat_sn = 60.0 / bpm
    sc_kazanc = _kick_yan_zincir_kazanci(n, kick_zamanlari, m_davul, sc_db, min(0.28 * beat_sn, 0.22), sr)

    # Katman yoğunluğu + kick yan-zincir pompası
    kick_aktif = kat_kick * m_davul[:, None]
    davul_aktif = kat_davul * m_davul[:, None]
    hat_aktif = kat_hat * m_bas_hat[:, None]
    bas_aktif = kat_bas * (m_bas_hat * sc_kazanc)[:, None]
    pad_aktif = kat_pad * (m_atm * sc_kazanc)[:, None]
    melodi_aktif = kat_melodi * (m_melodi * sc_kazanc)[:, None]

    # "sus" aralıkları (8 ms kesim) + son 2.5 sn imzaya yer açan sönüm
    sus_m = _sus_maskesi(n, sure_sn, sus, sr)
    bitis_m = np.ones(n, dtype=np.float64)
    sonum_sn = min(2.5, sure_sn * 0.45) if sure_sn <= 2.7 else 2.5
    bas_sonum = max(0, int(round((sure_sn - sonum_sn) * sr)))
    bit_sonum = max(bas_sonum + 1, int(round((sure_sn - min(0.32, sonum_sn * 0.2)) * sr)))
    bit_sonum = min(n, bit_sonum)
    if bit_sonum > bas_sonum:
        u_s = np.linspace(0.0, 1.0, bit_sonum - bas_sonum)
        bitis_m[bas_sonum:bit_sonum] = (0.5 * (1.0 + np.cos(np.pi * u_s))) ** 1.45
    if bit_sonum < n:
        bitis_m[bit_sonum:] = 0.0

    kuru_kapisi = sus_m * bitis_m

    kuru = (kick_aktif + davul_aktif + hat_aktif + bas_aktif + pad_aktif + melodi_aktif) * kuru_kapisi[:, None]

    # Reverb gönderimi (alt bas ve kick hariç; kuru kapısı sonrası beslenir -> sus'ta kuyruk doğal süzülür)
    rev_gonder = (pad_aktif * 0.90 + melodi_aktif * 0.85 + davul_aktif * 0.45 + hat_aktif * 0.28) * kuru_kapisi[:, None]
    ir = oda_reverb_ir(
        rng,
        sure_sn=min(1.25, max(0.55, rev_rt * 1.15)),
        rt60_alt=rev_rt,
        rt60_orta=rev_rt * 0.72,
        rt60_ust=rev_rt * 0.36,
        on_gecikme_ms=14.0,
        sr=sr,
    )
    islak = fft_konvolusyon(rev_gonder, ir)

    # Sus aralıklarında reverb kuyruğu en çok -20 dB seviyesinde temiz kalsın
    hedef_sus_wet = min(1.0, db_to_lin(-20.0) / max(wet_oran, 1e-6))
    rev_sus_kaz = hedef_sus_wet + (1.0 - hedef_sus_wet) * sus_m
    islak *= (wet_oran * rev_sus_kaz)[:, None]

    toplam = kuru + islak
    toplam = _stereo_genislik(toplam, genislik=genislik, sr=sr)

    # Telefon hoparlöründe dolu orta-üst denge + DC temizliği
    toplam = biquad_uygula(
        toplam,
        [
            biquad_highpass(28.0, sr, q=0.70710678),
            biquad_peaking(260.0, sr, db=1.2, q=0.85),
            biquad_highshelf(3600.0, sr, db=1.4, s=0.9),
            biquad_lowpass(16800.0, sr, q=0.70710678),
        ],
    )
    toplam = yumusak_doygunluk(toplam, drive=1.18)
    toplam = toplam - np.mean(toplam, axis=0, keepdims=True)
    toplam = gecis_uygula(toplam, giris_ms=12.0, cikis_ms=55.0, sr=sr)

    # Referans müzik seviyesine (-17.0 LUFS) hizala (efektler önde yer alabilsin)
    m_lufs = lufs_olc(toplam, sr)
    if math.isfinite(m_lufs) and m_lufs > -65.0:
        toplam *= db_to_lin(-17.0 - m_lufs)
    return toplam
