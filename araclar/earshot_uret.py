"""Earshot ile tarif dosyasından ses efekti varyantları ve katalog üreten CLI aracı."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from typing import Any

import numpy as np

_ARACLAR = Path(__file__).resolve().parent
if str(_ARACLAR) not in sys.path:
    sys.path.insert(0, str(_ARACLAR))

from ses_efekt import gecis_uygula
from ses_ortak import (
    ORNEK_HIZI,
    PROJE_KOKU,
    db_to_lin,
    lin_to_db,
    lufs_olc,
    stereo_yap,
    utf8_konsol,
    wav_oku,
    wav_yaz,
    yeniden_ornekle,
)

TARIF_YOLU = _ARACLAR / "earshot_tarif.json"
CIKTI_DIZINI = PROJE_KOKU / "public" / "ses" / "earshot"
KATALOG_ADI = "katalog.json"
TEPE_SINIR_DB = -1.0


def _sha256_hesapla(yol: Path) -> str:
    """Dosyanın SHA-256 özetini küçük harf onaltılık olarak döndürür."""
    h = hashlib.sha256()
    with yol.open("rb") as f:
        for parca in iter(lambda: f.read(65536), b""):
            h.update(parca)
    return h.hexdigest()


def anlik_lufs(x: np.ndarray, sr: int = ORNEK_HIZI) -> float:
    """400 ms pencerelerin (50 ms adım, sonu kapsayan) en yüksek lufs_olc değerini döndürür."""
    dizi = np.asarray(x, dtype=np.float64)
    if dizi.shape[0] == 0:
        return float("-inf")
    if dizi.ndim == 1:
        dizi = dizi[:, None]

    pencere = max(1, int(round(0.4 * sr)))
    adim = max(1, int(round(0.05 * sr)))
    if dizi.shape[0] < pencere:
        dolgu = np.zeros((pencere - dizi.shape[0], dizi.shape[1]), dtype=np.float64)
        dizi = np.vstack([dizi, dolgu])

    son_bas = dizi.shape[0] - pencere
    baslar = list(range(0, son_bas + 1, adim))
    if baslar[-1] != son_bas:
        baslar.append(son_bas)

    en_yuksek = float("-inf")
    for b in baslar:
        deger = lufs_olc(dizi[b : b + pencere], sr)
        if deger > en_yuksek:
            en_yuksek = deger
    return en_yuksek


def isle(
    x: np.ndarray,
    tarif: dict[str, Any],
    sr: int = ORNEK_HIZI,
) -> tuple[np.ndarray, float, float]:
    """Ham sesi kırpar, yumuşatır, gürlük dengeler; (stereo_dizi, tepeSn, kazancDb) döndürür."""
    y = stereo_yap(x)
    if y.shape[0] == 0:
        raise ValueError("Boş ses dizisi işlenemez.")

    zarf = np.max(np.abs(y), axis=1)
    tepe_idx_ham = int(np.argmax(zarf))
    tepe_genlik = float(zarf[tepe_idx_ham])
    if tepe_genlik <= 0.0:
        raise ValueError("Ses tamamen sessiz, işlenemiyor.")

    asanlar = np.flatnonzero(zarf > tepe_genlik * 0.03)
    ilk_asan = int(asanlar[0]) if asanlar.size > 0 else 0
    baslangic = max(0, ilk_asan - int(round(0.004 * sr)))

    tepe_hizali = tarif.get("hedefTepeSn") is not None
    if tepe_hizali:
        oncesi = int(round(float(tarif["tepeOncesiSn"]) * sr))
        sonrasi = int(round(float(tarif["tepeSonrasiSn"]) * sr))
        kes_bas = max(baslangic, tepe_idx_ham - oncesi)
        kes_son = min(y.shape[0], tepe_idx_ham + sonrasi)
        giris_ms = 60.0 if kes_bas > baslangic else 2.0
    else:
        en_cok = int(round(float(tarif["enCokSn"]) * sr))
        kes_bas = baslangic
        kes_son = min(y.shape[0], baslangic + en_cok)
        giris_ms = 2.0

    kirpik = y[kes_bas:kes_son].copy()
    if kirpik.shape[0] == 0:
        raise ValueError("Kırpma sonrası boş ses oluştu.")

    cikis_ms = 40.0
    if tepe_hizali:
        tepe_yerel = tepe_idx_ham - kes_bas
        kuyruk = kirpik.shape[0] - 1 - tepe_yerel
        giris_ms = min(giris_ms, max(0.0, (tepe_yerel - 0.5) * 1000.0 / sr))
        cikis_ms = min(cikis_ms, max(0.0, (kuyruk - 0.5) * 1000.0 / sr))

    kirpik = gecis_uygula(kirpik, giris_ms=giris_ms, cikis_ms=cikis_ms, sr=sr)

    olculen = anlik_lufs(kirpik, sr)
    if not math.isfinite(olculen):
        raise ValueError("Ses gürlüğü ölçülemedi (çok sessiz).")

    gerekli_db = float(tarif["hedefLufs"]) - olculen
    tepe_db = lin_to_db(float(np.max(np.abs(kirpik))))
    if tepe_db + gerekli_db > TEPE_SINIR_DB:
        uygulanan_db = TEPE_SINIR_DB - tepe_db
        kalan_db = gerekli_db - uygulanan_db
    else:
        uygulanan_db = gerekli_db
        kalan_db = 0.0

    kazanc_db = round(max(0.0, min(6.0, kalan_db)), 2)
    sonuc = kirpik * db_to_lin(uygulanan_db)
    tepe_sn = round(int(np.argmax(np.max(np.abs(sonuc), axis=1))) / sr, 6)
    return sonuc, tepe_sn, kazanc_db


def _varyant_uret(
    ad: str,
    sira: int,
    tohum: int,
    efekt_tarif: dict[str, Any],
    gecici_dizin: str,
) -> dict[str, Any]:
    """Tek bir varyantı Earshot ile üretir ve geçici klasöre 16-bit WAV olarak yazar."""
    os.environ["EARSHOT_HOME"] = str(PROJE_KOKU / ".gecici" / "earshot")
    os.environ["EARSHOT_OFFLINE"] = "1"
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
    os.environ.setdefault("EARSHOT_THREADS", "2")

    try:
        from earshot.make import make
    except ImportError as exc:
        raise RuntimeError(
            "earshot paketi kurulu değil. Üretim için .venv-earshot ortamını kullanın."
        ) from exc

    gecici = Path(gecici_dizin)
    ham_yol = gecici / f"_ham_{ad}_{sira}.wav"
    r = make(sound=efekt_tarif["ses"], out=str(ham_yol), seed=tohum, n=1, events=None)
    takes = r.get("takes") if isinstance(r, dict) else None
    if not takes or not takes[0].get("checks", {}).get("ok"):
        raise RuntimeError(
            f"Earshot doğrulaması başarısız ({ad}-{sira}, ses={efekt_tarif['ses']}, tohum={tohum}): {r}"
        )

    ham_veri, sr = wav_oku(ham_yol)
    if sr != ORNEK_HIZI:
        ham_veri = yeniden_ornekle(ham_veri, sr, ORNEK_HIZI)
        sr = ORNEK_HIZI

    islenmis, tepe_sn, kazanc_db = isle(stereo_yap(ham_veri), efekt_tarif, sr)
    dosya_adi = f"{ad}-{sira}.wav"
    hedef_yol = gecici / dosya_adi
    wav_yaz(hedef_yol, islenmis, sr=sr, bit=16)

    return {
        "ad": ad,
        "sira": sira,
        "dosya": dosya_adi,
        "tohum": tohum,
        "tepeSn": tepe_sn,
        "kazancDb": kazanc_db,
        "sha256": _sha256_hesapla(hedef_yol),
        "sureSn": islenmis.shape[0] / sr,
        "lufs": anlik_lufs(islenmis, sr),
    }


def tarif_oku(tarif_yolu: Path = TARIF_YOLU) -> dict[str, Any]:
    """Tarif JSON dosyasını okur."""
    if not tarif_yolu.is_file():
        raise FileNotFoundError(f"Tarif dosyası bulunamadı: {tarif_yolu}")
    return json.loads(tarif_yolu.read_text(encoding="utf-8"))


def denetle(
    tarif_yolu: Path = TARIF_YOLU,
    cikti_dizini: Path = CIKTI_DIZINI,
) -> list[str]:
    """Katalog ve ses dosyalarını tarif ile karşılaştırır; sorun listesi döndürür."""
    sorunlar: list[str] = []
    try:
        tarif = tarif_oku(tarif_yolu)
    except Exception as exc:
        return [f"Tarif okunamadı: {exc}"]

    katalog_yolu = cikti_dizini / KATALOG_ADI
    if not katalog_yolu.is_file():
        return [f"Katalog dosyası bulunamadı: {katalog_yolu}"]

    try:
        katalog = json.loads(katalog_yolu.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"Katalog JSON okunamadı: {exc}"]

    t_efektler: dict[str, Any] = tarif.get("efektler", {})
    k_efektler: dict[str, Any] = katalog.get("efektler", {})

    for ad in t_efektler:
        if ad not in k_efektler:
            sorunlar.append(f"Katalogda eksik efekt: {ad}")
    for ad in k_efektler:
        if ad not in t_efektler:
            sorunlar.append(f"Tarifte olmayan fazla efekt: {ad}")

    for ad, t_ef in t_efektler.items():
        if ad not in k_efektler:
            continue
        k_ef = k_efektler[ad]
        if k_ef.get("ses") != t_ef.get("ses"):
            sorunlar.append(f"{ad}: ses uyuşmuyor (tarif={t_ef.get('ses')}, katalog={k_ef.get('ses')})")
        if k_ef.get("hedefTepeSn") != t_ef.get("hedefTepeSn"):
            sorunlar.append(
                f"{ad}: hedefTepeSn uyuşmuyor (tarif={t_ef.get('hedefTepeSn')}, katalog={k_ef.get('hedefTepeSn')})"
            )
        k_tohumlar = [v.get("tohum") for v in k_ef.get("varyantlar", [])]
        t_tohumlar = list(t_ef.get("tohumlar", []))
        if k_tohumlar != t_tohumlar:
            sorunlar.append(f"{ad}: tohumlar uyuşmuyor (tarif={t_tohumlar}, katalog={k_tohumlar})")

    for ad, k_ef in k_efektler.items():
        for v in k_ef.get("varyantlar", []):
            dosya = v.get("dosya", "")
            yol = cikti_dizini / dosya
            if not dosya or not yol.is_file():
                sorunlar.append(f"{ad}: eksik dosya: {dosya}")
                continue
            gercek = _sha256_hesapla(yol)
            if gercek != v.get("sha256"):
                sorunlar.append(f"{ad}: sha256 uyuşmuyor: {dosya}")

    return sorunlar


def uret(
    tarif_yolu: Path = TARIF_YOLU,
    cikti_dizini: Path = CIKTI_DIZINI,
    yalniz: list[str] | None = None,
) -> None:
    """Tarifteki seçili (veya tüm) efekt varyantlarını paralel üretip kataloğu günceller."""
    tarif = tarif_oku(tarif_yolu)
    efektler: dict[str, Any] = tarif["efektler"]

    if yalniz is not None:
        bilinmeyen = [ad for ad in yalniz if ad not in efektler]
        if bilinmeyen:
            raise ValueError(f"Tarifte bulunmayan efekt adları: {', '.join(bilinmeyen)}")
        secili = list(dict.fromkeys(yalniz))
    else:
        secili = list(efektler.keys())

    os.environ["OPENBLAS_NUM_THREADS"] = "2"
    os.environ["EARSHOT_THREADS"] = "2"
    os.environ["EARSHOT_HOME"] = str(PROJE_KOKU / ".gecici" / "earshot")
    os.environ["EARSHOT_OFFLINE"] = "1"

    isler: list[tuple[str, int, int, dict[str, Any]]] = []
    for ad in secili:
        for sira, tohum in enumerate(efektler[ad]["tohumlar"], start=1):
            isler.append((ad, sira, int(tohum), efektler[ad]))

    with tempfile.TemporaryDirectory(prefix="earshot_uret_") as gecici_dizin:
        with ProcessPoolExecutor(max_workers=min(8, max(1, (os.cpu_count() or 2) // 2))) as havuz:
            gorevler = [
                havuz.submit(_varyant_uret, ad, sira, tohum, ef_tarif, gecici_dizin)
                for ad, sira, tohum, ef_tarif in isler
            ]
            sonuclar = [g.result() for g in gorevler]

        cikti_dizini.mkdir(parents=True, exist_ok=True)
        gruplu: dict[str, list[dict[str, Any]]] = {ad: [] for ad in secili}
        for s in sonuclar:
            gruplu[s["ad"]].append(s)

        for ad in secili:
            gruplu[ad].sort(key=lambda item: item["sira"])
            yeni_dosyalar: set[str] = set()
            for v in gruplu[ad]:
                shutil.move(str(Path(gecici_dizin) / v["dosya"]), str(cikti_dizini / v["dosya"]))
                yeni_dosyalar.add(v["dosya"])
                print(
                    f"{v['dosya']:18s} süre={v['sureSn']:.3f}s tepe={v['tepeSn']:.3f}s "
                    f"gürlük={v['lufs']:.1f} LUFS kazanç={v['kazancDb']:+.2f} dB"
                )

            kalip = re.compile(rf"^{re.escape(ad)}-\d+\.wav$")
            for eski in cikti_dizini.iterdir():
                if eski.is_file() and kalip.match(eski.name) and eski.name not in yeni_dosyalar:
                    eski.unlink()

        katalog_yolu = cikti_dizini / KATALOG_ADI
        mevcut_efektler: dict[str, Any] = {}
        if yalniz is not None and katalog_yolu.is_file():
            mevcut_efektler = json.loads(katalog_yolu.read_text(encoding="utf-8")).get("efektler", {})

        for ad in secili:
            ef = efektler[ad]
            mevcut_efektler[ad] = {
                "ses": ef["ses"],
                "hedefTepeSn": ef["hedefTepeSn"],
                "varyantlar": [
                    {
                        "dosya": v["dosya"],
                        "tohum": v["tohum"],
                        "tepeSn": v["tepeSn"],
                        "kazancDb": v["kazancDb"],
                        "sha256": v["sha256"],
                    }
                    for v in gruplu[ad]
                ],
            }

        sirali_efektler = {ad: mevcut_efektler[ad] for ad in efektler if ad in mevcut_efektler}
        for ad, deger in mevcut_efektler.items():
            if ad not in sirali_efektler:
                sirali_efektler[ad] = deger

        katalog = {
            "surum": tarif["surum"],
            "commit": tarif["commit"],
            "efektler": sirali_efektler,
        }
        katalog_yolu.write_text(
            json.dumps(katalog, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
        )


def main(argv: list[str] | None = None) -> int:
    """Komut satırı giriş noktası."""
    utf8_konsol()
    ayristirici = argparse.ArgumentParser(
        description="Earshot tarif dosyasından ses efekti varyantları ve katalog üretir."
    )
    ayristirici.add_argument(
        "--yalniz",
        help="Virgülle ayrılmış efekt adları (yalnız bunları yeniler, katalogdaki diğerlerini korur).",
    )
    ayristirici.add_argument(
        "--denetle",
        action="store_true",
        help="Üretim yapmadan katalog, dosya varlığı, SHA-256 ve tarif uyumunu denetler.",
    )
    ayristirici.add_argument("--tarif", type=Path, default=TARIF_YOLU, help=argparse.SUPPRESS)
    ayristirici.add_argument("--cikti", type=Path, default=CIKTI_DIZINI, help=argparse.SUPPRESS)
    args = ayristirici.parse_args(argv)

    try:
        if args.denetle:
            sorunlar = denetle(args.tarif, args.cikti)
            if sorunlar:
                for s in sorunlar:
                    print(f"HATA: {s}", file=sys.stderr)
                return 1
            print("Denetim başarılı: tüm efektler ve dosyalar tutarlı.")
            return 0

        yalniz = [p.strip() for p in args.yalniz.split(",") if p.strip()] if args.yalniz else None
        uret(args.tarif, args.cikti, yalniz=yalniz)
        return 0
    except Exception as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
