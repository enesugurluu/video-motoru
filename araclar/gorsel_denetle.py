"""Render öncesi görsel kusur denetçisi.

Kullanım:
  gorsel_denetle.py <id|hepsi> [--adim 5] [--paket YOL] [--cikti cikti/denetim]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parca
from ses_ortak import PROJE_KOKU, utf8_konsol

EN = 1080
BOY = 1920
FPS = 30

# Kural eşikleri
TASMA_ESIK = 8.0
TASMA_ICERME = 0.70
IC_PAY = 0.05  # yazı ile levha kenarı arasında en az boşluk (punto katı, en çok 8 px)
TASMA_OYNAMA = 3.0  # levha ya da yazı bu kadar oynuyorsa giriş/çıkış animasyonudur
GUVENLI_TOLERANS = 12.0
SILIK_KONTRAST = 1.5
HARF_UST = 0.19  # Archivo satır kutusunun büyük harf üstünde kalan payı (punto katı)
HARF_ALT = 0.21  # taban çizgisinin altında kalan pay
KENAR_PAY = 16.0
# Güvenli alan tek yerde tanımlıdır: src/kit/temel.ts içindeki GUVENLI (sol, sag, ust, alt).
_TEMEL_TS = Path(__file__).resolve().parent.parent / "src/kit/temel.ts"


def _guvenli_oku(yol: Path = _TEMEL_TS) -> tuple[float, float, float, float]:
    m = re.search(r"export const GUVENLI\s*=\s*\{([^}]*)\}", yol.read_text("utf-8"))
    if not m:
        raise RuntimeError(f"GUVENLI tanımı bulunamadı: {yol}")
    alan = {k: float(v) for k, v in re.findall(r"(sol|sag|ust|alt)\s*:\s*(-?\d+(?:\.\d+)?)", m.group(1))}
    if set(alan) != {"sol", "sag", "ust", "alt"}:
        raise RuntimeError(f"GUVENLI dört kenarı da içermeli: {m.group(0)}")
    return alan["sol"], alan["sag"], alan["ust"], alan["alt"]


GUVENLI = _guvenli_oku()  # sol, sag, ust, alt
BINME_ORAN = 0.12
PUNTO_UYARI = 34.0
PUNTO_HATA = 26.0
KONTRAST_ESIK = 2.2
KOSE_BOSLUK_ESIK = 6.0
KOSE_RENK_FARK = 24.0
BOS_SURE_SN = 0.7
DONUK_SURE_SN = 2.5
KALICILIK_SN = 0.5

ARACLAR_KOKU = Path(__file__).resolve().parent
TOPLAYICI = ARACLAR_KOKU / "gorsel_denetle.mjs"

Nokta = tuple[float, float]
Kutu = list[float]
Bulgu = dict[str, Any]

_RGB_DESEN = re.compile(
    r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)",
    re.I,
)


class DenetimHata(Exception):
    """Görsel denetim çalışma hatası."""


# --- Renk ve WCAG kontrast ---

def renk_coz(metin: str) -> tuple[int, int, int, float] | None:
    """CSS renk dizgesini (r, g, b, a) biçimine çözer."""
    s = (metin or "").strip().lower()
    if not s or s in ("none", "transparent"):
        return None
    m = _RGB_DESEN.fullmatch(s)
    if m:
        r = max(0, min(255, int(round(float(m.group(1))))))
        g = max(0, min(255, int(round(float(m.group(2))))))
        b = max(0, min(255, int(round(float(m.group(3))))))
        if m.group(4) is None:
            a = 1.0
        elif m.group(4).endswith("%"):
            a = float(m.group(4)[:-1]) / 100.0
        else:
            a = float(m.group(4))
        return (r, g, b, max(0.0, min(1.0, a)))
    if s.startswith("#"):
        h = s[1:]
        if len(h) in (3, 4):
            r = int(h[0] * 2, 16)
            g = int(h[1] * 2, 16)
            b = int(h[2] * 2, 16)
            a = int(h[3] * 2, 16) / 255.0 if len(h) == 4 else 1.0
            return (r, g, b, a)
        if len(h) in (6, 8):
            r = int(h[0:2], 16)
            g = int(h[2:4], 16)
            b = int(h[4:6], 16)
            a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
            return (r, g, b, a)
    return None


def _kanal_lin(c: float) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def goreli_parlaklik(rgb: tuple[int, int, int]) -> float:
    return 0.2126 * _kanal_lin(rgb[0]) + 0.7152 * _kanal_lin(rgb[1]) + 0.0722 * _kanal_lin(rgb[2])


def wcag_kontrast(c1: tuple[int, int, int], c2: tuple[int, int, int]) -> float:
    l1, l2 = goreli_parlaklik(c1), goreli_parlaklik(c2)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


# --- 2B geometri ---

def _cokgen_imzali_alan(noktalar: list[Nokta]) -> float:
    n = len(noktalar)
    if n < 3:
        return 0.0
    toplam = 0.0
    for i in range(n):
        x1, y1 = noktalar[i]
        x2, y2 = noktalar[(i + 1) % n]
        toplam += x1 * y2 - x2 * y1
    return toplam * 0.5


def _ccw_yap(noktalar: list[Nokta]) -> list[Nokta]:
    pts = [(float(x), float(y)) for x, y in noktalar]
    return list(reversed(pts)) if _cokgen_imzali_alan(pts) < 0 else pts


def nokta_cokgende_mi(px: float, py: float, koseler: list[Nokta]) -> bool:
    n = len(koseler)
    if n < 3:
        return False
    icinde = False
    j = n - 1
    for i in range(n):
        xi, yi = koseler[i]
        xj, yj = koseler[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi):
            icinde = not icinde
        j = i
    return icinde


def cokgen_kesisim_alani(ozne: list[Nokta], kirpan: list[Nokta]) -> float:
    """Sutherland-Hodgman ile iki dışbükey çokgenin kesişim alanı."""
    cikti = [(float(x), float(y)) for x, y in ozne]
    kirp = _ccw_yap(kirpan)
    if len(cikti) < 3 or len(kirp) < 3:
        return 0.0

    for i in range(len(kirp)):
        girdi = cikti
        cikti = []
        if not girdi:
            break
        ax, ay = kirp[i]
        bx, by = kirp[(i + 1) % len(kirp)]
        ex, ey = bx - ax, by - ay

        def _icinde(p: Nokta) -> bool:
            return ex * (p[1] - ay) - ey * (p[0] - ax) >= -1e-9

        def _kesis(p1: Nokta, p2: Nokta) -> Nokta:
            dx, dy = p2[0] - p1[0], p2[1] - p1[1]
            payda = ex * dy - ey * dx
            if abs(payda) < 1e-12:
                return p2
            t = ((ax - p1[0]) * ey - (ay - p1[1]) * ex) / (-payda)
            return (p1[0] + t * dx, p1[1] + t * dy)

        onceki = girdi[-1]
        for simdi in girdi:
            if _icinde(simdi):
                if not _icinde(onceki):
                    cikti.append(_kesis(onceki, simdi))
                cikti.append(simdi)
            elif _icinde(onceki):
                cikti.append(_kesis(onceki, simdi))
            onceki = simdi
    return abs(_cokgen_imzali_alan(cikti))


def _nokta_dondur(x: float, y: float, cos_a: float, sin_a: float) -> Nokta:
    return (x * cos_a - y * sin_a, x * sin_a + y * cos_a)


def _cokgen_disa_uzaklik(px: float, py: float, ccw_quad: list[Nokta]) -> float:
    """Noktanın CCW dışbükey çokgen dışına olan en büyük dik uzaklığı (içindeyse <= 0)."""
    en_buyuk = -1e9
    n = len(ccw_quad)
    for i in range(n):
        ax, ay = ccw_quad[i]
        bx, by = ccw_quad[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        uz = math.hypot(ex, ey)
        if uz < 1e-9:
            continue
        # CCW kenar için dış normal (sağ taraf): (ey/uz, -ex/uz)
        d = ((px - ax) * ey - (py - ay) * ex) / uz
        if d > en_buyuk:
            en_buyuk = d
    return en_buyuk


def _yazi_olculeri(y: dict[str, Any], aci: float) -> tuple[float, float, float, float]:
    """Yazının kendi eksenindeki harf kutusu: (genişlik, yükseklik, dik kayma, açı).

    Tarayıcı, dönük yazının eksen hizalı dış kutusunu ve harflerden yüksek satır kutusunu verir;
    burada dönüş şişmesi geri alınır, satır payı büyük harf yüksekliğine kırpılır.
    """
    w, h = float(y["w"]), float(y["h"])
    ca, sa = abs(math.cos(aci)), abs(math.sin(aci))
    det = ca * ca - sa * sa
    tw, th = w, h
    if abs(det) > 0.25:
        aday_w, aday_h = (w * ca - h * sa) / det, (h * ca - w * sa) / det
        if aday_w > 1.0 and aday_h > 1.0:
            tw, th = aday_w, aday_h
        else:
            aci = 0.0
    else:
        aci = 0.0
    punto = float(y.get("punto", 0.0))
    if y.get("kirpik") or th < punto * 0.8:
        return tw, th, 0.0, aci
    ust, alt = punto * HARF_UST, punto * HARF_ALT
    return tw, max(1.0, th - ust - alt), (ust - alt) * 0.5, aci


def _harf_dortgeni(y: dict[str, Any]) -> list[Nokta]:
    """Yazının tuvaldeki, dönüşü de hesaba katan harf dörtgeni."""
    tw, th, kayma, aci = _yazi_olculeri(y, float(y.get("aci", 0.0)))
    cx, cy = float(y["x"]) + float(y["w"]) * 0.5, float(y["y"]) + float(y["h"]) * 0.5
    c, s = math.cos(aci), math.sin(aci)
    cikti: list[Nokta] = []
    for dx, dy in ((-tw, -th), (tw, -th), (tw, th), (-tw, th)):
        ox, oy = _nokta_dondur(dx * 0.5, dy * 0.5 + kayma, c, s)
        cikti.append((cx + ox, cy + oy))
    return cikti


def _dekor_mu(y: dict[str, Any], yazilar: list[dict[str, Any]]) -> bool:
    """Aynı metin karede okunur boyda da varsa küçük kopya dekordur (uzaktaki tabela gibi)."""
    punto = float(y.get("punto", 0.0))
    return any(
        d is not y
        and d.get("metin") == y.get("metin")
        and float(d.get("punto", 0.0)) > punto * 1.15
        and float(d.get("punto", 0.0)) >= PUNTO_HATA
        and float(d.get("op", 1.0)) > 0.5
        for d in yazilar
    )


# --- Kalıcılık (ardışık örnek takibi) ---

def _yuvarla_kutu(kutu: list[float]) -> list[float]:
    return [round(float(v), 1) for v in kutu]


def _kalici_bulgular(
    olaylar: dict[int, dict[Any, dict[str, Any]]],
    sirali_kareler: list[int],
    tur: str,
    fps: float,
    esik_sn: float = KALICILIK_SN,
    katmanli: bool = False,
) -> list[Bulgu]:
    """Ardışık örneklerde en az esik_sn süren kusurları bulguya dönüştürür.

    olaylar[kare][anahtar] = {seviye, skor, metin, aciklama, kutu}
    katmanli=True iken önce 'hata' koşuları, bunların kapsamadığı yerlerde 'uyari' koşuları üretilir.
    """
    if not sirali_kareler:
        return []

    anahtarlar: list[Any] = []
    gorulen: set[Any] = set()
    for k in sirali_kareler:
        for a in olaylar.get(k, {}):
            if a not in gorulen:
                gorulen.add(a)
                anahtarlar.append(a)

    bulgular: list[Bulgu] = []

    def _kosulari_cikar(
        anahtar: Any,
        yalniz_hata: bool,
        atla_indeksler: set[int],
    ) -> tuple[list[Bulgu], set[int]]:
        cikti: list[Bulgu] = []
        kapsanan: set[int] = set()
        bas_i: int | None = None
        aktif: list[tuple[int, int, dict[str, Any]]] = []

        def _kapat() -> None:
            nonlocal bas_i, aktif
            if not aktif:
                return
            k_bas = aktif[0][1]
            k_son = aktif[-1][1]
            if (k_son - k_bas) / fps >= esik_sn - 1e-9:
                seviye = "hata" if yalniz_hata else (
                    "hata" if all(x[2]["seviye"] == "hata" for x in aktif) else "uyari"
                )
                adaylar = (
                    [x for x in aktif if x[2]["seviye"] == "uyari"] or aktif
                    if seviye == "uyari"
                    else aktif
                )
                en_kotu = max(adaylar, key=lambda x: x[2]["skor"])
                cikti.append({
                    "tur": tur,
                    "seviye": seviye,
                    "bas": round(k_bas / fps, 2),
                    "son": round(k_son / fps, 2),
                    "metin": en_kotu[2]["metin"],
                    "aciklama": en_kotu[2]["aciklama"],
                    "kare": int(en_kotu[1]),
                    "kutu": _yuvarla_kutu(en_kotu[2]["kutu"]),
                })
                for idx, _, _ in aktif:
                    kapsanan.add(idx)
            bas_i = None
            aktif = []

        for i, k in enumerate(sirali_kareler):
            if i in atla_indeksler:
                _kapat()
                continue
            o = olaylar.get(k, {}).get(anahtar)
            if o is not None and (not yalniz_hata or o["seviye"] == "hata"):
                if bas_i is None:
                    bas_i = i
                aktif.append((i, k, o))
            else:
                _kapat()
        _kapat()
        return cikti, kapsanan

    for anahtar in anahtarlar:
        if katmanli:
            hata_b, hata_idx = _kosulari_cikar(anahtar, yalniz_hata=True, atla_indeksler=set())
            bulgular.extend(hata_b)
            uyari_b, _ = _kosulari_cikar(anahtar, yalniz_hata=False, atla_indeksler=hata_idx)
            bulgular.extend(uyari_b)
        else:
            b, _ = _kosulari_cikar(anahtar, yalniz_hata=False, atla_indeksler=set())
            bulgular.extend(b)

    return bulgular


def _bolge_kes(img: np.ndarray, y: dict[str, Any]) -> np.ndarray | None:
    ih, iw = img.shape[:2]
    kx, ky = iw / EN, ih / BOY
    x, yy, w, h = (float(y[a]) for a in ("x", "y", "w", "h"))
    px1, py1 = max(0, int(math.floor(x * kx)) - 2), max(0, int(math.floor(yy * ky)) - 2)
    px2, py2 = min(iw, int(math.ceil((x + w) * kx)) + 2), min(ih, int(math.ceil((yy + h) * ky)) + 2)
    return img[py1:py2, px1:px2] if px2 > px1 and py2 > py1 else None


def _kontrast_olc(bolge: np.ndarray, y: dict[str, Any], yakin: float = 36.0) -> float | None:
    """Yazının bölgedeki en yaygın arka renge WCAG kontrastı; yazı görünmezse None."""
    renk = renk_coz(str(y.get("renk", "")))
    if renk is None:
        return None
    op = min(1.0, float(y.get("op", 1.0)) * renk[3])
    if op < 0.05:
        return None
    on = renk[:3]
    arka = _en_yaygin_arka_renk(bolge, on, yakin)
    etkin = tuple(int(round(a * (1.0 - op) + o * op)) for a, o in zip(arka, on))
    return wcag_kontrast(etkin, arka)


def _kisa_mi(y: dict[str, Any]) -> bool:
    """'08', '$$', 'A' gibi cümle olmayan işaret."""
    return len(re.sub(r"\s", "", str(y.get("metin", "")))) <= 3 or len(set(str(y.get("metin", ""))) - {" "}) == 1


def _levha_gorunur_mu(img: np.ndarray, lv: dict[str, Any]) -> bool:
    """Levhanın kenarında renk değişiyor mu? Zeminle aynı renkteki çerçevesiz kutu göze görünmez."""
    renk = renk_coz(str(lv.get("renk", "")))
    ham = lv.get("koseler", [])
    if renk is None or len(ham) != 4:
        return True
    quad = _ccw_yap([(float(p[0]), float(p[1])) for p in ham])
    ih, iw = img.shape[:2]
    kx, ky = iw / EN, ih / BOY
    bakilan = farkli = 0
    for i in range(4):
        (ax, ay), (bx, by) = quad[i], quad[(i + 1) % 4]
        uz = math.hypot(bx - ax, by - ay)
        if uz < 1e-6:
            continue
        nx, ny = (by - ay) / uz, -(bx - ax) / uz
        for t in (0.15, 0.3, 0.5, 0.7, 0.85):
            pikseller = []
            for adim in range(-8, 15, 2):
                px = int((ax + (bx - ax) * t + nx * adim) * kx)
                py = int((ay + (by - ay) * t + ny * adim) * ky)
                if 0 <= px < iw and 0 <= py < ih:
                    pikseller.append(img[py, px])
            if len(pikseller) < 6:
                continue
            bakilan += 1
            fark = np.linalg.norm(np.asarray(pikseller, np.float32) - np.asarray(renk[:3], np.float32), axis=1)
            farkli += bool(fark.max() > 40.0)
    return bakilan == 0 or farkli / bakilan > 0.3


def olcumleri_hazirla(
    olcumler: list[dict[str, Any]], kareler: dict[int, np.ndarray]
) -> list[dict[str, Any]]:
    """Karede görünmeyen yazıları atar, okunmak için konmamış olanları 'dekor' işaretler.

    - Üstünü geçiş paneli örten yazı: kutusunda kendi renginden piksel yoktur, atılır.
    - Zeminle aynı renkteki görünmez levha atılır.
    - Kapı/raf numarası gibi küçük kısa işaret, zemindeki silik dev harf ve aynı metnin
      uzaktaki küçük kopyası dekordur.
    """
    cikti: list[dict[str, Any]] = []
    for o in olcumler:
        img = kareler.get(int(o["kare"]))
        yazilar: list[dict[str, Any]] = []
        for y in o.get("yazilar", []):
            if float(y.get("w", 0)) <= 0 or float(y.get("h", 0)) <= 0:
                continue
            punto = float(y.get("punto", 0.0))
            kisa = _kisa_mi(y)
            dekor = (kisa and punto < PUNTO_UYARI) or _dekor_mu(y, o["yazilar"])
            bolge = _bolge_kes(img, y) if img is not None and img.size else None
            renk = renk_coz(str(y.get("renk", "")))
            if bolge is not None and renk is not None:
                if punto >= PUNTO_UYARI and float(y.get("op", 1.0)) * renk[3] > 0.9:
                    fark = np.linalg.norm(bolge.astype(np.float32) - np.asarray(renk[:3], np.float32), axis=2)
                    if float((fark < 70.0).mean()) < 0.01:
                        continue
                if kisa and not dekor:
                    k = _kontrast_olc(bolge, y, yakin=10.0)
                    dekor = k is not None and k < SILIK_KONTRAST
            yazilar.append({**y, "dekor": True} if dekor else y)
        levhalar = o.get("levhalar", [])
        if img is not None and img.size:
            levhalar = [lv for lv in levhalar if _levha_gorunur_mu(img, lv)]
        cikti.append({**o, "yazilar": yazilar, "levhalar": levhalar})
    return cikti


# --- 8 SAF KURAL FONKSİYONU ---

def kural_tasma(olcumler: list[dict[str, Any]], fps: float = FPS) -> list[Bulgu]:
    """1) Yazı levhasından taşıyorsa hata, levha kenarına çok yakınsa uyarı."""
    sirali = sorted(olcumler, key=lambda o: o["kare"])
    olaylar: dict[int, dict[Any, dict[str, Any]]] = {}

    son_tasma: dict[Any, float] = {}

    for o in sirali:
        kare = int(o["kare"])
        levhalar = o.get("levhalar", [])
        if not levhalar:
            continue
        for y in o.get("yazilar", []):
            w, h = float(y.get("w", 0)), float(y.get("h", 0))
            if w <= 0 or h <= 0 or float(y.get("op", 1.0)) < 0.05 or y.get("dekor"):
                continue
            x, yy = float(y["x"]), float(y["y"])
            pay = min(8.0, float(y.get("punto", 0.0)) * IC_PAY)
            cx, cy = x + w * 0.5, yy + h * 0.5
            y_poly: list[Nokta] = [(x, yy), (x + w, yy), (x + w, yy + h), (x, yy + h)]

            for lv in levhalar:
                ham_k = lv.get("koseler", [])
                if len(ham_k) != 4:
                    continue
                # Levha yazının atası ya da atasının kardeşi değilse arkadan geçen başka bir nesnedir.
                lv_ust = str(lv.get("blok", "")).rpartition("/")[0]
                if lv_ust and not str(y.get("blok", "")).startswith(lv_ust + "/"):
                    continue
                koseler: list[Nokta] = [(float(p[0]), float(p[1])) for p in ham_k]
                if not nokta_cokgende_mi(cx, cy, koseler):
                    continue

                # Levha açısını p0 -> p1 kenarından al
                ux = koseler[1][0] - koseler[0][0]
                uy = koseler[1][1] - koseler[0][1]
                aci = math.atan2(uy, ux)
                cos_m, sin_m = math.cos(-aci), math.sin(-aci)

                # Levhayı kendi eksenine çevir
                l_donuk = [_nokta_dondur(px, py, cos_m, sin_m) for px, py in koseler]
                lx1 = min(p[0] for p in l_donuk)
                lx2 = max(p[0] for p in l_donuk)
                ly1 = min(p[1] for p in l_donuk)
                ly2 = max(p[1] for p in l_donuk)

                # Yazıyı levha eksenine çevir (harf kutusu; açı ölçülmediyse levhanınki sayılır)
                y_aci = float(y["aci"]) if "aci" in y else aci
                y_donuk = [
                    _nokta_dondur(px, py, cos_m, sin_m) for px, py in _harf_dortgeni({**y, "aci": y_aci})
                ]
                tx1 = min(p[0] for p in y_donuk)
                tx2 = max(p[0] for p in y_donuk)
                ty1 = min(p[1] for p in y_donuk)
                ty2 = max(p[1] for p in y_donuk)

                ix = max(0.0, min(lx2, tx2) - max(lx1, tx1))
                iy = max(0.0, min(ly2, ty2) - max(ly1, ty1))
                t_alan = max(1e-6, (tx2 - tx1) * (ty2 - ty1))
                oran_eksen = (ix * iy) / t_alan
                oran_tuval = cokgen_kesisim_alani(y_poly, koseler) / max(1e-6, w * h)
                if max(oran_eksen, oran_tuval) < TASMA_ICERME:
                    continue

                tasma = max(lx1 - tx1, tx2 - lx2, ly1 - ty1, ty2 - ly2)
                anahtar = (y.get("blok", ""), lv.get("blok", ""))
                onceki = son_tasma.get(anahtar)
                son_tasma[anahtar] = tasma
                if onceki is not None and abs(tasma - onceki) > TASMA_OYNAMA:
                    continue
                if tasma > -pay:
                    mevcut = olaylar.setdefault(kare, {}).get(anahtar)
                    if mevcut is None or tasma > mevcut["skor"]:
                        aciklama = (
                            f"Yazı levhadan {tasma:.0f} px taşıyor"
                            if tasma >= 1
                            else f"Yazı levha kenarına çok yakın: {max(0.0, -tasma):.0f} px boşluk"
                        )
                        olaylar[kare][anahtar] = {
                            "seviye": "hata" if tasma >= 1 else "uyari",
                            "skor": tasma,
                            "metin": str(y.get("metin", "")),
                            "aciklama": aciklama,
                            "kutu": [x, yy, w, h],
                        }

    return _kalici_bulgular(olaylar, [int(o["kare"]) for o in sirali], "tasma", fps, katmanli=True)


def kural_ekran(olcumler: list[dict[str, Any]], fps: float = FPS) -> list[Bulgu]:
    """2) Tuval dışına veya kenara 16 px'ten yakın yazı -> hata; güvenli alan dışı -> uyarı."""
    sirali = sorted(olcumler, key=lambda o: o["kare"])
    olaylar: dict[int, dict[Any, dict[str, Any]]] = {}
    g_sol, g_sag, g_ust, g_alt = GUVENLI

    # Kamera yaklaşıp uzaklaşırken kenara değen ama başka anda tam okunan yazı hata değildir.
    tam_gorunen: dict[Any, int] = {}
    for o in sirali:
        for y in o.get("yazilar", []):
            x1, y1 = float(y["x"]), float(y["y"])
            x2, y2 = x1 + float(y["w"]), y1 + float(y["h"])
            if min(x1, y1, EN - x2, BOY - y2) >= KENAR_PAY and float(y.get("op", 1.0)) > 0.8:
                tam_gorunen[y.get("blok", "")] = tam_gorunen.get(y.get("blok", ""), 0) + 1
    adim = (int(sirali[1]["kare"]) - int(sirali[0]["kare"])) if len(sirali) > 1 else 1
    yeter = max(1, math.ceil(KALICILIK_SN * fps / max(1, adim)))

    for o in sirali:
        kare = int(o["kare"])
        for y in o.get("yazilar", []):
            if y.get("muaf") or y.get("dekor"):
                continue
            w, h = float(y.get("w", 0)), float(y.get("h", 0))
            if w <= 0 or h <= 0 or float(y.get("op", 1.0)) < 0.05:
                continue
            x1, y1 = float(y["x"]), float(y["y"])
            x2, y2 = x1 + w, y1 + h
            blok = y.get("blok", "")

            kenar_ihlal = max(KENAR_PAY - x1, KENAR_PAY - y1, x2 - (EN - KENAR_PAY), y2 - (BOY - KENAR_PAY))
            if kenar_ihlal > 0:
                disari = x1 < 0 or y1 < 0 or x2 > EN or y2 > BOY
                neden = "tuval dışına çıkıyor" if disari else f"tuval kenarına {KENAR_PAY - kenar_ihlal:.0f} px yakın"
                olaylar.setdefault(kare, {})[blok] = {
                    "seviye": "uyari" if tam_gorunen.get(blok, 0) >= yeter or _kisa_mi(y) else "hata",
                    "skor": 1000.0 + kenar_ihlal,
                    "metin": str(y.get("metin", "")),
                    "aciklama": f"Yazı {neden} (kutu [{x1:.0f}, {y1:.0f}, {x2:.0f}, {y2:.0f}])",
                    "kutu": [x1, y1, w, h],
                }
                continue

            guv_ihlal = -GUVENLI_TOLERANS + max(g_sol - x1, x2 - g_sag, g_ust - y1, y2 - g_alt)
            if guv_ihlal > 0 and not _kisa_mi(y):
                kenarlar: list[str] = []
                if x1 < g_sol:
                    kenarlar.append(f"sol {x1:.0f}<{g_sol:.0f}")
                if x2 > g_sag:
                    kenarlar.append(f"sağ {x2:.0f}>{g_sag:.0f}")
                if y1 < g_ust:
                    kenarlar.append(f"üst {y1:.0f}<{g_ust:.0f}")
                if y2 > g_alt:
                    kenarlar.append(f"alt {y2:.0f}>{g_alt:.0f}")
                olaylar.setdefault(kare, {})[blok] = {
                    "seviye": "uyari",
                    "skor": guv_ihlal,
                    "metin": str(y.get("metin", "")),
                    "aciklama": f"Güvenli alan dışında ({', '.join(kenarlar)})",
                    "kutu": [x1, y1, w, h],
                }

    return _kalici_bulgular(olaylar, [int(o["kare"]) for o in sirali], "ekran", fps, katmanli=True)


def kural_binme(olcumler: list[dict[str, Any]], fps: float = FPS) -> list[Bulgu]:
    """3) Farklı bloktaki iki yazının kesişimi küçük alanın %12'sini aşarsa hata."""
    sirali = sorted(olcumler, key=lambda o: o["kare"])
    olaylar: dict[int, dict[Any, dict[str, Any]]] = {}

    for o in sirali:
        kare = int(o["kare"])
        adaylar = [
            y
            for y in o.get("yazilar", [])
            if not y.get("muaf")
            and not y.get("dekor")
            and not y.get("kirpik")
            and float(y.get("op", 1.0)) > 0.5
            and float(y.get("w", 0)) > 0
            and float(y.get("h", 0)) > 0
        ]
        n = len(adaylar)
        dortgenler = [_harf_dortgeni(y) for y in adaylar]
        for i in range(n):
            a = adaylar[i]
            ax1, ay1 = float(a["x"]), float(a["y"])
            ax2, ay2 = ax1 + float(a["w"]), ay1 + float(a["h"])
            for j in range(i + 1, n):
                b = adaylar[j]
                if a.get("blok") == b.get("blok"):
                    continue
                bx1, by1 = float(b["x"]), float(b["y"])
                bx2, by2 = bx1 + float(b["w"]), by1 + float(b["h"])
                if min(ax2, bx2) <= max(ax1, bx1) or min(ay2, by2) <= max(ay1, by1):
                    continue
                kucuk = min(abs(_cokgen_imzali_alan(dortgenler[i])), abs(_cokgen_imzali_alan(dortgenler[j])))
                oran = cokgen_kesisim_alani(dortgenler[i], dortgenler[j]) / max(1e-6, kucuk)
                if oran > BINME_ORAN:
                    anahtar = tuple(sorted((str(a.get("blok", "")), str(b.get("blok", "")))))
                    ux1, uy1 = min(ax1, bx1), min(ay1, by1)
                    ux2, uy2 = max(ax2, bx2), max(ay2, by2)
                    m1 = str(a.get("metin", ""))[:24]
                    m2 = str(b.get("metin", ""))[:24]
                    mevcut = olaylar.setdefault(kare, {}).get(anahtar)
                    if mevcut is None or oran > mevcut["skor"]:
                        olaylar[kare][anahtar] = {
                            "seviye": "hata",
                            "skor": oran,
                            "metin": f"{m1} / {m2}",
                            "aciklama": f"İki yazı %{oran * 100:.0f} oranında üst üste biniyor",
                            "kutu": [ux1, uy1, ux2 - ux1, uy2 - uy1],
                        }

    return _kalici_bulgular(olaylar, [int(o["kare"]) for o in sirali], "binme", fps)


def kural_punto(
    olcumler: list[dict[str, Any]],
    fps: float = FPS,
    son_sahne: tuple[int, int] | None = None,
) -> list[Bulgu]:
    """4) Etkin punto < 26 -> hata, < 34 -> uyarı (son sahne ve muaf yazılar hariç)."""
    sirali = sorted(olcumler, key=lambda o: o["kare"])
    olaylar: dict[int, dict[Any, dict[str, Any]]] = {}

    for o in sirali:
        kare = int(o["kare"])
        if son_sahne is not None and kare >= son_sahne[0]:
            continue
        for y in o.get("yazilar", []):
            if y.get("muaf") or y.get("dekor"):
                continue
            w, h = float(y.get("w", 0)), float(y.get("h", 0))
            if w <= 0 or h <= 0 or float(y.get("op", 1.0)) < 0.05:
                continue
            p = float(y.get("punto", 0.0))
            if p < PUNTO_HATA:
                olaylar.setdefault(kare, {})[y.get("blok", "")] = {
                    "seviye": "hata",
                    "skor": 100.0 + (PUNTO_HATA - p),
                    "metin": str(y.get("metin", "")),
                    "aciklama": f"Etkin punto çok küçük: {p:.1f} px (hata eşiği < {PUNTO_HATA:.0f})",
                    "kutu": [float(y["x"]), float(y["y"]), w, h],
                }
            elif p < PUNTO_UYARI:
                olaylar.setdefault(kare, {})[y.get("blok", "")] = {
                    "seviye": "uyari",
                    "skor": PUNTO_UYARI - p,
                    "metin": str(y.get("metin", "")),
                    "aciklama": f"Etkin punto küçük: {p:.1f} px (uyarı eşiği < {PUNTO_UYARI:.0f})",
                    "kutu": [float(y["x"]), float(y["y"]), w, h],
                }

    return _kalici_bulgular(olaylar, [int(o["kare"]) for o in sirali], "punto", fps, katmanli=True)


def _en_yaygin_arka_renk(bolge: np.ndarray, yazi_rgb: tuple[int, int, int], yakin: float = 36.0) -> tuple[int, int, int]:
    """Bölgedeki yazı rengine yakın olmayan en yaygın rengi bulur."""
    pix = bolge.reshape(-1, 3).astype(np.int32)
    fg = np.array(yazi_rgb, dtype=np.int32)
    uzaklik = np.sqrt(np.sum((pix - fg) ** 2, axis=1))
    arka_pix = pix[uzaklik > yakin]
    secilen = arka_pix if arka_pix.shape[0] >= max(5, int(pix.shape[0] * 0.08)) else pix
    if secilen.shape[0] == 0:
        return yazi_rgb
    kovalar = ((secilen[:, 0] >> 4) << 8) | ((secilen[:, 1] >> 4) << 4) | (secilen[:, 2] >> 4)
    sayim = np.bincount(kovalar, minlength=4096)
    en_sik = int(np.argmax(sayim))
    maske = kovalar == en_sik
    ort = secilen[maske].mean(axis=0)
    return (int(round(ort[0])), int(round(ort[1])), int(round(ort[2])))


def kural_kontrast(
    olcumler: list[dict[str, Any]],
    kareler: dict[int, np.ndarray],
    fps: float = FPS,
) -> list[Bulgu]:
    """5) Karedeki yazı kutusunda yazı rengine yakın olmayan en yaygın renkle WCAG kontrastı < 2.2 -> uyarı."""
    sirali = sorted(olcumler, key=lambda o: o["kare"])
    olaylar: dict[int, dict[Any, dict[str, Any]]] = {}

    for o in sirali:
        kare = int(o["kare"])
        img = kareler.get(kare)
        if img is None or img.size == 0:
            continue

        for y in o.get("yazilar", []):
            if y.get("muaf") or y.get("dekor"):
                continue
            w, h = float(y.get("w", 0)), float(y.get("h", 0))
            if w <= 0 or h <= 0:
                continue
            x, yy = float(y["x"]), float(y["y"])
            bolge = _bolge_kes(img, y)
            oran = _kontrast_olc(bolge, y) if bolge is not None else None
            if oran is None:
                continue
            if oran < KONTRAST_ESIK:
                olaylar.setdefault(kare, {})[y.get("blok", "")] = {
                    "seviye": "uyari",
                    "skor": KONTRAST_ESIK - oran,
                    "metin": str(y.get("metin", "")),
                    "aciklama": f"Düşük kontrast: WCAG {oran:.2f} (eşik {KONTRAST_ESIK:.1f})",
                    "kutu": [x, yy, w, h],
                }

    return _kalici_bulgular(olaylar, [int(o["kare"]) for o in sirali], "kontrast", fps)


_TUVAL_KOSELERI: list[tuple[str, Nokta]] = [
    ("sol-üst", (0.0, 0.0)),
    ("sağ-üst", (float(EN), 0.0)),
    ("sağ-alt", (float(EN), float(BOY))),
    ("sol-alt", (0.0, float(BOY))),
]


def _kose_acik_rengi(
    img: np.ndarray,
    cx: float,
    cy: float,
    bosluk: float,
    ccw_quad: list[Nokta],
) -> tuple[int, int, int]:
    """Açıkta kalan köşe bölgesindeki piksellerin medyan rengini döndürür."""
    ih, iw = img.shape[:2]
    kx, ky = iw / EN, ih / BOY
    yaricap = max(12.0, min(60.0, bosluk * 1.5))
    x1 = max(0, int(math.floor((cx - yaricap) * kx)))
    x2 = min(iw, max(x1 + 1, int(math.ceil((cx + yaricap) * kx))))
    y1 = max(0, int(math.floor((cy - yaricap) * ky)))
    y2 = min(ih, max(y1 + 1, int(math.ceil((cy + yaricap) * ky))))

    secilen: list[np.ndarray] = []
    for py in range(y1, y2):
        ty = (py + 0.5) / ky
        for px in range(x1, x2):
            tx = (px + 0.5) / kx
            if _cokgen_disa_uzaklik(tx, ty, ccw_quad) > 0.5:
                secilen.append(img[py, px])

    if not secilen:
        px = 0 if cx <= 1 else iw - 1
        py = 0 if cy <= 1 else ih - 1
        rgb = img[py, px]
        return (int(rgb[0]), int(rgb[1]), int(rgb[2]))

    med = np.median(np.asarray(secilen, dtype=np.float32), axis=0)
    return (int(round(med[0])), int(round(med[1])), int(round(med[2])))


def _kose_ici_zemin_mi(
    img: np.ndarray, cx: float, cy: float, ccw_quad: list[Nokta], z_rgb: tuple[int, int, int]
) -> bool:
    """Köşeye en yakın, zeminin 6-40 px içindeki şerit çoğunlukla zemin renginde mi?"""
    ih, iw = img.shape[:2]
    kx, ky = iw / EN, ih / BOY
    yon_x, yon_y = (1 if cx < EN / 2 else -1), (1 if cy < BOY / 2 else -1)
    secilen: list[np.ndarray] = []
    for ay in range(2, 122, 6):
        for ax in range(2, 122, 6):
            tx, ty = cx + yon_x * ax, cy + yon_y * ay
            if -40.0 <= _cokgen_disa_uzaklik(tx, ty, ccw_quad) <= -6.0:
                secilen.append(img[min(ih - 1, int(ty * ky)), min(iw - 1, int(tx * kx))])
    if len(secilen) < 5:
        return False
    fark = np.linalg.norm(np.asarray(secilen, dtype=np.float32) - np.asarray(z_rgb, dtype=np.float32), axis=1)
    return float((fark < KOSE_RENK_FARK).mean()) > 0.6


def kural_kose(
    olcumler: list[dict[str, Any]],
    kareler: dict[int, np.ndarray],
    fps: float = FPS,
) -> list[Bulgu]:
    """6) Zemin dörtgeni köşe/kenarı >=6 px açıkta bırakıyor ve renk belirgin farklıysa hata."""
    sirali = sorted(olcumler, key=lambda o: o["kare"])
    olaylar: dict[int, dict[Any, dict[str, Any]]] = {}

    for o in sirali:
        kare = int(o["kare"])
        img = kareler.get(kare)
        if img is None or img.size == 0:
            continue

        for zi, z in enumerate(o.get("zeminler", [])):
            ham_k = z.get("koseler", [])
            if len(ham_k) != 4:
                continue
            z_renk = renk_coz(str(z.get("renk", "")))
            if z_renk is None:
                continue
            z_rgb = (z_renk[0], z_renk[1], z_renk[2])
            quad = _ccw_yap([(float(p[0]), float(p[1])) for p in ham_k])
            clip_var = bool(z.get("clip", False))
            clip_kutu = z.get("clip_kutu")

            en_kotu: dict[str, Any] | None = None
            for kose_ad, (cx, cy) in _TUVAL_KOSELERI:
                bosluk = _cokgen_disa_uzaklik(cx, cy, quad)
                if bosluk < KOSE_BOSLUK_ESIK:
                    continue

                # clip'li zemin: clip bu köşeyi zaten kesiyorsa geç; emin olunamıyorsa uyarı
                seviye = "hata"
                if clip_var:
                    if isinstance(clip_kutu, (list, tuple)) and len(clip_kutu) == 4:
                        ck_x, ck_y, ck_w, ck_h = (float(v) for v in clip_kutu)
                        kose_clipte = (ck_x - 1 <= cx <= ck_x + ck_w + 1) and (ck_y - 1 <= cy <= ck_y + ck_h + 1)
                        if not kose_clipte:
                            continue
                    else:
                        seviye = "uyari"

                acik_rgb = _kose_acik_rengi(img, cx, cy, bosluk, quad)
                fark = math.sqrt(sum((a - b) ** 2 for a, b in zip(acik_rgb, z_rgb)))
                if fark < KOSE_RENK_FARK:
                    continue
                # Clip'in biçimi okunamadıysa kareye bak: köşenin hemen içi zemin rengindeyse
                # zemin oraya kadar görünüyor, yani açıklık gerçektir.
                if seviye == "uyari" and _kose_ici_zemin_mi(img, cx, cy, quad, z_rgb):
                    seviye = "hata"

                kutu_boy = max(90.0, min(200.0, bosluk * 3.0))
                kx = 0.0 if cx < EN * 0.5 else EN - kutu_boy
                ky = 0.0 if cy < BOY * 0.5 else BOY - kutu_boy
                skor = (1000.0 if seviye == "hata" else 0.0) + bosluk
                if en_kotu is None or skor > en_kotu["skor"]:
                    en_kotu = {
                        "seviye": seviye,
                        "skor": skor,
                        "metin": "",
                        "aciklama": (
                            f"Zemin {kose_ad} köşesinde {bosluk:.0f} px boşluk bırakıyor "
                            f"(renk farkı {fark:.0f})"
                            + (" [clip belirsiz]" if seviye == "uyari" else "")
                        ),
                        "kutu": [kx, ky, kutu_boy, kutu_boy],
                    }

            if en_kotu is not None:
                anahtar = str(z.get("blok") or f"zemin-{zi}")
                olaylar.setdefault(kare, {})[anahtar] = en_kotu

    return _kalici_bulgular(olaylar, [int(o["kare"]) for o in sirali], "kose", fps, katmanli=True)


def _tek_renk_mi(img: np.ndarray) -> tuple[bool, float]:
    """Kare neredeyse tek renkse True ve kanal standart sapmasını döndürür."""
    arr = img.astype(np.float32)
    std = float(np.std(arr, axis=(0, 1)).max())
    if std >= 10.0:
        return False, std
    med = np.median(arr.reshape(-1, 3), axis=0)
    farkli_oran = float((np.abs(arr - med).max(axis=2) > 20.0).mean())
    return (farkli_oran < 0.02), std


def kural_bos(
    olcumler: list[dict[str, Any]],
    kareler: dict[int, np.ndarray],
    fps: float = FPS,
) -> list[Bulgu]:
    """7) 0,7 sn'den uzun süre yazısız ve neredeyse tek renk kare -> uyarı."""
    sirali = sorted(olcumler, key=lambda o: o["kare"])
    bulgular: list[Bulgu] = []
    aktif: list[tuple[int, float]] = []

    def _kapat() -> None:
        nonlocal aktif
        if aktif:
            k_bas = aktif[0][0]
            k_son = aktif[-1][0]
            sure = (k_son - k_bas) / fps
            if sure > BOS_SURE_SN:
                en_duz = min(aktif, key=lambda x: x[1])
                bulgular.append({
                    "tur": "bos",
                    "seviye": "uyari",
                    "bas": round(k_bas / fps, 2),
                    "son": round(k_son / fps, 2),
                    "metin": "",
                    "aciklama": f"{sure:.2f} sn boyunca yazısız ve tek renk kare (std {en_duz[1]:.1f})",
                    "kare": int(en_duz[0]),
                    "kutu": [0.0, 0.0, float(EN), float(BOY)],
                })
        aktif = []

    for o in sirali:
        kare = int(o["kare"])
        img = kareler.get(kare)
        yazi_var = any(
            float(y.get("op", 1.0)) >= 0.05 and float(y.get("w", 0)) > 0 and float(y.get("h", 0)) > 0
            for y in o.get("yazilar", [])
        )
        if yazi_var or img is None or img.size == 0:
            _kapat()
            continue
        tek_renk, std = _tek_renk_mi(img)
        if tek_renk:
            aktif.append((kare, std))
        else:
            _kapat()
    _kapat()
    return bulgular


def _kareler_ayni_mi(a: np.ndarray, b: np.ndarray) -> tuple[bool, float]:
    if a.shape != b.shape:
        return False, 255.0
    fark = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2)
    ort = float(fark.mean())
    degisen = float((fark > 16).mean())
    return (ort < 4.5 and degisen < 0.015), ort


def kural_donuk(
    olcumler: list[dict[str, Any]],
    kareler: dict[int, np.ndarray],
    fps: float = FPS,
    son_sahne: tuple[int, int] | None = None,
) -> list[Bulgu]:
    """8) 2,5 sn'den uzun süre ardışık kareler neredeyse aynı (son sahne hariç) -> uyarı."""
    sirali = sorted(olcumler, key=lambda o: o["kare"])
    bulgular: list[Bulgu] = []

    bas_kare: int | None = None
    bas_img: np.ndarray | None = None
    onceki_kare: int | None = None
    onceki_img: np.ndarray | None = None
    en_kucuk_fark = 999.0
    en_durgun_kare: int | None = None

    def _kapat() -> None:
        nonlocal bas_kare, bas_img, onceki_kare, onceki_img, en_kucuk_fark, en_durgun_kare
        if bas_kare is not None and onceki_kare is not None:
            sure = (onceki_kare - bas_kare) / fps
            if sure > DONUK_SURE_SN:
                bulgular.append({
                    "tur": "donuk",
                    "seviye": "uyari",
                    "bas": round(bas_kare / fps, 2),
                    "son": round(onceki_kare / fps, 2),
                    "metin": "",
                    "aciklama": f"{sure:.2f} sn boyunca görüntü neredeyse hiç değişmiyor",
                    "kare": int(en_durgun_kare if en_durgun_kare is not None else (bas_kare + onceki_kare) // 2),
                    "kutu": [0.0, 0.0, float(EN), float(BOY)],
                })
        bas_kare = None
        bas_img = None
        onceki_kare = None
        onceki_img = None
        en_kucuk_fark = 999.0
        en_durgun_kare = None

    for o in sirali:
        kare = int(o["kare"])
        if son_sahne is not None and kare >= son_sahne[0]:
            _kapat()
            continue
        img = kareler.get(kare)
        if img is None or img.size == 0:
            _kapat()
            continue

        if bas_kare is None or bas_img is None or onceki_img is None:
            bas_kare = onceki_kare = kare
            bas_img = onceki_img = img
            en_kucuk_fark = 999.0
            en_durgun_kare = kare
            continue

        ayni_ard, ort_ard = _kareler_ayni_mi(onceki_img, img)
        ayni_bas, _ = _kareler_ayni_mi(bas_img, img)
        if ayni_ard and ayni_bas:
            onceki_kare = kare
            onceki_img = img
            if ort_ard < en_kucuk_fark:
                en_kucuk_fark = ort_ard
                en_durgun_kare = kare
        else:
            _kapat()
            bas_kare = onceki_kare = kare
            bas_img = onceki_img = img
            en_kucuk_fark = 999.0
            en_durgun_kare = kare

    _kapat()
    return bulgular


def _tekrarlari_birlestir(bulgular: list[Bulgu]) -> list[Bulgu]:
    """Aynı yazının aynı anda birden çok katman için verilen bulgusunu teke indirir."""
    cikti: list[Bulgu] = []
    for b in sorted(bulgular, key=lambda b: (b["seviye"] != "hata", b["bas"])):
        es = b["metin"] and any(
            c["tur"] == b["tur"] and c["metin"] == b["metin"] and b["bas"] < c["son"] and c["bas"] < b["son"]
            for c in cikti
        )
        if not es:
            cikti.append(b)
    return cikti


def denetle(
    olcumler: list[dict[str, Any]],
    kareler: dict[int, np.ndarray],
    fps: float = FPS,
    son_sahne: tuple[int, int] | None = None,
) -> list[Bulgu]:
    """8 kuralı uygular ve bulguları hatalar üstte olacak şekilde sıralar."""
    olcumler = olcumleri_hazirla(olcumler, kareler)
    tum: list[Bulgu] = []
    tum.extend(kural_tasma(olcumler, fps=fps))
    tum.extend(kural_ekran(olcumler, fps=fps))
    tum.extend(kural_binme(olcumler, fps=fps))
    tum.extend(kural_punto(olcumler, fps=fps, son_sahne=son_sahne))
    tum.extend(kural_kontrast(olcumler, kareler, fps=fps))
    tum.extend(kural_kose(olcumler, kareler, fps=fps))
    tum.extend(kural_bos(olcumler, kareler, fps=fps))
    tum.extend(kural_donuk(olcumler, kareler, fps=fps, son_sahne=son_sahne))
    tum = _tekrarlari_birlestir(tum)
    tum.sort(key=lambda b: (0 if b["seviye"] == "hata" else 1, b["bas"], b["tur"], b["kare"]))
    return tum


# --- Rapor ve iletişim tablosu (tabela.jpg) ---

def rapor_metni(vid: str, bulgular: list[Bulgu], toplam_kare: int, fps: float = FPS) -> str:
    hatalar = [b for b in bulgular if b["seviye"] == "hata"]
    uyarilar = [b for b in bulgular if b["seviye"] == "uyari"]
    satirlar = [
        f"# Görsel Denetim Raporu: {vid}",
        "",
        f"- Süre: {toplam_kare / fps:.2f} sn ({toplam_kare} kare, {fps:g} fps)",
        f"- Hata: **{len(hatalar)}**, Uyarı: **{len(uyarilar)}**",
        "",
    ]
    if not bulgular:
        satirlar.append("Kusur bulunmadı.")
        return "\n".join(satirlar) + "\n"

    def _bolum(baslik: str, liste: list[Bulgu]) -> None:
        if not liste:
            return
        satirlar.append(f"## {baslik} ({len(liste)})")
        satirlar.append("")
        for b in liste:
            metin_eki = f' — "{b["metin"]}"' if b["metin"] else ""
            satirlar.append(
                f"- **{b['bas']:.2f}–{b['son']:.2f} sn** (`{b['tur']}`, kare {b['kare']}){metin_eki}: {b['aciklama']}"
            )
        satirlar.append("")

    _bolum("Hatalar", hatalar)
    _bolum("Uyarılar", uyarilar)
    return "\n".join(satirlar)


def _yazi_tipi(boyut: int = 14) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    for yol in (
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
    ):
        if Path(yol).is_file():
            try:
                return ImageFont.truetype(yol, boyut)
            except OSError:
                pass
    return ImageFont.load_default()


def tabela_olustur(
    kareler: dict[int, np.ndarray],
    bulgular: list[Bulgu],
    hedef: Path,
    fps: float = FPS,
    toplam_kare: int | None = None,
) -> None:
    """Yarım saniyede bir kareyi ızgara olarak çizer; bulgu kutularını kırmızı/sarı işaretler."""
    if not kareler:
        return
    sirali_k = sorted(kareler.keys())
    son_k = toplam_kare - 1 if toplam_kare is not None else sirali_k[-1]
    adim_k = max(1, int(round(fps * 0.5)))

    secilenler: list[int] = []
    hedef_k = 0
    while hedef_k <= son_k:
        en_yakin = min(sirali_k, key=lambda k: abs(k - hedef_k))
        if not secilenler or secilenler[-1] != en_yakin:
            secilenler.append(en_yakin)
        hedef_k += adim_k

    hucre_w, hucre_h = 162, 288
    etiket_h = 24
    bosluk = 8
    sutun = min(10, max(1, len(secilenler)))
    satir = math.ceil(len(secilenler) / sutun)

    tuval_w = bosluk + sutun * (hucre_w + bosluk)
    tuval_h = bosluk + satir * (hucre_h + etiket_h + bosluk)
    tuval = Image.new("RGB", (tuval_w, tuval_h), (18, 18, 22))
    ciz = ImageDraw.Draw(tuval)
    font = _yazi_tipi(14)

    kx = hucre_w / EN
    ky = hucre_h / BOY
    yarim_pencere = 0.26

    for idx, k in enumerate(secilenler):
        col = idx % sutun
        row = idx // sutun
        ox = bosluk + col * (hucre_w + bosluk)
        oy = bosluk + row * (hucre_h + etiket_h + bosluk)

        im = Image.fromarray(kareler[k], mode="RGB").resize((hucre_w, hucre_h), Image.Resampling.BILINEAR)
        tuval.paste(im, (ox, oy))

        sn = k / fps
        ilgili = [
            b
            for b in bulgular
            if (b["bas"] - yarim_pencere <= sn <= b["son"] + yarim_pencere) or abs(b["kare"] - k) <= adim_k // 2
        ]
        en_kotu_renk: tuple[int, int, int] | None = None
        for b in ilgili:
            renk = (255, 58, 32) if b["seviye"] == "hata" else (233, 255, 67)
            if en_kotu_renk != (255, 58, 32):
                en_kotu_renk = renk
            bx, by, bw, bh = b["kutu"]
            x1 = max(ox + 1, min(ox + hucre_w - 2, int(round(ox + bx * kx))))
            y1 = max(oy + 1, min(oy + hucre_h - 2, int(round(oy + by * ky))))
            x2 = max(x1 + 1, min(ox + hucre_w - 2, int(round(ox + (bx + bw) * kx))))
            y2 = max(y1 + 1, min(oy + hucre_h - 2, int(round(oy + (by + bh) * ky))))
            ciz.rectangle([x1, y1, x2, y2], outline=renk, width=2)

        if en_kotu_renk is not None:
            ciz.rectangle([ox, oy, ox + hucre_w - 1, oy + hucre_h - 1], outline=en_kotu_renk, width=2)

        etiket_renk = en_kotu_renk if en_kotu_renk is not None else (210, 208, 202)
        ciz.text((ox + 4, oy + hucre_h + 4), f"{sn:0.1f}s (#{k})", fill=etiket_renk, font=font)

    hedef.parent.mkdir(parents=True, exist_ok=True)
    tuval.save(hedef, format="JPEG", quality=85)


# --- Paketleme, toplama ve CLI ---

def _videolari_bul() -> list[str]:
    kok = PROJE_KOKU / "src/videolar"
    if not kok.is_dir():
        return []
    return sorted(
        d.name
        for d in kok.iterdir()
        if d.is_dir() and (d / "Video.tsx").is_file() and (d / "esitleme.json").is_file()
    )


def _stderr_ozet(veri: bytes) -> str:
    satirlar = [s for s in veri.decode("utf-8", errors="replace").splitlines() if s.strip()]
    return "\n".join(satirlar[-10:])


def _kareleri_topla(paket: Path, vid: str, kare_kl: Path, adim: int, *ek: str, ilk: int | None = None) -> tuple[dict[str, Any], dict[int, np.ndarray]]:
    aralik = ["0", str(ilk - 1)] if ilk else []
    cmd = ["node", str(TOPLAYICI), str(paket), vid, str(kare_kl), str(adim), *aralik, *ek]
    r = subprocess.run(cmd, cwd=PROJE_KOKU, capture_output=True)
    if r.returncode != 0:
        raise DenetimHata(f"{vid} ölçüm hatası ({r.returncode}):\n{_stderr_ozet(r.stderr or r.stdout)}")

    olcum_yol = kare_kl / "olcum.json"
    if not olcum_yol.is_file():
        raise DenetimHata(f"olcum.json üretilemedi: {olcum_yol}")
    veri = json.loads(olcum_yol.read_text("utf-8"))
    if ilk:
        veri["kare"] = min(ilk, int(veri["kare"]))
    bos = [o["kare"] for o in veri["olcumler"] if not (o["yazilar"] or o["levhalar"] or o["zeminler"])]
    beklenen = len(range(0, int(veri["kare"]), adim))
    if bos or len(veri["olcumler"]) < beklenen:
        raise DenetimHata(f"{vid}: {beklenen} kareden {beklenen - len(veri['olcumler'])} tanesi ölçülemedi, boş ölçülen kareler: {bos[:10]}")

    kareler: dict[int, np.ndarray] = {}
    for p in sorted(kare_kl.glob("kare-*.jpg")):
        m = re.search(r"kare-(\d+)\.jpg$", p.name)
        if not m:
            continue
        k = int(m.group(1))
        with Image.open(p) as im:
            kareler[k] = np.asarray(im.convert("RGB"))
    return veri, kareler


def video_denetle(vid: str, paket: Path, adim: int, cikti_kok: Path, is_kl: Path, ilk: int | None = None) -> list[Bulgu]:
    t0 = time.perf_counter()
    kare_kl = is_kl / f"kareler-{vid}"
    kare_kl.mkdir(parents=True, exist_ok=True)
    try:
        veri, kareler = _kareleri_topla(paket, vid, kare_kl, adim, ilk=ilk)
        fps = float(veri.get("fps", FPS))
        toplam_kare = int(veri.get("kare", 0))
        olcumler = veri.get("olcumler", [])

        son_sahne: tuple[int, int] | None = None
        try:
            _, sahneler = parca.sahneleri_oku(vid)
            if sahneler:
                son_sahne = sahneler[-1]
        except parca.ParcaHata:
            son_sahne = None

        bulgular = denetle(olcumler, kareler, fps=fps, son_sahne=son_sahne)

        hedef_kl = cikti_kok / vid
        hedef_kl.mkdir(parents=True, exist_ok=True)
        hatalar = [b for b in bulgular if b["seviye"] == "hata"]
        uyarilar = [b for b in bulgular if b["seviye"] == "uyari"]

        (hedef_kl / "bulgular.json").write_text(
            json.dumps(
                {
                    "id": vid,
                    "fps": fps,
                    "kare": toplam_kare,
                    "adim": adim,
                    "hata": len(hatalar),
                    "uyari": len(uyarilar),
                    "bulgular": bulgular,
                },
                ensure_ascii=False,
                indent=2,
            ),
            "utf-8",
        )
        (hedef_kl / "rapor.md").write_text(rapor_metni(vid, bulgular, toplam_kare, fps=fps), "utf-8")
        tabela_olustur(kareler, bulgular, hedef_kl / "tabela.jpg", fps=fps, toplam_kare=toplam_kare or None)

        sure = time.perf_counter() - t0
        print(f"{vid}: {len(hatalar)} hata, {len(uyarilar)} uyarı ({sure:.1f} sn)")
        for h in hatalar:
            metin_eki = f' "{h["metin"]}"' if h["metin"] else ""
            print(f"  [HATA] {h['tur']} {h['bas']:.2f}-{h['son']:.2f}s (kare {h['kare']}){metin_eki}: {h['aciklama']}")
        return bulgular
    finally:
        shutil.rmtree(kare_kl, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    ap = argparse.ArgumentParser(description="Render öncesi görsel kusur denetçisi")
    ap.add_argument("hedef", help="Video kimliği veya 'hepsi'")
    ap.add_argument("--adim", type=int, default=5, help="Her N karede bir ölçüm (varsayılan 5)")
    ap.add_argument("--ilk", type=int, default=None, help="Yalnız ilk N kareyi denetle")
    ap.add_argument("--paket", type=Path, default=None, help="Hazır Remotion bundle klasörü")
    ap.add_argument("--cikti", type=Path, default=None, help="Çıktı klasörü (varsayılan cikti/denetim)")
    args = ap.parse_args(argv)

    try:
        parca._tarayici_sayisi()
    except parca.ParcaHata as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1

    adim = max(1, int(args.adim))
    cikti_kok = (args.cikti if args.cikti is not None else PROJE_KOKU / "cikti/denetim").resolve()
    videolar = _videolari_bul() if args.hedef == "hepsi" else [args.hedef]
    if not videolar:
        print("HATA: Denetlenecek video bulunamadı.", file=sys.stderr)
        return 1

    gecici_kl = PROJE_KOKU / ".gecici/denetim-is" / f"is-{os.getpid()}"
    gecici_kl.mkdir(parents=True, exist_ok=True)
    toplam_hata = 0
    try:
        if args.paket is not None:
            paket = args.paket.resolve()
        else:
            try:
                paket = parca.paketi_al()
            except parca.ParcaHata as e:
                raise DenetimHata(str(e)) from e
        if not paket.is_dir():
            raise DenetimHata(f"Paket klasörü bulunamadı: {paket}")
        for vid in videolar:
            bulgular = video_denetle(vid, paket, adim, cikti_kok, gecici_kl, args.ilk)
            toplam_hata += sum(1 for b in bulgular if b["seviye"] == "hata")
        return 1 if toplam_hata > 0 else 0
    except DenetimHata as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(gecici_kl, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
