"""Efekt zamanlarını yazı hareketlerine ve sahne geçişlerine eşitlemek için öneri aracı.

Kullanım:
  ses_oneri.py <vid>          Önerileri gösterir, dosyalara dokunmaz
  ses_oneri.py <vid> --yaz    Yedek alır, ses.json içindeki ilgili sayıları günceller
  ses_oneri.py <vid> --vurus  Vuruşu az farkla kaçıran "an" satırlarını müziğe oturtmayı da önerir
"""

from __future__ import annotations

import argparse
import copy
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import esitle
import parca
import ses_dinle
import ses_olc
import ses_tasarim
from ses_ortak import PROJE_KOKU as _VARSAYILAN_KOK, utf8_konsol

PROJE_KOKU: Path = _VARSAYILAN_KOK
FPS = 30.0
YAZI_ESIK = 0.034
SAHNE_MIN = 0.067
SAHNE_MAKS = 0.250
GORSEL_MIN = 0.100
GORSEL_MAKS = 0.300
GORSEL_EN_COK = 5


def _sayi_bicimle(deger: float) -> str:
    v = round(float(deger), 3)
    if abs(v) < 1e-9:
        return "0.0"
    s = f"{v:.3f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


def capalari_hazirla(esitleme: dict[str, Any] | None) -> tuple[list[float], list[float]] | None:
    """esitleme.json çapalarını (sahne_zamanlari, video_zamanlari) ikilisine açar."""
    if not esitleme or not esitleme.get("capa"):
        return None
    noktalar = esitle.genislet(esitleme["capa"])
    sahne_t, video_t = zip(*noktalar)
    return list(sahne_t), list(video_t)


def sahne_den_videoya(t: float, capalar: tuple[list[float], list[float]] | None) -> float:
    if capalar is None:
        return float(t)
    return float(np.interp(float(t), capalar[0], capalar[1]))


def videodan_sahneye(t: float, capalar: tuple[list[float], list[float]] | None) -> float:
    if capalar is None:
        return float(t)
    return float(np.interp(float(t), capalar[1], capalar[0]))


def onerileri_bul(
    ham_olaylar: list[dict[str, Any]],
    yazi_eslesmeleri: list[dict[str, Any]],
    sahne_baslari_video: list[float],
    capalar: tuple[list[float], list[float]] | None = None,
    gorsel_zamanlar: np.ndarray | list[float] | None = None,
) -> dict[str, Any]:
    """Önerilen sayısal değişiklikleri ve elle bakılacak satırları hesaplar."""
    degisiklikler: list[dict[str, Any]] = []
    elle_bak: list[str] = []

    # 1) Yazı olayları: kod esastır
    for e in yazi_eslesmeleri:
        sira = e.get("sira")
        tur = str(e.get("tur", ""))
        kod_t = e.get("kod_t")
        plan_t = e.get("plan_t")
        kod_sure = e.get("kod_sure")
        plan_sure = e.get("plan_sure")

        if sira is None or plan_t is None:
            elle_bak.append(f"elle bak: {float(kod_t):.2f} sn {tur} yazısı kodda var, ses.json'da yok")
            continue
        if kod_t is None:
            elle_bak.append(f"elle bak: {float(plan_t):.2f} sn {tur} olayı (#{sira}) ses.json'da var, kodda yok")
            continue

        sira_i = int(sira)
        olay = ham_olaylar[sira_i]
        fark_t = float(plan_t) - float(kod_t)
        if abs(fark_t) > YAZI_ESIK:
            degisiklikler.append({
                "sira": sira_i,
                "alan": "t",
                "eski": float(plan_t),
                "yeni": round(float(kod_t), 3),
                "neden": f"yazi {tur} ({fark_t * 1000.0:+.0f} ms)",
            })

        if kod_sure is not None and plan_sure is not None:
            fark_sure = float(plan_sure) - float(kod_sure)
            if abs(fark_sure) > YAZI_ESIK:
                if "sure" in olay:
                    degisiklikler.append({
                        "sira": sira_i,
                        "alan": "sure",
                        "eski": float(olay["sure"]),
                        "yeni": round(float(kod_sure), 3),
                        "neden": f"yazi {tur} sure ({fark_sure * 1000.0:+.0f} ms)",
                    })
                else:
                    yeni_s = _sayi_bicimle(float(kod_sure))
                    elle_bak.append(
                        f'elle bak: {float(plan_t):.2f} sn {tur} (#{sira_i}) için "sure": {yeni_s} elle eklenmeli'
                    )

    # 2) kesik ve hiza:tepe efektleri -> sahne başı (0. sn hariç)
    sahne_baslari = [float(x) for x in sahne_baslari_video if float(x) > 1e-9]
    gorsel_dizi = (
        np.asarray(gorsel_zamanlar, dtype=np.float64)
        if gorsel_zamanlar is not None and len(gorsel_zamanlar) > 0
        else None
    )
    gorsel_satirlar: list[str] = []

    for sira_i, olay in enumerate(ham_olaylar):
        if "efekt" not in olay:
            continue
        efekt = str(olay["efekt"])
        eski_sahne = float(olay["t"])
        video_t = sahne_den_videoya(eski_sahne, capalar)

        if efekt == "kesik" or olay.get("hiza") == "tepe":
            if not sahne_baslari:
                continue
            yakin_sb = min(sahne_baslari, key=lambda x: abs(video_t - x))
            uzaklik = abs(video_t - yakin_sb)
            if SAHNE_MIN <= uzaklik <= SAHNE_MAKS:
                yeni_sahne = round(videodan_sahneye(yakin_sb, capalar), 3)
                fark_ms = (video_t - yakin_sb) * 1000.0
                degisiklikler.append({
                    "sira": sira_i,
                    "alan": "t",
                    "eski": eski_sahne,
                    "yeni": yeni_sahne,
                    "neden": f"{efekt} sahne başı {yakin_sb:.2f} sn ({fark_ms:+.0f} ms)",
                })
        elif gorsel_dizi is not None:
            # 3) Öbür efektler: yalnız tek görsel olay varsa elle bak
            uzakliklar = np.abs(gorsel_dizi - video_t)
            if bool(np.any(uzakliklar < GORSEL_MIN)):
                continue
            aralik = gorsel_dizi[(uzakliklar >= GORSEL_MIN) & (uzakliklar <= GORSEL_MAKS)]
            if aralik.size == 1:
                fark = float(aralik[0]) - video_t
                yon = "sonra" if fark >= 0.0 else "önce"
                gorsel_satirlar.append(
                    f"elle bak: {eski_sahne:.2f} sn {efekt}, görüntüdeki hareket {abs(fark):.2f} sn {yon}"
                )

    if len(gorsel_satirlar) > GORSEL_EN_COK:
        elle_bak.extend(gorsel_satirlar[:GORSEL_EN_COK])
        elle_bak.append(f"… {len(gorsel_satirlar) - GORSEL_EN_COK} tane daha")
    else:
        elle_bak.extend(gorsel_satirlar)

    return {"degisiklikler": degisiklikler, "elle_bak": elle_bak}


def _bosluk_atla(metin: str, i: int, son: int) -> int:
    while i < son and metin[i] in " \t\r\n":
        i += 1
    return i


def _string_sonu(metin: str, bas: int) -> int:
    n = len(metin)
    i = bas + 1
    while i < n:
        ch = metin[i]
        if ch == "\\":
            i += 2
            continue
        if ch == '"':
            return i + 1
        i += 1
    raise ValueError("JSON içinde kapanmamış metin tırnağı")


def _deger_sonu(metin: str, bas: int) -> int:
    n = len(metin)
    i = _bosluk_atla(metin, bas, n)
    if i >= n:
        raise ValueError("JSON değeri eksik")
    ch = metin[i]
    if ch == '"':
        return _string_sonu(metin, i)
    if ch in "{[":
        derinlik = 1
        i += 1
        while i < n and derinlik > 0:
            c = metin[i]
            if c == '"':
                i = _string_sonu(metin, i)
            elif c in "{[":
                derinlik += 1
                i += 1
            elif c in "}]":
                derinlik -= 1
                i += 1
            else:
                i += 1
        if derinlik != 0:
            raise ValueError("JSON içinde kapanmamış blok")
        return i
    while i < n and metin[i] not in " \t\r\n,]}":
        i += 1
    return i


def _olay_araliklari(metin: str) -> list[tuple[int, int]]:
    n = len(metin)
    i = _bosluk_atla(metin, 0, n)
    if i >= n or metin[i] != "{":
        raise ValueError("ses.json kök nesnesi '{' ile başlamalı")
    i += 1
    while i < n:
        i = _bosluk_atla(metin, i, n)
        if i >= n or metin[i] == "}":
            break
        if metin[i] != '"':
            raise ValueError("ses.json kök anahtarı bekleniyordu")
        k_son = _string_sonu(metin, i)
        anahtar = json.loads(metin[i:k_son])
        i = _bosluk_atla(metin, k_son, n)
        if i >= n or metin[i] != ":":
            raise ValueError("ses.json içinde ':' bekleniyordu")
        i = _bosluk_atla(metin, i + 1, n)
        if anahtar == "olaylar":
            if i >= n or metin[i] != "[":
                raise ValueError("'olaylar' bir dizi olmalı")
            i += 1
            araliklar: list[tuple[int, int]] = []
            while i < n:
                i = _bosluk_atla(metin, i, n)
                if i < n and metin[i] == "]":
                    return araliklar
                el_bas = i
                el_son = _deger_sonu(metin, el_bas)
                araliklar.append((el_bas, el_son))
                i = _bosluk_atla(metin, el_son, n)
                if i < n and metin[i] == ",":
                    i += 1
                elif i < n and metin[i] == "]":
                    return araliklar
                else:
                    raise ValueError("'olaylar' dizisi biçimi bozuk")
            raise ValueError("'olaylar' dizisi kapanmamış")
        i = _deger_sonu(metin, i)
        i = _bosluk_atla(metin, i, n)
        if i < n and metin[i] == ",":
            i += 1
    raise ValueError("ses.json içinde 'olaylar' dizisi bulunamadı")


def _nesne_alan_araligi(metin: str, obj_bas: int, obj_son: int, hedef_alan: str) -> tuple[int, int]:
    if metin[obj_bas] != "{":
        raise ValueError("Olay öğesi nesne olmalı")
    i = obj_bas + 1
    while i < obj_son:
        i = _bosluk_atla(metin, i, obj_son)
        if i >= obj_son or metin[i] == "}":
            break
        if metin[i] != '"':
            raise ValueError("Olay nesnesinde anahtar bekleniyordu")
        k_son = _string_sonu(metin, i)
        anahtar = json.loads(metin[i:k_son])
        i = _bosluk_atla(metin, k_son, obj_son)
        if i >= obj_son or metin[i] != ":":
            raise ValueError("Olay nesnesinde ':' bekleniyordu")
        v_bas = _bosluk_atla(metin, i + 1, obj_son)
        v_son = _deger_sonu(metin, v_bas)
        if anahtar == hedef_alan:
            return v_bas, v_son
        i = _bosluk_atla(metin, v_son, obj_son)
        if i < obj_son and metin[i] == ",":
            i += 1
    raise ValueError(f"Olayda '{hedef_alan}' alanı bulunamadı")


def metinde_degistir(metin: str, degisiklikler: list[dict[str, Any]]) -> str:
    """ses.json metninde yalnız hedef olayların t/sure sayılarını değiştirir."""
    if not degisiklikler:
        return metin

    eski_veri = json.loads(metin)
    araliklar = _olay_araliklari(metin)
    duzenlemeler: list[tuple[int, int, str, int, str, float]] = []
    gorulen: set[tuple[int, str]] = set()

    for d in degisiklikler:
        sira = int(d["sira"])
        alan = str(d["alan"])
        if alan not in ("t", "sure"):
            raise ValueError(f"Desteklenmeyen alan: {alan}")
        if sira < 0 or sira >= len(araliklar):
            raise ValueError(f"Geçersiz olay sırası: {sira}")
        anahtar = (sira, alan)
        if anahtar in gorulen:
            raise ValueError(f"Aynı alan birden fazla kez değiştirilemez: #{sira}.{alan}")
        gorulen.add(anahtar)

        obj_bas, obj_son = araliklar[sira]
        v_bas, v_son = _nesne_alan_araligi(metin, obj_bas, obj_son, alan)
        yeni_str = _sayi_bicimle(float(d["yeni"]))
        duzenlemeler.append((v_bas, v_son, yeni_str, sira, alan, float(yeni_str)))

    duzenlemeler.sort(key=lambda x: x[0], reverse=True)
    yeni_metin = metin
    for v_bas, v_son, yeni_str, _, _, _ in duzenlemeler:
        yeni_metin = yeni_metin[:v_bas] + yeni_str + yeni_metin[v_son:]

    yeni_veri = json.loads(yeni_metin)
    beklenen = copy.deepcopy(eski_veri)
    for _, _, _, sira, alan, yeni_val in duzenlemeler:
        beklenen["olaylar"][sira][alan] = yeni_val
    if yeni_veri != beklenen:
        raise ValueError("Doğrulama hatası: yalnız hedef sayılar değişmedi")

    return yeni_metin


def _sahneleri_al(vid: str) -> list[float]:
    eski_kok = parca.PROJE_KOKU
    parca.PROJE_KOKU = PROJE_KOKU
    try:
        _, sahneler = parca.sahneleri_oku(vid)
    finally:
        parca.PROJE_KOKU = eski_kok
    return [bas / FPS for bas, _ in sahneler]


def _atomik_yaz(hedef: Path, veri: bytes) -> None:
    fd, gecici_ad = tempfile.mkstemp(prefix=".ses_oneri_", suffix=".tmp", dir=str(hedef.parent))
    gecici_yol = Path(gecici_ad)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(veri)
        os.replace(gecici_yol, hedef)
    except Exception:
        gecici_yol.unlink(missing_ok=True)
        raise


def _vurus_onerileri(
    vid: str,
    ham_veri: dict[str, Any],
    esitleme: dict[str, Any] | None,
    capalar: tuple[list[float], list[float]] | None,
    sahne_baslari: list[float],
) -> tuple[list[dict[str, Any]], str | None]:
    """"an" satırlarını vuruşa oturtacak değişiklikler ve varsa açıklama satırı."""
    sure = float(ham_veri["sureSn"])
    video_sure = float((esitleme or {}).get("sureSn", sure))
    eski_kok = ses_dinle.PROJE_KOKU
    ses_dinle.PROJE_KOKU = PROJE_KOKU
    try:
        muzik = ses_dinle.muzik_vuruslari(vid, float(ham_veri["bpm"]), video_sure)
        sozcukler = [float(k["b"]) for k in ses_dinle._kelimeler(vid)]
    finally:
        ses_dinle.PROJE_KOKU = eski_kok
    if not muzik["belirgin"]:
        return [], "Müzikte belirgin ve sabit vuruş bulunamadı; vuruş önerisi yok."
    olaylar = list(ham_veri.get("olaylar", []))
    return ses_dinle.an_vurus_onerileri(olaylar, muzik["vuruslar"], capalar, sure, sahne_baslari, sozcukler), None


def _siradaki_komutlar(vid: str, an_degisti: bool = False) -> list[str]:
    kayit_var = any((PROJE_KOKU / "seslendirme" / f"{vid}{uz}").is_file() for uz in esitle.GIRDI_UZANTILARI)
    wav_var = (PROJE_KOKU / "seslendirme" / f"{vid}.wav").is_file()
    komutlar: list[str] = []
    if kayit_var:
        komutlar.append(f".venv\\Scripts\\python -X utf8 araclar\\esitle.py {vid}")
    if kayit_var or wav_var:
        komutlar.append(f"npm run ses -- {vid} --ses seslendirme/{vid}.wav")
    else:
        komutlar.append(f"npm run ses -- {vid}")
    # An görüntüyü de oynatır; yalnız sesi değiştirmek yetmez
    komutlar.append(f"npm run parca -- {'degisen' if an_degisti else 'ses'} {vid}")
    return komutlar


def _arguman_ayristir(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ses_oneri.py",
        description="Efekt zamanlarını yazı hareketlerine ve sahne geçişlerine eşitlemek için öneri verir.",
    )
    parser.add_argument("vid", help="Video kimliği (src/videolar/<vid>)")
    parser.add_argument("--yaz", action="store_true", help="Önerilen sayıları ses.json içine yazar.")
    parser.add_argument("--vurus", action="store_true", help="Vuruşu az farkla kaçıran anları müziğin vuruşuna oturtur.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    args = _arguman_ayristir(sys.argv[1:] if argv is None else argv)
    vid = str(args.vid)

    if args.yaz and vid in ses_tasarim.ESKI_VIDEOLAR:
        print("HATA: İlk 10 video değiştirilmez", file=sys.stderr)
        return 1

    try:
        klasor = PROJE_KOKU / "src" / "videolar" / vid
        ses_yol = klasor / "ses.json"
        if not ses_yol.is_file():
            raise FileNotFoundError(f"ses.json bulunamadı: {ses_yol}")

        ham_bayt = ses_yol.read_bytes()
        ham_metin = ham_bayt.decode("utf-8")
        ham_veri = json.loads(ham_metin)
        ham_olaylar = list(ham_veri.get("olaylar", []))

        es_yol = klasor / "esitleme.json"
        esitleme = json.loads(es_yol.read_text("utf-8")) if es_yol.is_file() else None
        capalar = capalari_hazirla(esitleme)

        yazi_bilgi = ses_olc.yazi_anlari(klasor)
        yazi_eslesmeleri = ses_olc.yazi_eslestir(yazi_bilgi["yazilar"], ham_olaylar)
        sahne_baslari = _sahneleri_al(vid)

        mp4_yol = PROJE_KOKU / "cikti" / f"{vid}.mp4"
        gorsel_zamanlar = None
        if mp4_yol.is_file():
            kareler = ses_olc.kareleri_oku(mp4_yol)
            gorsel_zamanlar = ses_olc.gorsel_olaylar(kareler)

        sonuc = onerileri_bul(ham_olaylar, yazi_eslesmeleri, sahne_baslari, capalar, gorsel_zamanlar)
        degisiklikler = sonuc["degisiklikler"]
        elle_bak = list(sonuc["elle_bak"])
        vurus_degisiklikleri: list[dict[str, Any]] = []
        if args.vurus:
            vurus_degisiklikleri, aciklama = _vurus_onerileri(vid, ham_veri, esitleme, capalar, sahne_baslari)
            degisiklikler = degisiklikler + vurus_degisiklikleri
            if aciklama:
                elle_bak.append(aciklama)
        if int(yazi_bilgi.get("okunamayan", 0)) > 0:
            elle_bak.append(
                f"elle bak: Video.tsx içinde {int(yazi_bilgi['okunamayan'])} HareketliYazi zamanı okunamadı"
            )

        for d in degisiklikler:
            eski_s = _sayi_bicimle(d["eski"])
            yeni_s = _sayi_bicimle(d["yeni"])
            print(f"  olay #{d['sira']} {d['alan']}: {eski_s} -> {yeni_s} ({d['neden']})")
        for satir in elle_bak:
            print(f"  {satir}")

        if not degisiklikler:
            print("Önerilecek değişiklik yok.")
            return 0

        if not args.yaz:
            if vid in ses_tasarim.ESKI_VIDEOLAR:
                print("Yalnız bilgi: ilk 10 video değiştirilmez.")
            else:
                print(f"Yazmak için: npm run ses-oneri -- {vid}{' --vurus' if args.vurus else ''} --yaz")
            return 0

        yeni_metin = metinde_degistir(ham_metin, degisiklikler)
        yeni_bayt = yeni_metin.encode("utf-8")

        yedek_klasor = PROJE_KOKU / ".gecici" / "ses-oneri"
        yedek_klasor.mkdir(parents=True, exist_ok=True)
        damga = datetime.now().strftime("%Y%m%d-%H%M%S")
        yedek_yol = yedek_klasor / f"{vid}-{damga}.json"
        yedek_yol.write_bytes(ham_bayt)

        _atomik_yaz(ses_yol, yeni_bayt)
        print(f"Güncellendi: {ses_yol} ({len(degisiklikler)} değişiklik)")
        print(f"Yedek: {yedek_yol}")
        print("Sıradaki komutlar:")
        for komut in _siradaki_komutlar(vid, bool(vurus_degisiklikleri)):
            print(f"  {komut}")
        return 0
    except Exception as hata:
        mesaj = " ".join(str(hata).splitlines()).strip()
        print(f"HATA: {mesaj}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
