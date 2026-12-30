"""Video ritmini ölçer: ilk an, en uzun olaysız aralık, an ve ifsa sayısı."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import esitle
import parca
import yazi_ses
from ses_ortak import PROJE_KOKU as _VARSAYILAN_KOK, utf8_konsol

PROJE_KOKU: Path = _VARSAYILAN_KOK
_PAY = 1e-6


def olc(
    sahneler: list[tuple[float, float]],
    olaylar: list[dict[str, Any]],
    sure: float,
) -> dict[str, Any]:
    """Sahne başları ve video zamanındaki olaylardan ritim ölçütlerini ve önerileri hesaplar."""
    s = float(sahneler[-1][0]) if len(sahneler) > 1 else float(sure)
    s = max(0.0, s)

    noktalar: list[float] = [0.0, s]
    for bas, _ in sahneler:
        b = float(bas)
        if -_PAY <= b <= s + _PAY:
            noktalar.append(min(s, max(0.0, b)))

    ilk_an: float | None = None
    an_sayisi = 0
    ifsa_sayisi = 0

    for o in olaylar:
        if not isinstance(o, dict):
            continue
        if "efekt" not in o and "yazi" not in o and "an" not in o:
            continue
        t = float(o["t"])
        if t < -_PAY or t > s + _PAY:
            continue
        tc = min(s, max(0.0, t))
        noktalar.append(tc)
        if "an" in o:
            an_sayisi += 1
            if ilk_an is None or tc < ilk_an:
                ilk_an = tc
            if o.get("an") == "ifsa":
                ifsa_sayisi += 1

    noktalar.sort()
    en_bas, en_son, en_uz = 0.0, 0.0, -1.0
    for a, b in zip(noktalar, noktalar[1:]):
        if b - a > en_uz:
            en_bas, en_son, en_uz = a, b, b - a

    oneriler: list[str] = []
    if ilk_an is None:
        oneriler.append("İlk an yok; ilk 1 sn içinde bir an ekle.")
    elif ilk_an > 1.0 + _PAY:
        oneriler.append(f"İlk an {ilk_an:.2f} sn; 1 sn içine çek.")

    if en_uz > 2.0 + _PAY:
        oneriler.append(
            f"En uzun olaysız aralık {en_uz:.2f} sn ({en_bas:.2f}-{en_son:.2f} sn); 2 sn sınırını aşıyor."
        )

    en_az_an = math.floor((s + 1e-9) / 15.0)
    if an_sayisi < en_az_an:
        oneriler.append(f"An sayısı {an_sayisi}; {s:.1f} sn için en az {en_az_an} an önerilir.")

    if ifsa_sayisi > 1:
        oneriler.append(f"ifsa sayısı {ifsa_sayisi}; bir videoda en çok 1 ifsa önerilir.")

    return {
        "S": s,
        "ilk_an": ilk_an,
        "bosluk": [en_bas, en_son],
        "an_sayisi": an_sayisi,
        "ifsa_sayisi": ifsa_sayisi,
        "oneriler": oneriler,
    }


def _sahneleri_al(vid: str) -> list[tuple[float, float]]:
    eski_kok = parca.PROJE_KOKU
    parca.PROJE_KOKU = PROJE_KOKU
    try:
        _, sahneler = parca.sahneleri_oku(vid)
    finally:
        parca.PROJE_KOKU = eski_kok
    return [(bas / parca.FPS, son / parca.FPS) for bas, son in sahneler]


def _olaylari_cevir(olaylar: list[dict[str, Any]], capa: list[list[float]]) -> list[dict[str, Any]]:
    noktalar = esitle.genislet(capa)
    if len(noktalar) < 2:
        raise ValueError("esitleme.json içinde en az iki çapa olmalı.")
    os_, vs = zip(*noktalar)
    if any(b <= a for a, b in zip(os_, os_[1:])) or any(b <= a for a, b in zip(vs, vs[1:])):
        raise ValueError("esitleme.json çapaları iki eksende de artmalı.")
    acilmis = yazi_ses.ac(olaylar)
    return [{**o, "t": float(np.interp(float(o["t"]), os_, vs))} for o in acilmis]


def _arguman_ayristir(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ritim.py",
        description="Videonun ritmini ölçer ve gerekirse öneri yazar.",
    )
    parser.add_argument("vid", help="Video kimliği (src/videolar/<vid>)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    args = _arguman_ayristir(sys.argv[1:] if argv is None else argv)
    vid = str(args.vid)

    try:
        klasor = PROJE_KOKU / "src" / "videolar" / vid
        ses_yol = klasor / "ses.json"
        if not ses_yol.is_file():
            raise FileNotFoundError(f"ses.json bulunamadı: {ses_yol}")
        es_yol = klasor / "esitleme.json"
        if not es_yol.is_file():
            raise FileNotFoundError(f"esitleme.json bulunamadı: {es_yol}")

        ses = json.loads(ses_yol.read_text(encoding="utf-8"))
        es = json.loads(es_yol.read_text(encoding="utf-8"))
        sure = float(es["sureSn"])
        sahneler = _sahneleri_al(vid)
        olaylar = _olaylari_cevir(list(ses.get("olaylar", [])), es["capa"])
        r = olc(sahneler, olaylar, sure)

        ilk_an_metin = "yok" if r["ilk_an"] is None else f"{r['ilk_an']:.2f} sn"
        b0, b1 = r["bosluk"]
        print(f"Ritim raporu: {vid} (S = {r['S']:.2f} sn)")
        print(f"  İlk an: {ilk_an_metin}")
        print(f"  En uzun olaysız aralık: {b1 - b0:.2f} sn ({b0:.2f}-{b1:.2f} sn)")
        print(f"  An sayısı: {r['an_sayisi']} (ifsa: {r['ifsa_sayisi']})")
        if r["oneriler"]:
            print("Öneriler:")
            for oneri in r["oneriler"]:
                print(f"  - {oneri}")
        else:
            print("Öneri yok.")
        return 0
    except Exception as hata:
        mesaj = " ".join(str(hata).splitlines()).strip()
        print(f"HATA: {mesaj}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
