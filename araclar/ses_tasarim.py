"""Motion design videoları için prosedürel müzik + ses efekti tasarımı ve miks CLI."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ses_efekt import EFEKT_ADLARI, efekt_uret, gecis_uygula, pan_uygula
from ses_muzik import TARZ_ADLARI, muzik_uret
from ses_ortak import (
    ORNEK_HIZI,
    PROJE_KOKU,
    biquad_bandpass,
    biquad_highpass,
    biquad_lowpass,
    biquad_peaking,
    biquad_uygula,
    db_to_lin,
    lufs_olc,
    stereo_yap,
    true_peak_db,
    true_peak_zarf,
    utf8_konsol,
    wav_oku,
    wav_yaz,
    yeniden_ornekle,
)

import an_ses
import yazi_ses

# Hedef mastering sınırları
HEDEF_LUFS = -14.0
LUFS_TOLERANS = 0.7
HEDEF_TP_MAKS = -1.2


KUTUPHANE = PROJE_KOKU / "public" / "ses" / "kutuphane"
EARSHOT_KLASORU = PROJE_KOKU / "public" / "ses" / "earshot"
MUZIK_KLASORU = PROJE_KOKU / "public" / "ses" / "muzik"
EFEKT_KAYNAKLARI: tuple[str, ...] = ("kutuphane", "earshot")
# Earshot'tan önce üretilen videolar: sesleri değişmesin diye varsayılanları eski kütüphanedir
ESKI_VIDEOLAR = frozenset({
    "casus", "hastane", "hayalet", "kitap", "kuvoz", "monopoly", "para", "sunucu", "tablo", "trafik",
})
# Seyreltirken hangi efekt kalsın (dB eşdeğeri öncelik)
ONCELIK = {
    "imza": 20.0, "vurus": 4.0, "damga": 4.0, "fren": 3.0, "para": 3.0, "kesik": 2.0, "riser": 2.0,
    "dusus": 1.0, "whoosh_uzun": 1.0, "uyari": 1.0, "whoosh": 0.0, "saat": 0.0, "glitch": -2.0,
    "klavye": -3.0, "tik": -6.0, "pop": -6.0,
}
# Konuşmalı mikste efekt başına ek seviye (dB); None: hiç kullanma (konuşma altında ucuz duyuluyor)
KONUSMALI_DB: dict[str, float | None] = {
    "glitch": None, "klavye": None, "pop": None, "tik": None, "saat": None, "imza": None,
    "fren": -7.0, "dusus": -8.0, "riser": -5.0, "uyari": -5.0, "damga": -2.0, "vurus": -2.0,
}
_onbellek: dict[str, np.ndarray] = {}
_earshot_onbellek: dict[tuple[Path, int], np.ndarray] = {}


def _kayit_oku(yol: Path, sr: int) -> np.ndarray:
    veri, k_sr = wav_oku(yol)
    return stereo_yap(yeniden_ornekle(veri, k_sr, sr) if k_sr != sr else veri)


def _efekt_al(ad: str, rng: np.random.Generator, sr: int) -> np.ndarray:
    """Kütüphanede gerçek kayıt varsa onu (başı kırpılmış, tepe -3 dB), yoksa kodla üretileni verir."""
    adi = "whoosh" if ad == "whoosh_uzun" and not (KUTUPHANE / f"{ad}.wav").is_file() else ad
    yol = KUTUPHANE / f"{adi}.wav"
    if not yol.is_file():
        return efekt_uret(ad, rng, sr=sr)
    if adi not in _onbellek:
        x = _kayit_oku(yol, sr)
        zarf = np.abs(x).max(axis=1)
        tepe = float(zarf.max())
        x = x[max(0, int(np.argmax(zarf > tepe * 0.03)) - int(0.004 * sr)):]
        _onbellek[adi] = gecis_uygula(x * (0.708 / tepe), giris_ms=2.0, cikis_ms=40.0, sr=sr)
    return _onbellek[adi]


def _kaynak_dogrula(kaynak: Any) -> str:
    """Efekt kaynağını doğrular; geçersizse açık hata verir."""
    if not isinstance(kaynak, str) or kaynak not in EFEKT_KAYNAKLARI:
        raise ValueError(
            f"Geçersiz efekt kaynağı: {kaynak!r}. Geçerli değerler: {', '.join(EFEKT_KAYNAKLARI)}"
        )
    return kaynak


def _earshot_katalog_oku() -> dict[str, Any]:
    """Earshot katalog.json dosyasını okur; eksik veya bozuksa açık hata verir."""
    yol = EARSHOT_KLASORU / "katalog.json"
    if not yol.is_file():
        raise FileNotFoundError(
            f"Earshot kataloğu bulunamadı: {yol}. Çözüm: 'npm run efekt' çalıştır."
        )
    veri = json.loads(yol.read_text(encoding="utf-8"))
    if not isinstance(veri, dict) or not isinstance(veri.get("efektler"), dict):
        raise ValueError(
            f"Geçersiz Earshot kataloğu: {yol}. Çözüm: 'npm run efekt' çalıştır."
        )
    return veri


def _earshot_wav_oku(dosya: str, sr: int) -> np.ndarray:
    """Earshot WAV dosyasını süreç içinde bir kez okur; eksikse açık hata verir."""
    yol = EARSHOT_KLASORU / dosya
    anahtar = (yol, sr)
    if anahtar not in _earshot_onbellek:
        if not yol.is_file():
            raise FileNotFoundError(
                f"Earshot efekt dosyası bulunamadı: {yol}. Çözüm: 'npm run efekt' çalıştır."
            )
        _earshot_onbellek[anahtar] = _kayit_oku(yol, sr)
    return _earshot_onbellek[anahtar]


def _hiza_uygula(
    olaylar: list[dict[str, Any]],
    efekt_kaynak: str,
    katalog: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """'hiza': 'tepe' olaylarının t değerini hedefTepeSn kadar geri alır (yalnız bir kez)."""
    efektler = katalog.get("efektler", {}) if isinstance(katalog, dict) else {}
    sonuc: list[dict[str, Any]] = []
    for i, olay in enumerate(olaylar):
        if "hiza" not in olay:
            sonuc.append(olay)
            continue
        hiza = olay["hiza"]
        if hiza != "tepe":
            raise ValueError(
                f"Olay #{i} geçersiz 'hiza' değeri: {hiza!r}. Yalnız 'tepe' desteklenir."
            )
        if efekt_kaynak != "earshot":
            raise ValueError(
                f"Olay #{i} 'hiza': 'tepe' yalnız 'earshot' efekt kaynağında geçerlidir "
                f"(mevcut kaynak: '{efekt_kaynak}')."
            )
        ad = str(olay.get("efekt", ""))
        bilgi = efektler.get(ad)
        hedef_tepe = bilgi.get("hedefTepeSn") if isinstance(bilgi, dict) else None
        if hedef_tepe is None:
            raise ValueError(
                f"Olay #{i} '{ad}' efektinde 'hiza': 'tepe' kullanılamaz "
                "(katalogda sayısal hedefTepeSn yok)."
            )
        yeni = {k: v for k, v in olay.items() if k != "hiza"}
        yeni["t"] = float(olay["t"]) - float(hedef_tepe)
        sonuc.append(yeni)
    return sonuc


def _seyrelt(olaylar: list[dict[str, Any]], aralik_sn: float = 0.9) -> list[dict[str, Any]]:
    """Konuşma varken efekt yığılmasını önler: birbirine yakın olayların en önemlisi kalır."""
    an_olaylari = [o for o in olaylar if "an" in o]
    an_zamanlari = [float(o.get("anT", o["t"])) for o in an_olaylari]
    siradan = [
        {**o, "db": float(o.get("db", 0)) + (KONUSMALI_DB.get(str(o["efekt"]), 0.0) or 0.0)}
        for o in olaylar
        if "an" not in o
        and KONUSMALI_DB.get(str(o["efekt"]), 0.0) is not None
        and all(abs(float(o["t"]) - at) >= aralik_sn for at in an_zamanlari)
    ]
    secilen: list[dict[str, Any]] = []
    for o in sorted(siradan, key=lambda q: -(float(q.get("db", 0)) + ONCELIK.get(str(q["efekt"]), 0.0))):
        if all(abs(float(o["t"]) - float(q["t"])) >= aralik_sn for q in secilen):
            secilen.append(o)
    return sorted(an_olaylari + secilen, key=lambda q: float(q["t"]))


def _kayan_maks(x: np.ndarray, pencere: int) -> np.ndarray:
    """van Herk / Gil-Werman O(N) kayan pencere maksimumu (vektörel numpy)."""
    n = x.shape[0]
    w = max(1, int(pencere))
    if n == 0 or w == 1:
        return x.copy()
    pad_son = ((-n) % w) + w
    xp = np.pad(x, (0, pad_son), mode="constant")
    bloklar = xp.reshape(-1, w)
    suf = np.maximum.accumulate(bloklar[:, ::-1], axis=1)[:, ::-1].ravel()
    pre = np.maximum.accumulate(bloklar, axis=1).ravel()
    return np.maximum(suf[:n], pre[w - 1 : w - 1 + n])


def _kayan_ort(x: np.ndarray, pencere: int) -> np.ndarray:
    """Merkezli hareketli ortalama."""
    n = x.shape[0]
    w = max(1, int(pencere))
    if n == 0 or w == 1:
        return x.copy()
    sol = w // 2
    sag = w - 1 - sol
    xp = np.pad(x, (sol, sag), mode="edge")
    cs = np.concatenate(([0.0], np.cumsum(xp)))
    return (cs[w:] - cs[:-w]) / float(w)


def _kontrol_rms(x: np.ndarray, adim: int = 48) -> tuple[np.ndarray, np.ndarray]:
    """Stereo sinyali 1 ms (adim=48 @ 48 kHz) kontrol hızında RMS zarfına indirger."""
    n = x.shape[0]
    blok_say = max(1, (n + adim - 1) // adim)
    pad = blok_say * adim - n
    guc = np.mean(x * x, axis=1)
    if pad > 0:
        guc = np.pad(guc, (0, pad), mode="constant")
    rms = np.sqrt(np.mean(guc.reshape(blok_say, adim), axis=1) + 1e-14)
    zaman = (np.arange(blok_say, dtype=np.float64) + 0.5) * adim
    return zaman, rms


def _zarf_takip(seviye: np.ndarray, atak_ms: float, birakma_ms: float, kontrol_hz: float) -> np.ndarray:
    """Kontrol hızında (1 kHz) asimetrik atak/bırakma zarf takipçisi."""
    a_atk = math.exp(-1.0 / max(1e-6, atak_ms * 1e-3 * kontrol_hz))
    a_rel = math.exp(-1.0 / max(1e-6, birakma_ms * 1e-3 * kontrol_hz))
    cikti = np.empty_like(seviye)
    durum = 0.0
    for i, val in enumerate(seviye):
        v = float(val)
        k = a_atk if v > durum else a_rel
        durum = k * durum + (1.0 - k) * v
        cikti[i] = durum
    return cikti


def _seslendirme_hazirla(ses_yolu: Path, toplam_ornek: int, sr: int = ORNEK_HIZI) -> np.ndarray:
    """İsteğe bağlı seslendirme WAV dosyasını okur, temizler ve hizalar."""
    veri, k_sr = wav_oku(ses_yolu)
    if k_sr != sr:
        veri = yeniden_ornekle(veri, k_sr, sr)
    x = stereo_yap(veri)

    # Konuşma netliği: HPF 80 Hz, 300 Hz temizlik, 3.5 kHz anlaşılırlık
    x = biquad_uygula(
        x,
        [
            biquad_highpass(80.0, sr, q=0.70710678),
            biquad_peaking(270.0, sr, db=-3.0, q=1.0),
            biquad_peaking(3300.0, sr, db=3.5, q=0.9),
        ],
    )
    ilk_lufs = lufs_olc(x, sr)
    if math.isfinite(ilk_lufs) and ilk_lufs > -65.0:
        x *= db_to_lin(-16.0 - ilk_lufs)

    n_ses = x.shape[0]
    adim = 48
    kontrol_hz = sr / adim
    idx = np.arange(n_ses, dtype=np.float64)

    # Hafif konuşma kompresörü (2.5:1, eşik -18 dBFS)
    zaman, rms = _kontrol_rms(x, adim)
    zarf = _zarf_takip(rms, atak_ms=12.0, birakma_ms=120.0, kontrol_hz=kontrol_hz)
    zarf_db = 20.0 * np.log10(np.maximum(zarf, 1e-6))
    azaltma_db = -np.maximum(0.0, zarf_db - (-18.0)) * (1.0 - 1.0 / 2.5)
    kaz = np.interp(idx, zaman, 10.0 ** (azaltma_db / 20.0))
    x = x * kaz[:, None]

    # Basit de-esser (6.8 kHz, en fazla -6 dB)
    islik = biquad_uygula(x, biquad_bandpass(6800.0, sr, q=1.3))
    zs, rmss = _kontrol_rms(islik, adim)
    zarf_s = _zarf_takip(rmss, atak_ms=3.0, birakma_ms=45.0, kontrol_hz=kontrol_hz)
    s_db = 20.0 * np.log10(np.maximum(zarf_s, 1e-6))
    s_az = np.maximum(-6.0, -np.maximum(0.0, s_db - (-25.0)) * 0.75)
    s_kaz = np.interp(idx, zs, 10.0 ** (s_az / 20.0))
    x = x - (1.0 - s_kaz)[:, None] * islik

    son_lufs = lufs_olc(x, sr)
    if math.isfinite(son_lufs) and son_lufs > -65.0:
        x *= db_to_lin(-16.0 - son_lufs)

    # Video süresine tam sığdır
    kanal = np.zeros((toplam_ornek, 2), dtype=np.float64)
    kopya = min(toplam_ornek, x.shape[0])
    parca = x[:kopya].copy()
    if x.shape[0] > toplam_ornek:
        parca = gecis_uygula(parca, giris_ms=3.0, cikis_ms=25.0, sr=sr)
    else:
        parca = gecis_uygula(parca, giris_ms=3.0, cikis_ms=10.0, sr=sr)
    kanal[:kopya] = parca
    return kanal


def _efekt_ducking_uygula(
    muzik: np.ndarray,
    efekt: np.ndarray,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """Efekt vuruşlarında müzik kanalını yumuşakça 2-4 dB kısar."""
    n = muzik.shape[0]
    adim = 48
    kontrol_hz = sr / adim
    zaman, rms = _kontrol_rms(efekt, adim)
    ef_db = 20.0 * np.log10(np.maximum(rms, 1e-7))

    # -38 dBFS altı 0 dB; orta efektlerde ~2.5 dB; güçlü vuruşlarda 4.0 dB kısma
    aktivite = np.clip((ef_db - (-38.0)) / 24.0, 0.0, 1.0)
    kisma_db = 4.0 * (aktivite ** 0.78)
    kisma_yum = _zarf_takip(kisma_db, atak_ms=6.0, birakma_ms=145.0, kontrol_hz=kontrol_hz)
    kaz = np.interp(np.arange(n, dtype=np.float64), zaman, 10.0 ** (-kisma_yum / 20.0))
    return muzik * kaz[:, None]


def _seslendirme_ducking_uygula(
    muzik: np.ndarray,
    efekt: np.ndarray,
    ses: np.ndarray,
    sr: int = ORNEK_HIZI,
    an_kanali: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray] | tuple[np.ndarray, np.ndarray, np.ndarray]:
    """--ses verildiğinde müzik ve efekti seslendirme altına yan-zincirle kısar."""
    n = ses.shape[0]
    adim = 48
    kontrol_hz = sr / adim
    zaman, rms = _kontrol_rms(ses, adim)
    rms_db = 20.0 * np.log10(np.maximum(rms, 1e-7))
    aktivite = np.clip((rms_db - (-42.0)) / 16.0, 0.0, 1.0)
    ducker = _zarf_takip(aktivite, atak_ms=35.0, birakma_ms=650.0, kontrol_hz=kontrol_hz)
    idx = np.arange(n, dtype=np.float64)

    # Konuşurken müziğin 0.5-4 kHz bandı fazladan kısılır (telefon hoparlöründe kelimeler öne çıksın)
    oyuk = biquad_uygula(muzik, [biquad_peaking(1100.0, sr, db=-5.0, q=0.6), biquad_peaking(2800.0, sr, db=-4.0, q=0.8)])
    duck_ornek = np.interp(idx, zaman, ducker)[:, None]
    muzik = muzik * (1.0 - duck_ornek) + oyuk * duck_ornek
    muzik_kaz = np.interp(idx, zaman, 10.0 ** ((-9.0 * ducker) / 20.0))
    efekt_kaz = np.interp(idx, zaman, 10.0 ** ((-8.0 * ducker) / 20.0))
    muzik_cik = muzik * muzik_kaz[:, None]
    efekt_cik = efekt * efekt_kaz[:, None]
    if an_kanali is None:
        return muzik_cik, efekt_cik
    an_kaz = np.interp(idx, zaman, 10.0 ** ((-3.0 * ducker) / 20.0))
    return muzik_cik, efekt_cik, an_kanali * an_kaz[:, None]


def _netlik_yaz(ses: np.ndarray, efekt: np.ndarray, muzik: np.ndarray, sr: int = ORNEK_HIZI) -> None:
    """Konuşma varken konuşmanın altlıktan (müzik + efekt) kaç dB önde olduğunu 0.4 sn dilimlerle ölçer."""
    bant = [biquad_highpass(1000.0, sr), biquad_lowpass(4000.0, sr)]
    n = int(0.4 * sr)
    k = ses.shape[0] // n
    guc = lambda x: 10 * np.log10((x[: k * n].reshape(k, -1) ** 2).mean(axis=1) + 1e-12)
    for ad, f in (("tam bant", lambda x: x), ("1-4 kHz", lambda x: biquad_uygula(x, bant))):
        s, a, m = guc(f(ses)), guc(f(efekt + muzik)), guc(f(muzik))
        var = s > np.percentile(s, 90) - 18
        fark = s - a
        kotu = [f"{i * 0.4:.1f}sn:{fark[i]:.0f}" for i in np.where(var & (fark < 8))[0]]
        print(f"  Netlik {ad}: ortanca {np.median(fark[var]):.1f} dB, en düşük {fark[var].min():.1f} dB, "
              f"müziğe karşı ortanca {np.median((s - m)[var]):.1f} dB | 8 dB altı: {' '.join(kotu) or 'yok'}")


def _bus_kompresor(
    x: np.ndarray,
    esik_db: float = -16.0,
    oran: float = 2.4,
    diz_db: float = 4.0,
    atak_ms: float = 15.0,
    birakma_ms: float = 140.0,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """110 Hz yan-zincir HPF'li yumuşak dizli (soft-knee) stereo bus kompresörü."""
    n = x.shape[0]
    if n == 0:
        return x.copy()
    adim = 48
    kontrol_hz = sr / adim
    sc = biquad_uygula(x, biquad_highpass(110.0, sr, q=0.70710678))
    zaman, rms = _kontrol_rms(sc, adim)
    zarf = _zarf_takip(rms, atak_ms=atak_ms, birakma_ms=birakma_ms, kontrol_hz=kontrol_hz)
    db = 20.0 * np.log10(np.maximum(zarf, 1e-7))

    # Yumuşak dizli kazanç azaltma eğrisi
    yarim_diz = diz_db * 0.5
    fark = db - esik_db
    egim = 1.0 - (1.0 / max(1.0, oran))
    azaltma_db = np.where(
        fark <= -yarim_diz,
        0.0,
        np.where(
            fark >= yarim_diz,
            -fark * egim,
            -egim * ((fark + yarim_diz) ** 2) / (2.0 * max(1e-6, diz_db)),
        ),
    )
    kaz = np.interp(np.arange(n, dtype=np.float64), zaman, 10.0 ** (azaltma_db / 20.0))
    return x * kaz[:, None]


def _ileri_bakisli_sinirlayici(
    veri: np.ndarray,
    tavan_dbtp: float = -1.4,
    bakis_ms: float = 5.0,
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """4x gerçek tepe algılamalı ileri bakışlı (lookahead) şeffaf sınırlayıcı."""
    tavan = db_to_lin(tavan_dbtp)
    tepe_4x = true_peak_zarf(veri)
    if tepe_4x.size == 0 or float(np.max(tepe_4x)) <= tavan:
        return veri.copy()

    n = veri.shape[0]
    yarim = max(1, int(round(bakis_ms * 1e-3 * sr)))
    pencere = 2 * yarim + 1

    genis = np.pad(tepe_4x, (yarim, yarim), mode="constant")
    tepe_pencere = _kayan_maks(genis, pencere)[:n]
    ham_kazanc = np.minimum(1.0, tavan / np.maximum(tepe_pencere, 1e-12))

    # 60 ms yumuşak bırakma zarfı (1 ms kontrol hızında)
    adim = 48
    blok_say = max(1, (n + adim - 1) // adim)
    pad = blok_say * adim - n
    g_pad = np.pad(ham_kazanc, (0, pad), mode="edge")
    g_min = np.min(g_pad.reshape(blok_say, adim), axis=1)
    a_rel = math.exp(-1.0 / (0.060 * (sr / adim)))
    g_rel = np.empty_like(g_min)
    durum = 1.0
    for i, val in enumerate(g_min):
        v = float(val)
        durum = v if v < durum else a_rel * durum + (1.0 - a_rel) * v
        g_rel[i] = durum

    zaman = (np.arange(blok_say, dtype=np.float64) + 0.5) * adim
    g_birlesik = np.minimum(ham_kazanc, np.interp(np.arange(n, dtype=np.float64), zaman, g_rel))

    # Üçgen yumuşatma (destek <= pencere -> tavan garantili)
    kazanc = _kayan_ort(_kayan_ort(g_birlesik, yarim + 1), yarim + 1)
    return veri * kazanc[:, None]


def _uc_bant_enerji_orani(veri: np.ndarray, sr: int = ORNEK_HIZI) -> tuple[float, float, float]:
    """20-150 Hz, 150-2k Hz ve 2k-16k Hz bantlarının toplam enerji yüzdelerini hesaplar."""
    x = stereo_yap(veri)
    n = x.shape[0]
    if n == 0:
        return (0.0, 0.0, 0.0)
    spec = np.fft.rfft(x, axis=0)
    guc = np.sum(spec.real * spec.real + spec.imag * spec.imag, axis=1)
    frek = np.fft.rfftfreq(n, d=1.0 / sr)

    e_alt = float(np.sum(guc[(frek >= 20.0) & (frek < 150.0)]))
    e_orta = float(np.sum(guc[(frek >= 150.0) & (frek < 2000.0)]))
    e_ust = float(np.sum(guc[(frek >= 2000.0) & (frek <= 16000.0)]))
    toplam = e_alt + e_orta + e_ust
    if toplam <= 1e-18:
        return (0.0, 0.0, 0.0)
    return (100.0 * e_alt / toplam, 100.0 * e_orta / toplam, 100.0 * e_ust / toplam)


def _master_isle(miks: np.ndarray, sr: int = ORNEK_HIZI) -> np.ndarray:
    """DC temizliği, bus kompresör, hafif doygunluk, -14 LUFS ve <= -1.2 dBTP mastering."""
    y = stereo_yap(miks)
    y = biquad_uygula(y, biquad_highpass(26.0, sr, q=0.70710678))
    y = y - np.mean(y, axis=0, keepdims=True)

    # Çalışma seviyesini hizala -> bus kompresör + şeffaf doygunluk tutarlı olsun
    ilk_lufs = lufs_olc(y, sr)
    if not math.isfinite(ilk_lufs) or ilk_lufs <= -70.0:
        raise ValueError("Miks sinyali sessiz, LUFS hesaplanamadı.")
    y *= db_to_lin(-15.0 - ilk_lufs)

    # 1) Hafif bus kompresör
    y = _bus_kompresor(y, esik_db=-16.0, oran=2.4, diz_db=4.0, atak_ms=15.0, birakma_ms=140.0, sr=sr)

    # 2) Hafif analog bus doygunluk + telefon-dostu ince cila
    y = np.tanh(1.16 * y) / 1.16
    y = biquad_uygula(
        y,
        [
            biquad_highpass(26.0, sr, q=0.70710678),
            biquad_peaking(300.0, sr, db=0.7, q=0.85),
            biquad_peaking(3200.0, sr, db=0.8, q=0.9),
            biquad_lowpass(17500.0, sr, q=0.70710678),
        ],
    )
    y = y - np.mean(y, axis=0, keepdims=True)
    y = gecis_uygula(y, giris_ms=3.0, cikis_ms=15.0, sr=sr)

    # 3) Yinelemeli -14 LUFS normalizasyonu + 4x True-Peak ileri bakışlı sınırlayıcı
    mevcut_lufs = lufs_olc(y, sr)
    son_tp = -120.0
    for _ in range(6):
        if not math.isfinite(mevcut_lufs):
            raise ValueError("Mastering sırasında sinyal sessizleşti.")
        y *= db_to_lin(HEDEF_LUFS - mevcut_lufs)
        y = _ileri_bakisli_sinirlayici(y, tavan_dbtp=-1.40, bakis_ms=5.0, sr=sr)
        mevcut_lufs = lufs_olc(y, sr)
        son_tp = true_peak_db(y, sr)
        if abs(mevcut_lufs - HEDEF_LUFS) <= 0.15 and son_tp <= -1.28:
            break

    # Son güvenlik tavanı
    if son_tp > -1.25:
        y = _ileri_bakisli_sinirlayici(y, tavan_dbtp=-1.38, bakis_ms=5.0, sr=sr)

    y = y - np.mean(y, axis=0, keepdims=True)
    return y


def _olaylari_yerlestir(
    toplam_ornek: int,
    olaylar: list[dict[str, Any]],
    tohum_kok: np.random.SeedSequence,
    sr: int = ORNEK_HIZI,
    efekt_kaynak: str = "kutuphane",
    video_id: str = "",
    katalog: dict[str, Any] | None = None,
) -> np.ndarray:
    """Tüm efekt olaylarını doğrular, tohumlu üretir ve stereo efekt kanalına yerleştirir."""
    efekt_kaynak = _kaynak_dogrula(efekt_kaynak)
    if efekt_kaynak == "earshot" and katalog is None:
        katalog = _earshot_katalog_oku()

    efekt_kanali = np.zeros((toplam_ornek, 2), dtype=np.float64)
    if not olaylar:
        return efekt_kanali

    # Bilinmeyen efekt adını en başta açık hata ile yakala
    gecerli_kume = set(EFEKT_ADLARI)
    if efekt_kaynak == "earshot" and katalog is not None:
        gecerli_kume |= set(katalog.get("efektler", {}).keys())
    for i, olay in enumerate(olaylar):
        ad = str(olay.get("efekt", ""))
        if ad not in gecerli_kume:
            raise ValueError(
                f"Olay #{i} bilinmeyen efekt adı: '{ad}'. Geçerli efektler: {', '.join(sorted(gecerli_kume))}"
            )

    olaylar = _hiza_uygula(olaylar, efekt_kaynak, katalog)

    alt_tohumlar = tohum_kok.spawn(len(olaylar))
    referans_olcek = db_to_lin(-1.5)  # Efektler -17 LUFS müzik önünde net otursun
    efektler = katalog["efektler"] if efekt_kaynak == "earshot" and katalog is not None else {}
    kullanim_sayisi: dict[str, int] = {}

    for olay, alt_t in zip(olaylar, alt_tohumlar):
        ad = str(olay["efekt"])
        an_sn = float(olay["t"])
        db = float(olay.get("db", 0.0))

        if efekt_kaynak == "kutuphane":
            rng_ef = np.random.default_rng(alt_t)
            ef = _efekt_al(ad, rng_ef, sr) * (db_to_lin(db) * referans_olcek)
            bas = int(round(an_sn * sr))
        elif ad in efektler:
            bilgi = efektler[ad]
            varyantlar = bilgi.get("varyantlar") or []
            if not varyantlar:
                raise ValueError(
                    f"Earshot kataloğunda '{ad}' için varyant yok. Çözüm: 'npm run efekt' çalıştır."
                )
            kullanim = kullanim_sayisi.get(ad, 0)
            kullanim_sayisi[ad] = kullanim + 1
            kayma = int.from_bytes(
                hashlib.sha256(f"{video_id}|{ad}".encode("utf-8")).digest()[:4], "little"
            )
            varyant = varyantlar[(kayma + kullanim) % len(varyantlar)]
            kazanc = db_to_lin(float(varyant.get("kazancDb", 0.0)))
            ef = _earshot_wav_oku(str(varyant["dosya"]), sr) * (kazanc * db_to_lin(db) * referans_olcek)
            hedef_tepe = bilgi.get("hedefTepeSn")
            if hedef_tepe is None:
                bas_sn = an_sn
            else:
                bas_sn = an_sn + float(hedef_tepe) - float(varyant["tepeSn"])
            bas = int(round(bas_sn * sr))
        else:
            rng_ef = np.random.default_rng(alt_t)
            ef = efekt_uret(ad, rng_ef, sr=sr) * (db_to_lin(db) * referans_olcek)
            bas = int(round(an_sn * sr))

        if "pan" in olay:
            pan_bas, pan_son = float(olay["pan"][0]), float(olay["pan"][1])
            ef = pan_uygula(ef, np.linspace(pan_bas, pan_son, ef.shape[0]))

        if bas >= toplam_ornek:
            continue
        if bas < 0:
            kes = -bas
            if kes >= ef.shape[0]:
                continue
            ef = gecis_uygula(ef[kes:], giris_ms=4.0, cikis_ms=0.0, sr=sr)
            bas = 0

        bit = min(toplam_ornek, bas + ef.shape[0])
        uz = bit - bas
        if uz <= 0:
            continue
        parca = ef[:uz].copy()
        if bit == toplam_ornek and uz < ef.shape[0]:
            parca = gecis_uygula(parca, giris_ms=0.0, cikis_ms=min(10.0, uz * 500.0 / sr), sr=sr)
        efekt_kanali[bas:bit] += parca

    return efekt_kanali


def _arguman_ayristir(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ses_tasarim.py",
        description="Motion design videosu için prosedürel müzik + ses efekti üretir ve miksler.",
    )
    parser.add_argument("id", help="Video kimliği (src/videolar/<id>/ses.json)")
    parser.add_argument(
        "--ses",
        dest="ses_yolu",
        default=None,
        help="İsteğe bağlı seslendirme WAV dosyası (verilirse müzik+efekt altına kısılır).",
    )
    parser.add_argument(
        "--efekt-kaynak",
        dest="efekt_kaynak",
        default=None,
        help="Efekt kaynağı (kutuphane veya earshot); ses.json alanını ezer. Varsayılan earshot, eski 10 videoda kutuphane.",
    )
    parser.add_argument(
        "--cikti",
        dest="cikti_yolu",
        default=None,
        help="İsteğe bağlı çıkış WAV yolu (varsayılan: public/ses/miks/<id>.wav).",
    )
    parser.add_argument(
        "--kanca",
        default=None,
        help="İlk sahnenin efektlerini ses.kanca.json içindeki bu kancanınkilerle değiştirir.",
    )
    return parser.parse_args(argv)


def kanca_olaylari(video_id: str) -> dict[str, list[dict[str, Any]]]:
    """src/videolar/<id>/ses.kanca.json: {kanca: [olay, ...]}; zamanlar videonun başından saniye. Dosya yoksa boş."""
    yol = PROJE_KOKU / "src" / "videolar" / video_id / "ses.kanca.json"
    return json.loads(yol.read_text(encoding="utf-8")) if yol.is_file() else {}


def kancayi_uygula(olaylar: list[dict[str, Any]], yeni: list[dict[str, Any]], son: float) -> list[dict[str, Any]]:
    """İlk sahnenin (0..son) efektlerini kancanınkilerle değiştirir; sonrasına dokunmaz."""
    if gec := [o for o in yeni if float(o["t"]) >= son]:
        raise ValueError(f"Kanca efekti ilk sahnenin ({son:.2f} sn) dışında: t={gec[0]['t']}")
    return yeni + [o for o in olaylar if float(o["t"]) >= son - 1e-6]


def efekt_kanallari(
    plan: dict[str, Any],
    toplam_ornek: int,
    sr: int = ORNEK_HIZI,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Sıradan efektler ile an efektlerini ayrı kanallara yerleştirir."""
    olaylar = plan["olaylar"]
    an_olaylari = [o for o in olaylar if "an" in o]

    def yerlestir(liste: list[dict[str, Any]]) -> np.ndarray:
        return _olaylari_yerlestir(
            toplam_ornek,
            liste,
            plan["tohum_efekt"],
            sr=sr,
            efekt_kaynak=plan["kaynak"],
            video_id=plan["video_id"],
            katalog=plan["katalog"],
        )

    efekt = yerlestir([o for o in olaylar if "an" not in o])
    return efekt, yerlestir(an_olaylari) if an_olaylari else None


def _esit_an_denetle(video_id: str, ses_yolu: Path, esit_olaylar: list[dict[str, Any]]) -> None:
    """ses.esit.json içindeki an olaylarının ses.json ile güncel olduğunu denetler."""
    if not ses_yolu.is_file():
        return
    ham_veri: dict[str, Any] = json.loads(ses_yolu.read_text(encoding="utf-8"))
    ham_olaylar = list(ham_veri.get("olaylar", []))
    ham_anlar = [o for o in ham_olaylar if isinstance(o, dict) and "an" in o]
    esit_anlar = [o for o in esit_olaylar if isinstance(o, dict) and "an" in o]
    if not ham_anlar and not esit_anlar:
        return

    esitleme_yolu = ses_yolu.with_name("esitleme.json")
    if not esitleme_yolu.is_file():
        raise FileNotFoundError(
            f"Eşitleme dosyası bulunamadı: {esitleme_yolu}. "
            f"Çözüm: araclar/esitle.py {video_id} çalıştır."
        )
    import esitle

    es = json.loads(esitleme_yolu.read_text(encoding="utf-8"))
    noktalar = esitle.genislet(es["capa"])
    os_, vs = zip(*noktalar)
    cevir = lambda t: round(float(np.interp(t, os_, vs)), 3)
    an_ses.dogrula(ham_olaylar, float(ham_veri["sureSn"]), cevir)

    cozum = f"ses.esit.json eskimiş; önce 'araclar/esitle.py {video_id}' çalıştır."
    if len(ham_anlar) != len(esit_anlar):
        raise ValueError(
            f"An sayısı uyuşmuyor (ses.json: {len(ham_anlar)}, ses.esit.json: {len(esit_anlar)}). {cozum}"
        )
    for i, (h, e) in enumerate(zip(ham_anlar, esit_anlar)):
        beklenen_t = cevir(float(h["t"]))
        fark = abs(beklenen_t - float(e["t"]))
        h_guc = float(h.get("guc", 1.0))
        e_guc = float(e.get("guc", 1.0))
        h_yon = int(round(float(h.get("yon", 1))))
        e_yon = int(round(float(e.get("yon", 1))))
        if (
            h.get("an") != e.get("an")
            or abs(h_guc - e_guc) > 1e-6
            or h_yon != e_yon
            or fark > 0.002 + 1e-9
        ):
            raise ValueError(f"An #{i} ses.json ile uyuşmuyor. {cozum}")


def plan_oku(video_id: str, seslendirmeli: bool, efekt_kaynak: str | None = None, kanca: str | None = None) -> dict[str, Any]:
    """Video ses planını (ses.esit.json varsa öncelikli) okur, doğrular ve tohumları üretir."""
    ses_yolu = PROJE_KOKU / "src" / "videolar" / video_id / "ses.json"
    esit = ses_yolu.with_name("ses.esit.json")  # araclar/esitle.py yazar
    esit_var = esit.is_file()
    json_yolu = esit if esit_var else ses_yolu
    if not json_yolu.is_file():
        raise FileNotFoundError(f"Ses tanım dosyası bulunamadı: {json_yolu}")

    veri: dict[str, Any] = json.loads(json_yolu.read_text(encoding="utf-8"))
    sure_sn = float(veri["sureSn"])
    bpm = float(veri["bpm"])
    tarz = str(veri["tarz"]).strip().lower()
    ham_olaylar = list(veri.get("olaylar", []))
    if esit_var:
        _esit_an_denetle(video_id, ses_yolu, ham_olaylar)

    if kanca is not None:
        import parca

        kancalar = kanca_olaylari(video_id)
        if kanca not in kancalar:
            raise ValueError(f"ses.kanca.json içinde '{kanca}' yok. Olanlar: {', '.join(kancalar) or 'yok'}")
        ham_olaylar = kancayi_uygula(ham_olaylar, kancalar[kanca], parca.sahneleri_oku(video_id)[1][0][1] / parca.FPS)

    an_ses.dogrula(ham_olaylar, sure_sn)
    anlar = [o for o in ham_olaylar if isinstance(o, dict) and "an" in o]
    olaylar = yazi_ses.ac(ham_olaylar)
    olaylar = an_ses.ac(olaylar)

    ham_kaynak = (
        efekt_kaynak
        if efekt_kaynak is not None
        else veri.get("efektKaynak", "kutuphane" if video_id in ESKI_VIDEOLAR else "earshot")
    )
    kaynak = _kaynak_dogrula(ham_kaynak)
    if anlar and kaynak != "earshot":
        raise ValueError(
            f"An olayları yalnız 'earshot' efekt kaynağında kullanılabilir (mevcut kaynak: '{kaynak}')."
        )

    katalog = _earshot_katalog_oku() if kaynak == "earshot" else None
    olaylar = _hiza_uygula(olaylar, kaynak, katalog)

    if seslendirmeli:
        olaylar = _seyrelt(olaylar)

    if sure_sn <= 0.0:
        raise ValueError(f"sureSn pozitif olmalı: {sure_sn}")
    if bpm <= 0.0:
        raise ValueError(f"bpm pozitif olmalı: {bpm}")
    if tarz not in TARZ_ADLARI:
        raise ValueError(f"Bilinmeyen tarz: '{tarz}'. Geçerli tarzlar: {', '.join(TARZ_ADLARI)}")

    # Deterministik tohum (video kimliği + tarz + bpm)
    ozet = hashlib.sha256(f"{video_id}|{tarz}|{bpm:.3f}".encode("utf-8")).digest()
    ana_tohum = np.random.SeedSequence(int.from_bytes(ozet[:8], "little"))
    tohum_muzik, tohum_efekt = ana_tohum.spawn(2)

    return {
        "video_id": video_id,
        "veri": veri,
        "olaylar": olaylar,
        "anlar": anlar,
        "kaynak": kaynak,
        "katalog": katalog,
        "tohum_muzik": tohum_muzik,
        "tohum_efekt": tohum_efekt,
    }


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    args = _arguman_ayristir(sys.argv[1:] if argv is None else argv)
    video_id = str(args.id)

    try:
        plan = plan_oku(video_id, bool(args.ses_yolu), args.efekt_kaynak, args.kanca)
        veri = plan["veri"]
        sure_sn = float(veri["sureSn"])
        bpm = float(veri["bpm"])
        tarz = str(veri["tarz"]).strip().lower()
        bolumler = list(veri.get("bolumler", []))
        sus = list(veri.get("sus", []))
        anlar = plan["anlar"]
        efekt_kaynak = plan["kaynak"]
        tohum_muzik = plan["tohum_muzik"]

        if efekt_kaynak == "kutuphane":
            print("Efekt kaynağı: kutuphane (ElevenLabs; ücretsiz planda ticari hak yok)")
        else:
            print("Efekt kaynağı: earshot")

        toplam_ornek = int(round(sure_sn * ORNEK_HIZI))

        # 1) Efekt kanalı (bilinmeyen efekt varsa erken hata verir)
        efekt_kanali, an_kanali = efekt_kanallari(plan, toplam_ornek, sr=ORNEK_HIZI)

        # 2) Prosedürel müzik kanalı
        hazir_muzik = MUZIK_KLASORU / f"{video_id}.wav"
        if hazir_muzik.is_file():
            ham = _kayit_oku(hazir_muzik, ORNEK_HIZI)[:toplam_ornek]
            muzik_kanali = np.zeros((toplam_ornek, 2), dtype=np.float64)
            muzik_kanali[: len(ham)] = gecis_uygula(ham, giris_ms=5.0, cikis_ms=1600.0, sr=ORNEK_HIZI)
            muzik_kanali *= db_to_lin((-20.5 if args.ses_yolu else -17.0) - lufs_olc(muzik_kanali, ORNEK_HIZI))
        else:
            muzik_kanali = muzik_uret(
                sure_sn=sure_sn,
                bpm=bpm,
                tarz=tarz,
                bolumler=bolumler,
                sus=sus,
                rng=np.random.default_rng(tohum_muzik),
                sr=ORNEK_HIZI,
            )

        # 3) Efekt vuruşlarında müziği 2-4 dB kıs (efektler önde); anlar önce müziği kendi kuralıyla işler
        ham_muzik = muzik_kanali
        if an_kanali is not None:
            muzik_kanali = an_ses.muzik_isle(muzik_kanali, anlar, sr=ORNEK_HIZI)
        tum_efekt = efekt_kanali if an_kanali is None else efekt_kanali + an_kanali
        muzik_kanali = _efekt_ducking_uygula(muzik_kanali, tum_efekt, sr=ORNEK_HIZI)

        # 4) İsteğe bağlı seslendirme + yan-zincir ducking
        if args.ses_yolu:
            ses_kanali = _seslendirme_hazirla(Path(args.ses_yolu), toplam_ornek, sr=ORNEK_HIZI)
            muzik_kanali, tum_efekt, *kalan = _seslendirme_ducking_uygula(
                muzik_kanali, efekt_kanali, ses_kanali, sr=ORNEK_HIZI, an_kanali=an_kanali
            )
            if kalan:
                an_kanali = kalan[0]
                tum_efekt = tum_efekt + an_kanali
            ham_miks = ses_kanali + tum_efekt + muzik_kanali
            _netlik_yaz(ses_kanali, tum_efekt, muzik_kanali)
        else:
            ham_miks = tum_efekt + muzik_kanali

        if an_kanali is not None:
            for r in an_ses.one_cikma(an_kanali, ham_muzik, anlar, sr=ORNEK_HIZI):
                print(
                    f"{'' if r['yeterli'] else 'UYARI: '}An {r['an']} {r['t']:.2f} sn: "
                    f"müzikten {r['tam_db']:+.1f} dB (telefon {r['telefon_db']:+.1f} dB)"
                )

        # 5) Master zinciri (-14 LUFS ±0.7, TP <= -1.2 dBTP, DC/tıklama yok)
        miks = _master_isle(ham_miks, sr=ORNEK_HIZI)
        if not np.all(np.isfinite(miks)):
            raise ValueError("Üretilen seste geçersiz (NaN/Inf) örnek saptandı.")

        cikti_yolu = (
            Path(args.cikti_yolu)
            if args.cikti_yolu
            else PROJE_KOKU / "public" / "ses" / "miks" / f"{video_id}.wav"
        )
        # 16-bit nicemlenmiş son sinyal üzerinde kesin ölçümler
        nicemli = np.clip(np.round(miks * 32767.0), -32768, 32767) / 32768.0
        son_lufs = lufs_olc(nicemli, ORNEK_HIZI)
        son_tp = true_peak_db(nicemli, ORNEK_HIZI)
        b_alt, b_orta, b_ust = _uc_bant_enerji_orani(nicemli, ORNEK_HIZI)

        lufs_min = HEDEF_LUFS - LUFS_TOLERANS
        lufs_maks = HEDEF_LUFS + LUFS_TOLERANS
        hedefte = lufs_min <= son_lufs <= lufs_maks and son_tp <= HEDEF_TP_MAKS
        # Ölçüm hedefteyse yazılır, değilse eski miks korunur. Geçici dosya, yarım kalan yazmaya karşıdır.
        if hedefte:
            gecici_yol = cikti_yolu.with_name(cikti_yolu.name + ".yeni.tmp")
            try:
                wav_yaz(gecici_yol, miks, sr=ORNEK_HIZI, bit=16)
                os.replace(gecici_yol, cikti_yolu)
            finally:
                gecici_yol.unlink(missing_ok=True)

        print(
            f"{'Ses yazıldı' if hedefte else 'Ses YAZILMADI (eski miks korundu)'}: {cikti_yolu} | Süre: {sure_sn:.2f} sn | Tarz: {tarz} ({bpm:.0f} BPM) | "
            f"LUFS: {son_lufs:.2f} | TP: {son_tp:.2f} dBTP | "
            f"Bantlar (20-150 / 150-2k / 2k-16k): {b_alt:.1f}% / {b_orta:.1f}% / {b_ust:.1f}%"
        )

        if not hedefte:
            print(
                f"HATA: Ölçüm hedef dışında (hedef: {HEDEF_LUFS:.1f}±{LUFS_TOLERANS:.1f} LUFS, "
                f"TP <= {HEDEF_TP_MAKS:.1f} dBTP; ölçülen: {son_lufs:.2f} LUFS, {son_tp:.2f} dBTP).",
                file=sys.stderr,
            )
            return 1
        return 0
    except Exception as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
