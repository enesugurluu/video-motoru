"""Yazı hareketlerini (src/kit/hareketli-yazi.tsx) ses efektlerine bağlar.

ses.json içinde {"t": 3.2, "yazi": "fosfor"} yazılır; t, HareketliYazi'nin sahnedeki `bas` anının videodaki karşılığıdır.
Hareketin hangi anında hangi efektin çalacağını bu dosya bilir. İsteğe bağlı: "sure" (hareketin süresi) ve "db".
"""

from __future__ import annotations

from typing import Any

# src/kit/hareketli-yazi.tsx içindeki SURE ile aynı
SURE = {"daktilo": 1.2, "fosfor": 0.9, "sansur": 1.6, "degis": 1.3, "fidye": 0.8, "yanki": 0.6}
TUS_ARALIGI = 0.11
# (hareketin 0..1 anı, efekt, dB, tepe mi). "tepe" ise efektin en güçlü yeri o ana gelir, değilse başı.
# vurus en güçlü yerine yaklaşık 0,1 sn sonra varır; bu yüzden hareketin oturduğu andan biraz önce başlar.
# Seslendirme varken 0,9 sn'den yakın efektlerin yalnız önemlisi kalır (ses_tasarim._seyrelt).
SESLER: dict[str, list[tuple[float, str, float, bool]]] = {
    "daktilo": [],  # tuş sesleri aşağıda süreye göre dizilir
    "fosfor": [(0.72, "whoosh", -2.0, True)],                             # bant sözcüğün ortasında
    "sansur": [(0.0, "kesik", -4.0, False), (0.76, "vurus", 0.0, False)],  # kapanış, açılış
    "degis": [(0.40, "whoosh", -5.0, True), (0.72, "vurus", 0.0, False)],  # üstünü çizme, yeni sözcüğün oturması
    "fidye": [(0.05, "damga", -3.0, False), (0.85, "damga", 0.0, False)],  # ilk ve son kâğıt
    "yanki": [(0.0, "vurus", 0.0, False)],
}


def ac(olaylar: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """"yazi" olaylarını efekt olaylarına açar; öbür olaylar olduğu gibi kalır."""
    sonuc: list[dict[str, Any]] = []
    for i, o in enumerate(olaylar):
        if "yazi" not in o:
            sonuc.append(o)
            continue
        tur = o["yazi"]
        if tur not in SESLER:
            raise ValueError(f"Olay #{i} bilinmeyen yazı hareketi: {tur!r}. Geçerli olanlar: {', '.join(SESLER)}")
        if "efekt" in o or "hiza" in o or "an" in o:
            raise ValueError(f"Olay #{i}: 'yazi' ile 'efekt', 'hiza' ya da 'an' birlikte yazılamaz.")
        t, sure, db = float(o["t"]), float(o.get("sure", SURE[tur])), float(o.get("db", 0.0))
        if sure <= 0:
            raise ValueError(f"Olay #{i}: 'sure' pozitif olmalı: {sure}")
        if tur == "daktilo":
            n = max(1, round(sure / TUS_ARALIGI))
            # Her üçüncü tuş biraz güçlü: tek düze duyulmasın.
            sonuc += [{"t": round(t + k * sure / n, 3), "efekt": "klavye", "db": db - (9.0 if k % 3 else 7.0)} for k in range(n)]
            continue
        for an, efekt, ek, tepe in SESLER[tur]:
            sonuc.append({"t": round(t + an * sure, 3), "efekt": efekt, "db": db + ek, **({"hiza": "tepe"} if tepe else {})})
    return sonuc
