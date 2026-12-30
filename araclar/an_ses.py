"""An olaylarını doğrular, ses katmanlarına açar, müziği işler ve öne çıkma ölçer."""

from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np

from ses_ortak import ORNEK_HIZI, biquad_highpass, biquad_uygula, stereo_yap

# (anın kaç saniye sonrası, efekt, dB, tepe hizası, öncü mü)
# Anahtarlar satır başında, çift tırnakla yazılır; test_an.mjs metinden okur.
AN_SESLER: dict[str, list[tuple[float, str, float, bool, bool]]] = {
    "carpma": [
        (0.0, "catirti", 1.5, True, True),
        (0.0, "darbe", 3.0, True, False),
        (0.0, "alt_dusus", 1.0, True, False),
    ],
    "savurma": [
        (0.0, "savur", -1.0, True, True),
    ],
    "ifsa": [
        (-0.05, "gerilim", -3.0, True, False),
        (0.0, "braam", -2.0, False, False),
        (0.0, "catirti", 0.5, True, True),
        (0.0, "alt_dusus", 2.0, True, False),
    ],
    "deklansor": [
        (0.0, "deklansor", 0.0, True, True),
        (0.0, "catirti", -10.0, True, False),
    ],
    "yarik": [
        (0.0, "yirt", 3.0, True, True),
        (0.0, "catirti", 0.0, True, False),
        (0.0, "darbe", 3.0, True, False),
    ],
    "nabiz": [
        (0.0, "kalp", 0.0, False, True),
        (0.0, "tok", -8.0, True, False),
        (0.28, "tok", -8.0, True, False),
    ],
}

# src/kit/temel.ts içindeki R tablosunun renk adları
RENKLER: tuple[str, ...] = ("kirmizi", "sari", "mavi", "nane", "kagit", "murekkep", "komur", "gri")
_GECERLI_ALANLAR = frozenset({"t", "an", "guc", "yon", "renk"})
_CAKISAN_ALANLAR = frozenset({"efekt", "yazi", "hiza", "db", "sure"})
_ESIKLI_TURLER = frozenset({"carpma", "ifsa", "yarik"})
_GUC_MIN = 0.3
_GUC_MAKS = 1.5
_IFSA_MIN_SN = 1.5
_EN_AZ_ARALIK_SN = 0.6
_PAY = 1e-6
_MUZIK_TABAN_DB = -45.0


def _sayi_mi(deger: Any) -> bool:
    return isinstance(deger, (int, float)) and not isinstance(deger, bool) and math.isfinite(float(deger))


def dogrula(
    olaylar: list[dict[str, Any]],
    sure_sn: float,
    cevir: Callable[[float], float] | None = None,
) -> None:
    """Olay listesindeki an satırlarını doğrular; hata varsa ValueError fırlatır."""
    an_zamanlari: list[tuple[float, int]] = []
    for i, o in enumerate(olaylar):
        if not isinstance(o, dict) or "an" not in o:
            continue

        tur = o["an"]
        if not isinstance(tur, str) or tur not in AN_SESLER:
            raise ValueError(
                f"Olay #{i} bilinmeyen an: {tur!r}. Geçerli olanlar: {', '.join(AN_SESLER)}"
            )

        for k in o:
            if k in _CAKISAN_ALANLAR:
                raise ValueError(f"Olay #{i}: 'an' ile '{k}' birlikte yazılamaz.")
            if k not in _GECERLI_ALANLAR:
                raise ValueError(
                    f"Olay #{i} bilinmeyen alan: {k!r}. Geçerli olanlar: {', '.join(sorted(_GECERLI_ALANLAR))}"
                )

        if "t" not in o or not _sayi_mi(o["t"]):
            raise ValueError(f"Olay #{i} geçersiz 't' değeri: {o.get('t')!r}. 0..{sure_sn} arası sayı olmalı.")
        t_ham = float(o["t"])
        if t_ham < -_PAY or t_ham > float(sure_sn) + _PAY:
            raise ValueError(f"Olay #{i} 't' aralığın dışında: {t_ham} (0..{sure_sn}).")

        if "guc" in o:
            if not _sayi_mi(o["guc"]):
                raise ValueError(
                    f"Olay #{i} geçersiz 'guc' değeri: {o['guc']!r}. {_GUC_MIN}..{_GUC_MAKS} arası sayı olmalı."
                )
            guc = float(o["guc"])
            if guc < _GUC_MIN or guc > _GUC_MAKS:
                raise ValueError(f"Olay #{i} 'guc' aralığın dışında: {guc} ({_GUC_MIN}..{_GUC_MAKS}).")

        if "yon" in o:
            if tur != "savurma":
                raise ValueError(f"Olay #{i}: 'yon' yalnız 'savurma' anında kullanılabilir (tür: '{tur}').")
            yon = o["yon"]
            if not _sayi_mi(yon) or float(yon) not in (1.0, -1.0):
                raise ValueError(f"Olay #{i} geçersiz 'yon' değeri: {yon!r}. Geçerli olanlar: 1, -1")

        if "renk" in o:
            renk = o["renk"]
            if not isinstance(renk, str) or renk not in RENKLER:
                raise ValueError(
                    f"Olay #{i} bilinmeyen renk: {renk!r}. Geçerli olanlar: {', '.join(RENKLER)}"
                )

        tv = float(cevir(t_ham)) if cevir is not None else t_ham
        if tur == "ifsa" and tv < _IFSA_MIN_SN - _PAY:
            raise ValueError(f"Olay #{i}: 'ifsa' anı en az {_IFSA_MIN_SN} sn olmalı (video zamanı: {tv}).")
        an_zamanlari.append((tv, i))

    an_zamanlari.sort(key=lambda x: (x[0], x[1]))
    for (t1, i1), (t2, i2) in zip(an_zamanlari, an_zamanlari[1:]):
        if (t2 - t1) < _EN_AZ_ARALIK_SN - _PAY:
            raise ValueError(
                f"Olay #{i1} ({t1:.3f} sn) ile Olay #{i2} ({t2:.3f} sn) arası {t2 - t1:.3f} sn; "
                f"iki an arasında en az {_EN_AZ_ARALIK_SN} sn olmalı."
            )


def ac(olaylar: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Doğrulanmış olay listesindeki an satırlarını ses katmanlarına açar."""
    sonuc: list[dict[str, Any]] = []
    for i, o in enumerate(olaylar):
        if not isinstance(o, dict) or "an" not in o:
            sonuc.append(o)
            continue
        tur = o["an"]
        if tur not in AN_SESLER:
            raise ValueError(
                f"Olay #{i} bilinmeyen an: {tur!r}. Geçerli olanlar: {', '.join(AN_SESLER)}"
            )
        t = float(o["t"])
        guc = float(o.get("guc", 1.0))
        guc_db = 20.0 * math.log10(guc)
        yon = int(round(float(o.get("yon", 1))))

        for kayma, efekt, db, tepe, oncu in AN_SESLER[tur]:
            satir: dict[str, Any] = {
                "t": round(t + kayma, 6),
                "efekt": efekt,
                "db": db + guc_db,
                "an": tur,
                "anT": t,
            }
            if tepe:
                satir["hiza"] = "tepe"
            if not oncu:
                satir["katman"] = True
            if tur == "savurma":
                satir["pan"] = [0.8, -0.8] if yon == 1 else [-0.8, 0.8]
            sonuc.append(satir)
    return sonuc


def muzik_isle(
    muzik: np.ndarray,
    anlar: list[dict[str, Any]],
    sr: int = ORNEK_HIZI,
) -> np.ndarray:
    """An olaylarına göre müziğe en çok 6 dB kısma ve ifsa hazırlığında bas incelmesi uygular."""
    x = np.asarray(muzik, dtype=np.float64)
    n = x.shape[0]
    if n == 0 or not anlar:
        return x.copy()

    kazanc_db = np.zeros(n, dtype=np.float64)
    oran = np.zeros(n, dtype=np.float64)

    for o in anlar:
        tur = o.get("an")
        t = float(o["t"])
        if tur in ("carpma", "ifsa"):
            i0 = max(0, int(math.floor(t * sr)))
            i1 = min(n, int(math.ceil((t + 0.504) * sr)) + 1)
            if i0 < i1:
                tt = np.arange(i0, i1, dtype=np.float64) / float(sr)
                egri = np.interp(tt, (t, t + 0.004, t + 0.504), (0.0, -6.0, 0.0))
                kazanc_db[i0:i1] = np.minimum(kazanc_db[i0:i1], egri)
        if tur == "ifsa":
            i0 = max(0, int(math.floor((t - 1.5) * sr)))
            i1 = min(n, int(math.ceil((t + 0.004) * sr)) + 1)
            if i0 < i1:
                tt = np.arange(i0, i1, dtype=np.float64) / float(sr)
                egri = np.interp(tt, (t - 1.5, t, t + 0.004), (0.0, 1.0, 0.0))
                oran[i0:i1] = np.maximum(oran[i0:i1], egri)

    y = x.copy()
    if np.any(oran > 0.0):
        ince = biquad_uygula(x, biquad_highpass(300.0, sr, q=0.70710678))
        w = oran[:, None] if x.ndim == 2 else oran
        y = x * (1.0 - w) + ince * w

    if np.any(kazanc_db < 0.0):
        kaz = np.power(10.0, kazanc_db / 20.0)
        y = y * (kaz[:, None] if y.ndim == 2 else kaz)

    return y


def _rms_db(x: np.ndarray) -> float:
    if x.size == 0:
        return 20.0 * math.log10(1e-12)
    rms = max(float(np.sqrt(np.mean(x * x))), 1e-12)
    return 20.0 * math.log10(rms)


def _referans_muzik_db(muz: np.ndarray, tum_db: float, t: float, sr: int) -> float:
    if t < 1.0:
        ref = tum_db
    else:
        m0 = max(0, int(round((t - 1.0) * sr)))
        m1 = min(muz.shape[0], int(round((t - 0.3) * sr)))
        ref = _rms_db(muz[m0:m1])
        if ref < _MUZIK_TABAN_DB:
            ref = tum_db
    return max(ref, _MUZIK_TABAN_DB)


def one_cikma(
    an_kanali: np.ndarray,
    ham_muzik: np.ndarray,
    anlar: list[dict[str, Any]],
    sr: int = ORNEK_HIZI,
) -> list[dict[str, Any]]:
    """Her an için tam bant ve 180 Hz üstü (telefon) öne çıkma değerlerini (dB) ölçer."""
    if not anlar:
        return []

    an_st = stereo_yap(an_kanali)
    muz_st = stereo_yap(ham_muzik)
    hp180 = biquad_highpass(180.0, sr)
    an_tel = biquad_uygula(an_st, [hp180, hp180])
    muz_tel = biquad_uygula(muz_st, [hp180, hp180])

    tum_tam_db = _rms_db(muz_st)
    tum_tel_db = _rms_db(muz_tel)

    sonuclar: list[dict[str, Any]] = []
    for o in anlar:
        t = float(o["t"])
        tur = str(o["an"])
        guc = float(o.get("guc", 1.0))

        a0 = max(0, int(round((t - 0.03) * sr)))
        a1 = min(an_st.shape[0], int(round((t + 0.07) * sr)))

        tam_db = _rms_db(an_st[a0:a1]) - _referans_muzik_db(muz_st, tum_tam_db, t, sr)
        tel_db = _rms_db(an_tel[a0:a1]) - _referans_muzik_db(muz_tel, tum_tel_db, t, sr)

        if tur in _ESIKLI_TURLER:
            esik = 6.0 + 20.0 * math.log10(min(guc, 1.0))
            yeterli = (tam_db >= esik) and (tel_db >= esik)
        else:
            yeterli = True

        sonuclar.append({
            "t": t,
            "an": tur,
            "tam_db": tam_db,
            "telefon_db": tel_db,
            "yeterli": bool(yeterli),
        })
    return sonuclar
