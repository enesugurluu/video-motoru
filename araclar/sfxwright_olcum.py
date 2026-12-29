"""sfxwright deposundan alınan ve uyarlanan ses/hareket ölçüm yardımcıları.

Kaynak: https://github.com/m4bwav/sfxwright
Commit: 204831be338df55011039f57326e4ea495f11490
Lisans: MIT, Lisans metni: UCUNCU_TARAF.md

Aynen alınan fonksiyonlar: percentile, median, motion_events, matched.
Uyarlanan fonksiyonlar: mono_loss, hareket_egrisi (video_motion uyarlaması).
"""

from __future__ import annotations

import math

import numpy as np


def percentile(values, q):
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))]


def median(values):
    return percentile(values, 0.5)


def motion_events(motion, fps, k=3.0, floor=0.1, refractory=4):
    """Frame indexes where motion starts: half-wave rise of the motion curve, local peaks above median + k MAD
    and above `floor` of the largest rise, at least `refractory` frames apart (a flash's off-change is not an event)."""
    rise = [0.0] + [max(0.0, b - a) for a, b in zip(motion, motion[1:])]
    if len(rise) < 3 or max(rise) <= 0:
        return []
    m = median(rise)
    mad = median([abs(v - m) for v in rise])
    t = max(m + k * 1.4826 * mad, floor * max(rise), 1e-9)
    out = []
    for i in range(1, len(rise)):
        right = rise[i + 1] if i + 1 < len(rise) else 0.0
        if rise[i] > t and rise[i] >= rise[i - 1] and rise[i] >= right and (not out or i - out[-1] > refractory):
            out.append(i)
    return out


def matched(video_s, audio_s, shift_s, tol_s):
    return sum(1 for v in video_s if any(abs(a - v - shift_s) <= tol_s + 1e-9 for a in audio_s))


def mono_loss(ses: np.ndarray) -> float:
    """Kanallar monoya toplandığında oluşan güç kaybını (dB) hesaplar; tek kanal veya sessizlikte 0.0 döner."""
    arr = np.asarray(ses, dtype=np.float64)
    if arr.ndim < 2 or arr.shape[1] < 2 or arr.shape[0] == 0:
        return 0.0
    pw = float(np.mean(arr * arr))
    if pw <= 0.0:
        return 0.0
    mono = np.mean(arr, axis=1)
    summed = float(np.mean(mono * mono))
    return round(min(60.0, -10.0 * math.log10(max(summed, 1e-12) / pw)), 2)


def hareket_egrisi(kareler: np.ndarray) -> list[float]:
    """(N, 192, 108) uint8 gri karelerden 12x12 hücrelerde en hareketli 3 hücre ortalaması eğrisini döndürür."""
    n = int(kareler.shape[0])
    if n == 0:
        return []
    if n == 1:
        return [0.0]

    h, w = int(kareler.shape[1]), int(kareler.shape[2])
    if h % 12 != 0 or w % 12 != 0:
        raise ValueError(f"Kare boyutu 12'nin katı olmalı: ({h}, {w})")
    satir, sutun = h // 12, w // 12
    en_cok = min(3, satir * sutun)

    out: list[float] = [0.0]
    parca = 256
    for bas in range(1, n, parca):
        son = min(n, bas + parca)
        onceki = kareler[bas - 1 : son - 1].astype(np.int16)
        simdi = kareler[bas:son].astype(np.int16)
        fark = np.abs(simdi - onceki)
        hucre = fark.reshape(son - bas, satir, 12, sutun, 12).mean(axis=(2, 4))
        duz = hucre.reshape(son - bas, satir * sutun)
        top_vals = np.partition(duz, -en_cok, axis=1)[:, -en_cok:]
        out.extend(top_vals.mean(axis=1).tolist())
    return out
