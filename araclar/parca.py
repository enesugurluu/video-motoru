"""Kısa video motoru için kayıpsız parça render ve birleştirme aracı.

Komutlar:
  parca.py liste <id>                     Sahne ve anahtar kare aralıklarını listeler
  parca.py sahne <id> <no...>             Seçili sahneleri (1'den başlar) yeniler
  parca.py aralik <id> <bas-son>          Video saniye aralığını yeniler (ör. 26.5-34.2)
  parca.py degisen <id> [--yalniz-bak]    Değişen kareleri bulup yalnız onları yeniler
  parca.py altyazi <id>                   altyazi/<id>.txt içindeki değişiklikleri videoya işler
  parca.py iz <id>                        Mevcut MP4'ü doğrulayıp izini kaydeder
  parca.py ses <id>                       Görüntüye dokunmadan sesi wav ile değiştirir
  parca.py tam <id>                       Videoyu baştan üretir, sesi ve izi kaydeder
  parca.py kanca <id> [kanca...]          Yalnız açılışı değişen kopyalar üretir (cikti/kanca/)
Ortak: --hedef <mp4>
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import wave
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import altyazi
import arsiv
from esitle import genislet
from ses_ortak import PROJE_KOKU, utf8_konsol

FPS = 30
TARAYICI = 4
SEKME = 2
# Ölçüm (monopoly): aynı kod en çok 13, bir saniye kaymış kare en az 117, siyah kare en az 235.
ICERIK_ESIK = 25.0
KUTU = 12
FF = PROJE_KOKU / "node_modules/@remotion/compositor-win32-x64-msvc"
CLI = PROJE_KOKU / "node_modules/@remotion/cli/remotion-cli.js"
SIFIR_BSF = "setts=pts=PTS-STARTPTS:dts=DTS-STARTPTS"
PNG_IMZA = b"\x89PNG\r\n\x1a\n"
_AKIS_ALANLARI = ("codec_name", "profile", "level", "pix_fmt", "width", "height", "color_space", "extradata_hash")


class ParcaHata(Exception):
    """Parça render veya doğrulama hatası."""


def _stderr_ozet(veri: bytes) -> str:
    satirlar = [s for s in veri.decode("utf-8", errors="replace").splitlines() if s.strip()]
    return "\n".join(satirlar[-8:])


def _ff(*args: object, exe: str = "ffmpeg.exe", log: str = "warning") -> bytes:
    cmd = [str(FF / exe)]
    if exe == "ffmpeg.exe":
        cmd.append("-y")
    cmd += ["-v", log, *(str(a) for a in args)]
    r = subprocess.run(cmd, cwd=FF, capture_output=True)
    if r.returncode != 0:
        raise ParcaHata(f"{exe} hata ({r.returncode}):\n{_stderr_ozet(r.stderr)}")
    return r.stdout


def _dosya_md5(yol: Path) -> str:
    h = hashlib.md5()
    with yol.open("rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def ifade_coz(metin: str, adlar: dict[str, float] | None = None) -> float:
    """Yalnız sayı, ad, + - * / ve tekli eksi içeren aritmetik ifadeyi çözer."""
    try:
        agac = ast.parse(metin.strip(), mode="eval")
    except SyntaxError as e:
        raise ParcaHata(f"Geçersiz ifade: {metin}") from e

    def _yuru(n: ast.AST) -> float:
        if isinstance(n, ast.Expression):
            return _yuru(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value)
        if isinstance(n, ast.Name):
            if adlar and n.id in adlar:
                return float(adlar[n.id])
            raise ParcaHata(f"Bilinmeyen ad: {n.id}")
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -_yuru(n.operand)
        if isinstance(n, ast.BinOp):
            sol, sag = _yuru(n.left), _yuru(n.right)
            if isinstance(n.op, ast.Add):
                return sol + sag
            if isinstance(n.op, ast.Sub):
                return sol - sag
            if isinstance(n.op, ast.Mult):
                return sol * sag
            if isinstance(n.op, ast.Div):
                if sag == 0:
                    raise ParcaHata(f"Sıfıra bölme: {metin}")
                return sol / sag
        raise ParcaHata(f"Güvensiz veya desteklenmeyen ifade: {metin}")

    return _yuru(agac)


def sabitleri_oku(klasor: Path) -> dict[str, float]:
    """Video klasöründeki .tsx dosyalarından sayısal const sabitlerini çözer."""
    vid_yol = klasor / "Video.tsx"
    ham_sabit: dict[str, str] = {}
    dosyalar = sorted(p for p in klasor.glob("*.tsx") if p.name != "Video.tsx")
    if vid_yol.is_file():
        dosyalar.append(vid_yol)
    for p in dosyalar:
        for m in re.finditer(r"^(?:export\s+)?const\s+([A-Za-z_]\w*)(?:\s*:\s*number)?\s*=\s*([^;\n]+);", p.read_text("utf-8"), re.M):
            ham_sabit[m.group(1)] = m.group(2).strip()

    sabitler: dict[str, float] = {}
    for _ in range(len(ham_sabit) + 1):
        ilerledi = False
        for ad, ifd in ham_sabit.items():
            if ad in sabitler:
                continue
            try:
                sabitler[ad] = ifade_coz(ifd, sabitler)
                ilerledi = True
            except ParcaHata:
                pass
        if not ilerledi:
            break
    return sabitler


def sahneleri_oku(vid: str) -> tuple[int, list[tuple[int, int]]]:
    """Video toplam karesini ve her sahnenin [bas, son_haric) video kare aralığını döndürür."""
    klasor = PROJE_KOKU / "src/videolar" / vid
    es_yol = klasor / "esitleme.json"
    vid_yol = klasor / "Video.tsx"
    if not es_yol.is_file() or not vid_yol.is_file():
        raise ParcaHata(f"Video dosyaları bulunamadı: {klasor}")

    es = json.loads(es_yol.read_text("utf-8"))
    toplam = math.floor(float(es["sureSn"]) * FPS + 0.5)
    sahne_t, video_t = zip(*genislet(es["capa"]))
    sabitler = sabitleri_oku(klasor)

    kod = re.sub(r"/\*.*?\*/", "", vid_yol.read_text("utf-8"), flags=re.S)
    kod = re.sub(r"//.*", "", kod)
    f = np.arange(toplam, dtype=np.float64)
    sahne_karesi = np.interp(f / FPS, video_t, sahne_t) * FPS

    sonuc: list[tuple[int, int]] = []
    for m in re.finditer(r"<Sahne\b([^>]+)>", kod):
        oz = m.group(1)
        mb = re.search(r"\bbas=\{([^}]+)\}", oz)
        ms = re.search(r"\bson=\{([^}]+)\}", oz)
        if not mb or not ms:
            raise ParcaHata(f"Sahne bas/son eksik: {oz.strip()}")
        bk = math.floor(ifade_coz(mb.group(1), sabitler) * FPS + 0.5)
        sk = math.floor(ifade_coz(ms.group(1), sabitler) * FPS + 0.5)
        idx = np.flatnonzero((sahne_karesi >= bk - 1e-6) & (sahne_karesi < sk - 1e-6))
        if idx.size == 0:
            raise ParcaHata(f"Sahne kare eşleşmedi ({vid}): [{bk}, {sk})")
        sonuc.append((int(idx[0]), int(idx[-1]) + 1))
    if not sonuc:
        raise ParcaHata(f"Video.tsx içinde <Sahne> bulunamadı: {vid}")
    return toplam, sonuc


def aralik_genislet(araliklar: list[tuple[int, int]], anahtarlar: list[int], toplam: int) -> list[tuple[int, int]]:
    """[a, b_haric) aralıklarını anahtar karelere genişletir, çakışan/bitişikleri birleştirir."""
    sirali_k = sorted(set(anahtarlar))
    genis: list[tuple[int, int]] = []
    for a, b in araliklar:
        a = max(0, min(a, toplam))
        b = max(0, min(b, toplam))
        if a >= b:
            continue
        k_bas = max((k for k in sirali_k if k <= a), default=0)
        k_son = min((k for k in sirali_k if k >= b), default=toplam)
        genis.append((k_bas, k_son))
    if not genis:
        return []
    genis.sort()
    birlesik: list[tuple[int, int]] = [genis[0]]
    for a, b in genis[1:]:
        if a <= birlesik[-1][1]:
            birlesik[-1] = (birlesik[-1][0], max(birlesik[-1][1], b))
        else:
            birlesik.append((a, b))
    return birlesik


def _probe(mp4: Path) -> tuple[dict, list[dict], list[dict]]:
    out = _ff(
        "-show_data_hash", "md5",
        "-show_entries",
        "stream=codec_type,codec_name,profile,level,pix_fmt,width,height,color_space,extradata_hash"
        ":packet=codec_type,pts_time,flags,data_hash",
        "-of", "json", mp4.resolve(),
        exe="ffprobe.exe", log="error",
    )
    veri = json.loads(out)
    v_akis = next((s for s in veri.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v_akis:
        raise ParcaHata(f"Video akışı bulunamadı: {mp4}")
    v_pkt = [p for p in veri.get("packets", []) if p.get("codec_type") == "video"]
    a_pkt = [p for p in veri.get("packets", []) if p.get("codec_type") == "audio"]
    return v_akis, v_pkt, a_pkt


def _anahtar_kareler(v_pkt: list[dict]) -> list[int]:
    return sorted({round(float(p["pts_time"]) * FPS) for p in v_pkt if "K" in p.get("flags", "")})


def _yay(x: np.ndarray, islem: np.ufunc) -> np.ndarray:
    """Her pikselde 5x5 komşuluğun en büyüğü ya da en küçüğü."""
    for eksen in (0, 1):
        y = np.moveaxis(x, eksen, 0).copy()
        for _ in range(2):  # iki kez ±1 = ±2 piksel
            z = y.copy()
            islem(z[1:], y[:-1], out=z[1:])
            islem(z[:-1], y[1:], out=z[:-1])
            y = z
        x = np.moveaxis(y, 0, eksen)
    return x


def icerik_farki(x: np.ndarray, y: np.ndarray) -> float:
    """İki RGB karenin en farklı kutusu. Küçük boy render kenarları 1-2 piksel kaydırır; bu kadarı hoş görülür."""
    en = np.zeros(x.shape[:2], np.uint8)
    for p, q in ((x, y), (y, x)):
        ust, alt = _yay(q, np.maximum), _yay(q, np.minimum)
        disi = np.maximum(p - np.minimum(p, ust), alt - np.minimum(alt, p))
        en = np.maximum(en, disi.max(2))
    h, w = (n // KUTU for n in en.shape)
    return float(en[: h * KUTU, : w * KUTU].reshape(h, KUTU, w, KUTU).mean((1, 3)).max())


def _kare_farki(govde: bytes, iz: Path) -> float:
    with Image.open(io.BytesIO(PNG_IMZA + govde)) as im1, Image.open(iz) as im2:
        b = im2.convert("RGB")
        if b.size != im1.size:
            b = b.resize(im1.size)
        return icerik_farki(np.asarray(im1.convert("RGB")), np.asarray(b))


def _coz_ve_denetle(mp4: Path, referans: dict[int, Path] | None = None) -> tuple[list[str], list[tuple[int, float]]]:
    cmd = [
        str(FF / "ffmpeg.exe"), "-v", "error", "-i", str(mp4.resolve()),
        "-map", "0:v", "-fps_mode", "passthrough", "-vf", "scale=270:480:flags=area",
        "-c:v", "png", "-compression_level", "1", "-pred", "none", "-f", "image2pipe", "-",
    ]
    r = subprocess.run(cmd, cwd=FF, capture_output=True)
    if r.returncode != 0 or r.stderr.strip():
        raise ParcaHata(f"Çözme hatası ({mp4.name}):\n{_stderr_ozet(r.stderr)}")
    parcalar = r.stdout.split(PNG_IMZA)[1:]
    md5ler = [hashlib.md5(g).hexdigest() for g in parcalar]
    sira = [i for i in (referans or {}) if i < len(parcalar)]
    with ThreadPoolExecutor(8) as havuz:
        farklar = list(zip(sira, havuz.map(lambda i: _kare_farki(parcalar[i], referans[i]), sira)))  # type: ignore[index]
    return md5ler, farklar


def _zaman_denetle(v_pkt: list[dict], toplam: int) -> None:
    if len(v_pkt) != toplam:
        raise ParcaHata(f"Yeni MP4 kare sayısı yanlış: {len(v_pkt)} != {toplam}")
    for i, pv in enumerate(sorted(float(p["pts_time"]) * FPS for p in v_pkt)):
        if abs(pv - i) > 0.05:
            raise ParcaHata(f"Yeni MP4 PTS bozuk (kare {i}: {pv:.3f})")


def _icerik_hatasi(farklar: list[tuple[int, float]], neden: str) -> None:
    hatali = [x for x in farklar if x[1] > ICERIK_ESIK]
    if hatali:
        ozet = ", ".join(f"{i / FPS:.2f}s ({f:.1f})" for i, f in hatali[:8])
        raise ParcaHata(f"{neden} ({len(hatali)} kare, eşik {ICERIK_ESIK}): {ozet}")


def _ses_ekle(goruntu: Path, vid: str, yeni: Path) -> list[dict]:
    """public/ses/miks/<id>.wav'ı görüntüye bağlar; süreyi ve zaman damgalarını denetler, video paketlerini döndürür."""
    wav = PROJE_KOKU / "public/ses/miks" / f"{vid}.wav"
    if not wav.is_file():
        raise ParcaHata(f"Ses dosyası bulunamadı: {wav}")
    toplam = len(_probe(goruntu)[1])
    with wave.open(str(wav)) as w:
        ses_sn = w.getnframes() / w.getframerate()
    if abs(ses_sn - toplam / FPS) > 0.15:
        raise ParcaHata(f"Ses süresi görüntüye uymuyor: ses {ses_sn:.2f} sn, görüntü {toplam / FPS:.2f} sn")
    _ff("-i", goruntu.resolve(), "-i", wav, "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "libfdk_aac", "-b:a", "320k", "-movflags", "+faststart", yeni.resolve())
    _, v, a = _probe(yeni)
    _zaman_denetle(v, toplam)
    if not a:
        raise ParcaHata("Yeni MP4'te ses yok")
    return v


def _kes(ana: Path, a: int, b: int, cikti: Path) -> None:
    args: list[object] = []
    if a > 0:
        args += ["-ss", f"{(a + 0.5) / FPS:.6f}"]
    args += ["-i", ana.resolve(), "-map", "0:v", "-c", "copy", "-bsf:v", SIFIR_BSF, "-frames:v", b - a, cikti.resolve()]
    _ff(*args)


def _yerine_koy(kaynak: Path, hedef: Path) -> None:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_name(f".{hedef.stem}.{os.getpid()}.tmp.mp4")
    shutil.copy2(kaynak, gecici)
    # Oynatıcı ya da düzenleme sayfası dosyayı o an okuyor olabilir: 10 saniye dene.
    for deneme in range(40):
        try:
            os.replace(gecici, hedef)
            return
        except PermissionError:
            time.sleep(0.25)
    gecici.unlink(missing_ok=True)
    raise ParcaHata(f"{hedef.name} başka bir programda açık; kapatıp yeniden deneyin (eski video değişmedi)")


def _takas(hedef: Path, yeni: Path) -> None:
    if hedef.is_file():
        yedek_kl = hedef.parent / ".yedek"
        yedek_kl.mkdir(parents=True, exist_ok=True)
        damga = datetime.now().strftime("%Y%m%d-%H%M%S")
        yedek = yedek_kl / f"{hedef.stem}-{damga}.mp4"
        sayac = 1
        while yedek.exists():
            yedek = yedek_kl / f"{hedef.stem}-{damga}-{sayac}.mp4"
            sayac += 1
        shutil.copy2(hedef, yedek)
        desen = re.compile(rf"^{re.escape(hedef.stem)}-\d{{8}}-\d{{6}}(?:-\d+)?\.mp4$")
        yedekler = sorted((p for p in yedek_kl.iterdir() if p.is_file() and desen.match(p.name)),
                          key=lambda p: (p.stat().st_mtime_ns, p.stem), reverse=True)
        for eski in yedekler[3:]:
            eski.unlink(missing_ok=True)
    _yerine_koy(yeni, hedef)


def yamala(hedef: Path, parcalar: list[tuple[int, int, Path, list[Path]]], is_klasoru: Path) -> None:
    """Parçaları hedef MP4'e birleştirir, 5 aşamalı denetimden geçirir ve atomik takas yapar."""
    if not hedef.is_file():
        raise ParcaHata(f"Hedef MP4 bulunamadı: {hedef}")
    if not parcalar:
        raise ParcaHata("Yamalanacak parça yok")
    is_klasoru.mkdir(parents=True, exist_ok=True)

    eski_akis, eski_v, eski_a = _probe(hedef)
    toplam = len(eski_v)
    anahtarlar = set(_anahtar_kareler(eski_v))
    sirali = sorted(parcalar, key=lambda x: x[0])

    # 1. Parça denetimi
    onceki = 0
    referanslar: dict[int, Path] = {}
    parca_ici: set[int] = set()
    for a, b, p_mp4, izler in sirali:
        if not (0 <= a < b <= toplam) or a < onceki:
            raise ParcaHata(f"Geçersiz veya çakışan aralık: [{a}, {b})")
        if a not in anahtarlar or (b != toplam and b not in anahtarlar):
            raise ParcaHata(f"Aralık anahtar kare sınırında değil: [{a}, {b})")
        if len(izler) != b - a:
            raise ParcaHata(f"İz kare sayısı uyuşmuyor [{a}, {b}): {len(izler)} != {b - a}")
        p_akis, p_v, _ = _probe(p_mp4)
        if len(p_v) != b - a:
            raise ParcaHata(f"Parça [{a}, {b}) kare sayısı yanlış: {len(p_v)} != {b - a}")
        if not p_v or "K" not in p_v[0].get("flags", ""):
            raise ParcaHata(f"Parça [{a}, {b}) anahtar kare ile başlamıyor")
        if not p_akis.get("extradata_hash"):
            raise ParcaHata(f"Parça [{a}, {b}) extradata_hash eksik")
        for alan in _AKIS_ALANLARI:
            if p_akis.get(alan) != eski_akis.get(alan):
                raise ParcaHata(f"Parça [{a}, {b}) {alan} uyuşmuyor: {p_akis.get(alan)} != {eski_akis.get(alan)}")
        for j, iz_p in enumerate(izler):
            referanslar[a + j] = iz_p
        parca_ici.update(range(a, b))
        onceki = b

    # Kes ve birleştir
    parca_yollari: list[Path] = []
    imlec, no = 0, 0
    for a, b, p_mp4, _ in sirali:
        if imlec < a:
            kesik = is_klasoru / f"kes_{no}.mp4"
            _kes(hedef, imlec, a, kesik)
            parca_yollari.append(kesik)
            no += 1
        parca_yollari.append(p_mp4.resolve())
        imlec = b
    if imlec < toplam:
        kesik = is_klasoru / f"kes_{no}.mp4"
        _kes(hedef, imlec, toplam, kesik)
        parca_yollari.append(kesik)

    liste = is_klasoru / "liste.txt"
    liste.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parca_yollari), "utf-8")
    yeni = is_klasoru / "yeni.mp4"
    _ff("-f", "concat", "-safe", "0", "-i", liste.resolve(), "-i", hedef.resolve(),
        "-map", "0:v", "-map", "1:a", "-c", "copy", "-movflags", "+faststart", yeni.resolve())

    # 2 & 3. Paket, PTS, ses ve parça dışı hash denetimi
    _, yeni_v, yeni_a = _probe(yeni)
    _zaman_denetle(yeni_v, toplam)
    if [(p.get("pts_time"), p.get("data_hash")) for p in eski_a] != [(p.get("pts_time"), p.get("data_hash")) for p in yeni_a]:
        raise ParcaHata("Ses paketleri eskisiyle birebir aynı değil")
    for i in range(toplam):
        # Birleştirme anahtar karelere SPS/PPS başlığı ekler; onları aşağıdaki çözme denetimi karşılaştırır.
        if i in parca_ici or "K" in eski_v[i].get("flags", ""):
            continue
        if yeni_v[i].get("data_hash") != eski_v[i].get("data_hash"):
            raise ParcaHata(f"Parça dışı video paketi değişmiş (paket {i})")

    # 4 & 5. Paralel çözme + içerik denetimi
    with ThreadPoolExecutor(max_workers=2) as havuz:
        f_eski = havuz.submit(_coz_ve_denetle, hedef, None)
        f_yeni = havuz.submit(_coz_ve_denetle, yeni, referanslar)
        eski_md5, _ = f_eski.result()
        yeni_md5, farklar = f_yeni.result()

    if len(eski_md5) != toplam or len(yeni_md5) != toplam:
        raise ParcaHata(f"Çözülen kare sayısı yanlış: eski={len(eski_md5)}, yeni={len(yeni_md5)}, beklenen={toplam}")
    for i in range(toplam):
        if i not in parca_ici and yeni_md5[i] != eski_md5[i]:
            raise ParcaHata(f"Parça dışı çözülmüş kare değişmiş (kare {i}, {i / FPS:.2f} sn)")
    _icerik_hatasi(farklar, "İçerik uyuşmuyor")

    _takas(hedef, yeni)


def _iz_yolu(hedef: Path) -> Path:
    return hedef.parent / ".iz" / f"{hedef.stem}.zip"


def _iz_durum(hedef: Path, toplam: int) -> tuple[list[bytes] | None, str]:
    """Kayıtlı küçük kareleri (JPEG) ve izin durumunu döndürür."""
    yol = _iz_yolu(hedef)
    if not yol.is_file():
        return None, "yok"
    try:
        with zipfile.ZipFile(yol) as z:
            bilgi = json.loads(z.read("bilgi.json"))
            if bilgi["kare"] != toplam or bilgi["mp4_md5"] != _dosya_md5(hedef):
                return None, "bayat"
            return [z.read(f"{i:05d}.jpeg") for i in range(toplam)], "geçerli"
    except (zipfile.BadZipFile, KeyError, ValueError, OSError):
        return None, "bozuk"


def _iz_yaz(hedef: Path, kareler: list[bytes]) -> None:
    yol = _iz_yolu(hedef)
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(f".{os.getpid()}.tmp")
    with zipfile.ZipFile(gecici, "w") as z:
        z.writestr("bilgi.json", json.dumps({"kare": len(kareler), "mp4_md5": _dosya_md5(hedef)}))
        for i, k in enumerate(kareler):
            z.writestr(f"{i:05d}.jpeg", k)
    os.replace(gecici, yol)


def kare_degisti(eski: bytes, yeni: bytes) -> bool:
    """Chrome aynı kodda bile tek tük pikseli birkaç ton oynatabilir (ölçülen en çok 9); bu değişiklik sayılmaz."""
    if eski == yeni:
        return False
    x, y = (np.asarray(Image.open(io.BytesIO(k)).convert("RGB"), dtype=np.int16) for k in (eski, yeni))
    if x.shape != y.shape:
        return True
    fark = np.abs(x - y).max(2)
    return bool(fark.max() > 24 or (fark > 4).sum() > 400)


def _gomulu_yolu(hedef: Path) -> Path:
    return hedef.parent / ".iz" / f"{hedef.stem}.altyazi.json"


def _gomulu_oku(hedef: Path) -> dict | None:
    """Videoya en son gömülen altyazı; kayıt yoksa videoda altyazı yoktur."""
    yol = _gomulu_yolu(hedef)
    return json.loads(yol.read_text("utf-8")) if yol.is_file() else None


def _gomulu_yaz(hedef: Path, veri: dict) -> None:
    yol = _gomulu_yolu(hedef)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False), "utf-8")


def _altyazi_farki(hedef: Path, veri: dict, toplam: int) -> list[tuple[int, int]]:
    """Altyazısı değişen kareler (bir kare payla)."""
    return [(max(0, math.floor(b * FPS) - 1), min(toplam, math.ceil(s * FPS) + 1)) for b, s in altyazi.fark(_gomulu_oku(hedef), veri)]


def _tarayici_sayisi() -> int:
    ham = os.environ.get("VIDEO_TARAYICI", "").strip()
    if not ham:
        return TARAYICI
    if ham not in ("1", "2", "3", "4"):
        raise ParcaHata(f"VIDEO_TARAYICI 1 ile 4 arasında olmalı: {ham!r}")
    return int(ham)


def _bolumler(a: int, b: int, tarayici: int | None = None) -> list[tuple[int, int]]:
    t = _tarayici_sayisi() if tarayici is None else tarayici
    n = max(1, min(t, (b - a) // 60))
    return [(a + (b - a) * i // n, a + (b - a) * (i + 1) // n) for i in range(n)]


def _bos_portlar(n: int) -> list[int]:
    soketler: list[socket.socket] = []
    try:
        for _ in range(n):
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            soketler.append(s)
            s.bind(("127.0.0.1", 0))
        return [int(s.getsockname()[1]) for s in soketler]
    finally:
        for s in soketler:
            s.close()


def _bos_port() -> int:
    return _bos_portlar(1)[0]


def _remotion(*args: object) -> None:
    cmd = ["node", str(CLI), *(str(a) for a in args)]
    r = subprocess.run(cmd, cwd=PROJE_KOKU, capture_output=True)
    if r.returncode != 0:
        raise ParcaHata(f"Remotion hata ({r.returncode}):\n{_stderr_ozet(r.stderr or r.stdout)}")


def _kaynak_ozeti(kok: Path) -> str:
    """Pakete giren kaynak ve public (ses hariç) dosyalarının SHA-256 özetini hesaplar."""
    src_kl = kok / "src"
    if not src_kl.is_dir():
        raise ParcaHata(f"Kaynak klasörü bulunamadı: {src_kl}")

    def _hata(err: OSError) -> None:
        raise err

    dosyalar: list[tuple[str, Path]] = []
    for dal, altlar, adlar in os.walk(src_kl, followlinks=True, onerror=_hata):
        altlar.sort()
        dal_p = Path(dal)
        for ad in sorted(adlar):
            yol = dal_p / ad
            dosyalar.append((yol.relative_to(kok).as_posix(), yol))

    pub_kl = kok / "public"
    if pub_kl.is_dir():
        for dal, altlar, adlar in os.walk(pub_kl, followlinks=True, onerror=_hata):
            dal_p = Path(dal)
            if dal_p == pub_kl and "ses" in altlar:
                altlar.remove("ses")
            altlar.sort()
            for ad in sorted(adlar):
                yol = dal_p / ad
                dosyalar.append((yol.relative_to(kok).as_posix(), yol))

    for ad in ("remotion.config.ts", "tsconfig.json", "package.json", "package-lock.json"):
        yol = kok / ad
        if yol.is_file():
            dosyalar.append((ad, yol))

    dosyalar.sort(key=lambda x: x[0])
    h = hashlib.sha256()
    for goreli, yol in dosyalar:
        veri = yol.read_bytes()
        h.update(goreli.encode("utf-8"))
        h.update(b"\0")
        h.update(str(len(veri)).encode("ascii"))
        h.update(b"\0")
        h.update(veri)
    return h.hexdigest()


def _eski_paketleri_temizle(onbellek: Path, haric: Path) -> None:
    sinir = time.time() - 86400
    try:
        ogeler = list(onbellek.iterdir())
    except OSError:
        return
    for oge in ogeler:
        if oge == haric or not oge.is_dir():
            continue
        try:
            if oge.stat().st_mtime >= sinir:
                continue
            if oge.name.startswith((".sil-", ".yeni-")):
                shutil.rmtree(oge, ignore_errors=True)
            else:
                sil_yol = onbellek / f".sil-{os.getpid()}-{oge.name}"
                os.rename(oge, sil_yol)
                shutil.rmtree(sil_yol, ignore_errors=True)
        except OSError:
            continue


def paketi_al(kok: Path | None = None) -> Path:
    """Kaynak özetine göre Remotion paketini önbellekten döndürür; yoksa üretir."""
    kok_p = (PROJE_KOKU if kok is None else Path(kok)).resolve()
    onbellek = kok_p / ".gecici/paket"
    try:
        ozet = _kaynak_ozeti(kok_p)
        for deneme in range(2):
            hedef = onbellek / ozet[:16]
            if hedef.is_dir():
                try:
                    os.utime(hedef, None)
                except OSError:
                    pass
                else:
                    if (hedef / "index.html").is_file():
                        return hedef

            onbellek.mkdir(parents=True, exist_ok=True)
            gecici = Path(tempfile.mkdtemp(prefix=".yeni-", dir=onbellek))
            try:
                pub_k = gecici / "public"
                pub_k.mkdir(parents=True, exist_ok=True)
                pub_kaynak = kok_p / "public"
                if pub_kaynak.is_dir():
                    for oge in pub_kaynak.iterdir():
                        if oge.name == "ses":
                            continue
                        h_oge = pub_k / oge.name
                        if oge.is_dir():
                            shutil.copytree(oge, h_oge)
                        else:
                            shutil.copy2(oge, h_oge)
                paket = gecici / "paket"
                _remotion("bundle", f"--out-dir={paket}", f"--public-dir={pub_k}", "--log=error")
                son_ozet = _kaynak_ozeti(kok_p)
                if son_ozet != ozet:
                    if deneme == 0:
                        ozet = son_ozet
                        continue
                    raise ParcaHata("Paketleme sırasında kaynak dosyalar değişti")
                try:
                    os.rename(paket, hedef)
                except OSError:
                    if not hedef.exists():
                        raise
                    if (hedef / "index.html").is_file():
                        try:
                            os.utime(hedef, None)
                        except OSError:
                            pass
                    else:
                        sil_yol = onbellek / f".sil-{os.getpid()}-{hedef.name}"
                        if sil_yol.exists():
                            shutil.rmtree(sil_yol, ignore_errors=True)
                        os.rename(hedef, sil_yol)
                        shutil.rmtree(sil_yol, ignore_errors=True)
                        try:
                            os.rename(paket, hedef)
                        except OSError:
                            if not (hedef / "index.html").is_file():
                                raise
            finally:
                shutil.rmtree(gecici, ignore_errors=True)

            _eski_paketleri_temizle(onbellek, hedef)
            return hedef
    except OSError as e:
        raise ParcaHata(f"Paket önbelleği hatası: {e}") from e
    raise ParcaHata("Paket üretilemedi")


def _parca_render(paket: Path, vid: str, cikti: Path, a: int, b: int) -> None:
    bolumler = _bolumler(a, b)
    portlar = _bos_portlar(len(bolumler))
    yollar = [cikti] if len(bolumler) == 1 else [cikti.parent / f"{cikti.stem}_b{i}.mp4" for i in range(len(bolumler))]

    def _ciz(ba: int, bb: int, port: int, yol: Path) -> None:
        _remotion(
            "render", paket, vid, yol, f"--frames={ba}-{bb - 1}", "--muted",
            '--props={"sesli":false}', "--gop=60", f"--concurrency={SEKME}", f"--port={port}", "--log=error",
        )

    with ThreadPoolExecutor(len(bolumler)) as havuz:
        futlar = [havuz.submit(_ciz, ba, bb, port, yol) for (ba, bb), port, yol in zip(bolumler, portlar, yollar)]
        for f in futlar:
            f.result()

    if len(bolumler) == 1:
        return

    ilk_akis: dict | None = None
    for (ba, bb), yol in zip(bolumler, yollar):
        akis, v_pkt, _ = _probe(yol)
        if len(v_pkt) != bb - ba:
            raise ParcaHata(f"Bölüm [{ba}, {bb}) kare sayısı yanlış: {len(v_pkt)} != {bb - ba}")
        if not v_pkt or "K" not in v_pkt[0].get("flags", ""):
            raise ParcaHata(f"Bölüm [{ba}, {bb}) anahtar kare ile başlamıyor")
        if not akis.get("extradata_hash"):
            raise ParcaHata(f"Bölüm [{ba}, {bb}) extradata_hash eksik")
        if ilk_akis is None:
            ilk_akis = akis
        else:
            for alan in _AKIS_ALANLARI:
                if akis.get(alan) != ilk_akis.get(alan):
                    raise ParcaHata(f"Bölüm [{ba}, {bb}) {alan} uyuşmuyor: {akis.get(alan)} != {ilk_akis.get(alan)}")

    liste = cikti.parent / f"{cikti.stem}_liste.txt"
    liste.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in yollar), "utf-8")
    _ff("-f", "concat", "-safe", "0", "-i", liste.resolve(), "-map", "0:v", "-c", "copy", cikti.resolve())
    _zaman_denetle(_probe(cikti)[1], b - a)


def _iz_render(paket: Path, vid: str, klasor: Path, a: int, b: int) -> list[Path]:
    bolumler = _bolumler(a, b)
    portlar = _bos_portlar(len(bolumler))
    alt_klasorler = [klasor / f"b{i}" for i in range(len(bolumler))]
    for alt_kl in alt_klasorler:
        alt_kl.mkdir(parents=True, exist_ok=True)

    def _ciz(ba: int, bb: int, port: int, alt_kl: Path) -> None:
        _remotion(
            "render", paket, vid, alt_kl, "--sequence", "--image-format=jpeg", "--scale=0.25",
            f"--frames={ba}-{bb - 1}", '--props={"sesli":false}', f"--concurrency={SEKME}",
            f"--port={port}", "--log=error",
        )

    with ThreadPoolExecutor(len(bolumler)) as havuz:
        futlar = [
            havuz.submit(_ciz, ba, bb, port, alt_kl)
            for (ba, bb), port, alt_kl in zip(bolumler, portlar, alt_klasorler)
        ]
        for f in futlar:
            f.result()

    eslesen: list[tuple[int, Path]] = []
    for alt_kl in alt_klasorler:
        for p in alt_kl.iterdir():
            if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg"):
                sayilar = re.findall(r"\d+", p.stem)
                if not sayilar:
                    raise ParcaHata(f"İz dosyasında kare numarası yok: {p.name}")
                eslesen.append((int(sayilar[-1]), p))
    eslesen.sort(key=lambda x: x[0])
    if [n for n, _ in eslesen] != list(range(a, b)):
        raise ParcaHata(f"İz kareleri eksik/uyuşmuyor: beklenen {a}..{b - 1}, gelen {len(eslesen)}")
    return [p for _, p in eslesen]


def _gorsel_denetim(paket: Path, vid: str, *ek: str) -> bool:
    """Render öncesi görsel denetim; render'ı durdurmaz, hata bulursa True döner."""
    r = subprocess.run([sys.executable, "-X", "utf8", str(PROJE_KOKU / "araclar/gorsel_denetle.py"), vid, "--paket", str(paket), *ek],
                       cwd=PROJE_KOKU, capture_output=True, encoding="utf-8", errors="replace")
    print((r.stdout + r.stderr).strip())
    return r.returncode != 0


def _an_hatirlat(vid: str) -> None:
    """ses.json içinde an varsa görüntünün de güncellenmesi gerektiğini hatırlatır."""
    yol = PROJE_KOKU / "src/videolar" / vid / "ses.json"
    if not yol.is_file():
        return
    try:
        veri = json.loads(yol.read_text("utf-8"))
    except (OSError, ValueError):
        return
    olaylar = veri.get("olaylar") if isinstance(veri, dict) else None
    if any(isinstance(o, dict) and "an" in o for o in olaylar or []):
        print(f"Anlar görüntüyü de değiştirir. An ekleyip çıkardıysan: npm run parca -- degisen {vid}")


def _ses_olcumu(vid: str, hedef: Path) -> None:
    """Üretilen MP4 üzerinde ses ölçümünü çalıştırır; hata olsa da çıkış kodunu değiştirmez."""
    betik = PROJE_KOKU / "araclar/ses_olc.py"
    if not betik.is_file():
        return
    try:
        r = subprocess.run(
            [sys.executable, "-X", "utf8", str(betik), vid, "--mp4", str(hedef.resolve())],
            cwd=PROJE_KOKU,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as e:
        print(f"UYARI: Ses ölçümü çalıştırılamadı ({e}); video yine de hazır.")
        return
    if r.returncode == 0:
        out = r.stdout.strip()
        if out:
            print(out)
        return
    cikti = (r.stdout + r.stderr).strip()
    if cikti:
        print(cikti)
    print("UYARI: Ses ölçümü sorun buldu; video yine de hazır.")


def _hedef_dogrula(hedef: Path, toplam: int) -> list[int]:
    if not hedef.is_file():
        raise ParcaHata(f"Hedef MP4 bulunamadı: {hedef}")
    _, v_pkt, _ = _probe(hedef)
    if len(v_pkt) != toplam:
        raise ParcaHata("süre değişti, tam gerekir")
    return _anahtar_kareler(v_pkt)


def _aralik_coz(metin: str, toplam: int) -> tuple[int, int]:
    p = metin.split("-")
    if len(p) != 2:
        raise ParcaHata(f"Geçersiz aralık (ör. 26-34): {metin}")
    try:
        bas_sn, son_sn = float(p[0]), float(p[1])
    except ValueError as e:
        raise ParcaHata(f"Geçersiz sayı: {metin}") from e
    if bas_sn < 0 or son_sn <= bas_sn:
        raise ParcaHata(f"Geçersiz aralık: {metin}")
    a = max(0, min(toplam - 1, math.floor(bas_sn * FPS)))
    b = max(a + 1, min(toplam, math.ceil(son_sn * FPS)))
    return a, b


def _guncelle(vid: str, hedef: Path, araliklar: list[tuple[int, int]], toplam: int, anahtarlar: list[int], is_kl: Path) -> None:
    veri = altyazi.kur(vid)
    araliklar = araliklar + _altyazi_farki(hedef, veri, toplam)
    if not araliklar:
        print("Değişiklik yok.")
        return
    genis = aralik_genislet(araliklar, anahtarlar, toplam)
    iz_veri, iz_hal = _iz_durum(hedef, toplam)
    paket = paketi_al()
    parcalar: list[tuple[int, int, Path, list[Path]]] = []
    for i, (a, b) in enumerate(genis):
        p_mp4 = is_kl / f"parca_{i}.mp4"
        _parca_render(paket, vid, p_mp4, a, b)
        jpegs = _iz_render(paket, vid, is_kl / f"iz_{i}", a, b)
        parcalar.append((a, b, p_mp4, jpegs))
    yamala(hedef, parcalar, is_kl)
    _gomulu_yaz(hedef, veri)
    if iz_veri is not None:
        iz_liste = list(iz_veri)
        for a, b, _, jpegs in parcalar:
            iz_liste[a:b] = [p.read_bytes() for p in jpegs]
        _iz_yaz(hedef, iz_liste)
    else:
        print(f"Uyarı: iz {iz_hal}, kaydedilmedi.")
    ozet = ", ".join(f"[{a},{b})" for a, b in genis)
    print(f"Güncellendi ({sum(b - a for a, b in genis)}/{toplam} kare): {ozet}")


def kancalari_oku(vid: str) -> list[str]:
    """src/videolar/<id>/kancalar.tsx içindeki KANCALAR tablosunun adları, dosyadaki sırayla."""
    yol = PROJE_KOKU / "src/videolar" / vid / "kancalar.tsx"
    if not yol.is_file():
        raise ParcaHata(f"Kanca dosyası yok: {yol} (örnek: src/videolar/ornek/kancalar.tsx)")
    tablo = re.search(r"^export const KANCALAR\b[^=]*=\s*\{\n(.*?)^\};", yol.read_text("utf-8"), re.S | re.M)
    adlar = re.findall(r"^ {2}['\"]?([\w-]+)['\"]?\s*:", tablo.group(1), re.M) if tablo else []
    if not adlar:
        raise ParcaHata(f"{yol.name} içinde KANCALAR tablosu okunamadı")
    if kotu := [a for a in adlar if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", a)]:
        raise ParcaHata(f"Kanca adında yalnız küçük İngilizce harf, rakam ve tire olabilir: {kotu[0]}")
    return adlar


def _kanca_sesi(vid: str, kanca: str) -> str | None:
    """Kancanın kendi efektleri varsa miksini üretip adını döndürür."""
    import ses_tasarim

    if kanca not in ses_tasarim.kanca_olaylari(vid):
        return None
    ad = f"{vid}--{kanca}"
    cmd = [sys.executable, "-X", "utf8", str(PROJE_KOKU / "araclar/ses_tasarim.py"), vid, "--kanca", kanca,
           "--cikti", str(PROJE_KOKU / "public/ses/miks" / f"{ad}.wav")]
    soz = PROJE_KOKU / "seslendirme" / f"{vid}.wav"
    if soz.is_file():
        cmd += ["--ses", str(soz)]
    r = subprocess.run(cmd, cwd=PROJE_KOKU, capture_output=True)
    if r.returncode != 0:
        raise ParcaHata(f"Kanca sesi üretilemedi ({kanca}):\n{_stderr_ozet(r.stderr or r.stdout)}")
    return ad


def _kanca_tablosu(vid: str, hedef: Path, adlar: list[str], son: int, is_kl: Path) -> Path:
    """Asıl açılış ve üretilmiş bütün kancalar alt alta, aynı anlar yan yana."""
    import storyboard

    kl = PROJE_KOKU / "cikti/kanca"
    anlar = [round(i * max(0, son - 12) / 5) for i in range(6)]  # sondaki geçiş karşılaştırmaya yaramaz
    yollar, yazilar = [], []
    for ad, mp4 in [("asıl", hedef), *((k, kl / f"{vid}--{k}.mp4") for k in adlar)]:
        if not mp4.is_file():
            continue
        kareler = is_kl / f"tablo-{len(yollar)}"
        kareler.mkdir()
        _ff("-i", mp4.resolve(), "-map", "0:v", "-frames:v", son, "-vf", "scale=270:480:flags=area", "-start_number", 0, (kareler / "%05d.png").resolve())
        yollar += [kareler / f"{i:05d}.png" for i in anlar]
        yazilar += [(f"{ad}  {i / FPS:.1f} sn", "", "") for i in anlar]
    storyboard._tablo(yollar, yazilar, kl / f"{vid}.jpg", sutun=6, en=250)
    return kl / f"{vid}.jpg"


def _kancalari_uret(vid: str, hedef: Path, secili: list[str], is_kl: Path) -> None:
    """Bitmiş videonun kopyasında yalnız ilk sahneyi değiştirir. Asıl video ve izi değişmez."""
    adlar = kancalari_oku(vid)
    if yok := [k for k in secili if k not in adlar]:
        raise ParcaHata(f"Kanca yok: {yok[0]}. Olanlar: {', '.join(adlar)}")
    toplam, sahneler = sahneleri_oku(vid)
    anahtarlar = _hedef_dogrula(hedef, toplam)
    altyazi.kur(vid)
    a, b = aralik_genislet([sahneler[0]], anahtarlar, toplam)[0]
    if a != 0:
        raise ParcaHata("İlk sahne videonun başında değil")
    paket = paketi_al()
    for k in secili or adlar:
        ad = f"{vid}--{k}"
        kl = is_kl / k
        kl.mkdir()
        kopya = kl / "kopya.mp4"
        shutil.copy2(hedef, kopya)
        _parca_render(paket, ad, kl / "parca.mp4", 0, b)
        iz = _iz_render(paket, ad, kl / "iz", 0, b)
        yamala(kopya, [(0, b, kl / "parca.mp4", iz)], kl / "is")
        ses = _kanca_sesi(vid, k)
        if ses:
            _ses_ekle(kopya, ses, kl / "sesli.mp4")
            kopya = kl / "sesli.mp4"
        son = PROJE_KOKU / "cikti/kanca" / f"{ad}.mp4"
        _yerine_koy(kopya, son)
        print(f"{son.relative_to(PROJE_KOKU)}: {b / FPS:.1f} sn yeniden çizildi, {'efektleri kendine ait' if ses else 'ses asıl videonunki'}")
        _gorsel_denetim(paket, ad, "--ilk", str(b))
    print(f"Karşılaştırma: {_kanca_tablosu(vid, hedef, adlar, sahneler[0][1], is_kl).relative_to(PROJE_KOKU)}")


def main(argv: list[str] | None = None) -> int:
    utf8_konsol()
    t0 = time.perf_counter()
    ortak = argparse.ArgumentParser(add_help=False)
    ortak.add_argument("--hedef", type=Path, default=argparse.SUPPRESS)
    ap = argparse.ArgumentParser(description="Kısa video motoru parça render aracı")
    ap.add_argument("--hedef", type=Path, default=None)
    alt = ap.add_subparsers(dest="komut", required=True)
    for k in ("liste", "altyazi", "iz", "ses"):
        alt.add_parser(k, parents=[ortak]).add_argument("id")
    p_t = alt.add_parser("tam", parents=[ortak])
    p_t.add_argument("id")
    p_t.add_argument("--arsiv-yoksay", action="store_true",
                     help="arşiv görseli lisans/kayıt hatası olsa da render et")
    p_s = alt.add_parser("sahne", parents=[ortak])
    p_s.add_argument("id")
    p_s.add_argument("nolar", nargs="+", type=int)
    p_a = alt.add_parser("aralik", parents=[ortak])
    p_a.add_argument("id")
    p_a.add_argument("aralik")
    p_k = alt.add_parser("kanca", parents=[ortak])
    p_k.add_argument("id")
    p_k.add_argument("kancalar", nargs="*")
    p_d = alt.add_parser("degisen", parents=[ortak])
    p_d.add_argument("id")
    p_d.add_argument("--yalniz-bak", action="store_true")
    args = ap.parse_args(argv)

    vid: str = args.id
    hedef = (args.hedef or (PROJE_KOKU / "cikti" / f"{vid}.mp4")).resolve()
    is_kl: Path | None = None
    try:
        if args.komut == "liste":
            toplam, sahneler = sahneleri_oku(vid)
            anahtarlar = _anahtar_kareler(_probe(hedef)[1]) if hedef.is_file() else [0]
            print(f"{vid}: {toplam} kare ({toplam / FPS:.2f} sn), {len(sahneler)} sahne")
            for i, (a, b) in enumerate(sahneler, 1):
                ka, kb = aralik_genislet([(a, b)], anahtarlar, toplam)[0]
                print(f"  {i:2d}. {a / FPS:5.2f}-{b / FPS:5.2f}s  kare [{a:4d},{b:4d})  render [{ka:4d},{kb:4d}) ({kb - ka})")
            print(f"Süre: {time.perf_counter() - t0:.1f} sn")
            return 0

        if args.komut != "ses":
            _tarayici_sayisi()

        is_kl = PROJE_KOKU / ".gecici/parca-is" / f"{vid}-{os.getpid()}"
        is_kl.mkdir(parents=True, exist_ok=True)

        if args.komut == "sahne":
            toplam, sahneler = sahneleri_oku(vid)
            anahtarlar = _hedef_dogrula(hedef, toplam)
            secili: list[tuple[int, int]] = []
            for no in args.nolar:
                if not (1 <= no <= len(sahneler)):
                    raise ParcaHata(f"Geçersiz sahne no: {no} (1..{len(sahneler)})")
                secili.append(sahneler[no - 1])
            _guncelle(vid, hedef, secili, toplam, anahtarlar, is_kl)
        elif args.komut == "altyazi":
            toplam, _ = sahneleri_oku(vid)
            _guncelle(vid, hedef, [], toplam, _hedef_dogrula(hedef, toplam), is_kl)
        elif args.komut == "aralik":
            toplam, _ = sahneleri_oku(vid)
            anahtarlar = _hedef_dogrula(hedef, toplam)
            _guncelle(vid, hedef, [_aralik_coz(args.aralik, toplam)], toplam, anahtarlar, is_kl)
        elif args.komut == "degisen":
            toplam, _ = sahneleri_oku(vid)
            anahtarlar = _hedef_dogrula(hedef, toplam)
            iz_veri, iz_hal = _iz_durum(hedef, toplam)
            if iz_veri is None:
                raise ParcaHata(f"İz {iz_hal}; önce 'parca.py iz {vid}' veya 'parca.py tam {vid}' çalıştırın.")
            veri = altyazi.kur(vid)
            paket = paketi_al()
            jpegs = _iz_render(paket, vid, is_kl / "iz_tum", 0, toplam)
            yeni_iz = [p.read_bytes() for p in jpegs]
            farkli = [i for i in range(toplam) if kare_degisti(iz_veri[i], yeni_iz[i])]
            if not farkli:
                print("Değişiklik yok.")
            else:
                gruplar: list[tuple[int, int]] = []
                bas = son = farkli[0]
                for k in farkli[1:]:
                    if k == son + 1:
                        son = k
                    else:
                        gruplar.append((bas, son + 1))
                        bas = son = k
                gruplar.append((bas, son + 1))
                genis = aralik_genislet(gruplar, anahtarlar, toplam)
                ozet = ", ".join(f"[{a},{b})" for a, b in genis)
                print(f"Değişen: {len(farkli)} kare -> render {ozet}")
                if not args.yalniz_bak:
                    parcalar: list[tuple[int, int, Path, list[Path]]] = []
                    for i, (a, b) in enumerate(genis):
                        p_mp4 = is_kl / f"parca_{i}.mp4"
                        _parca_render(paket, vid, p_mp4, a, b)
                        parcalar.append((a, b, p_mp4, jpegs[a:b]))
                    yamala(hedef, parcalar, is_kl)
                    _gomulu_yaz(hedef, veri)
                    _iz_yaz(hedef, yeni_iz)
        elif args.komut == "kanca":
            _kancalari_uret(vid, hedef, args.kancalar, is_kl)
        elif args.komut == "iz":
            toplam, _ = sahneleri_oku(vid)
            _hedef_dogrula(hedef, toplam)
            veri = altyazi.kur(vid)
            paket = paketi_al()
            jpegs = _iz_render(paket, vid, is_kl / "iz_tum", 0, toplam)
            _, farklar = _coz_ve_denetle(hedef, {i: p for i, p in enumerate(jpegs)})
            _icerik_hatasi(farklar, "Kod MP4 ile uyuşmuyor, iz kaydedilmedi")
            _iz_yaz(hedef, [p.read_bytes() for p in jpegs])
            print(f"İz kaydedildi: {_iz_yolu(hedef)} (en büyük fark {max(f for _, f in farklar):.1f}/{ICERIK_ESIK:.0f})")
        elif args.komut == "ses":
            if not hedef.is_file():
                raise ParcaHata(f"Hedef MP4 bulunamadı: {hedef}")
            _, eski_v, _ = _probe(hedef)
            toplam = len(eski_v)
            iz_veri, iz_hal = _iz_durum(hedef, toplam)
            yeni = is_kl / "yeni.mp4"
            yeni_v = _ses_ekle(hedef, vid, yeni)
            if [p.get("data_hash") for p in eski_v] != [p.get("data_hash") for p in yeni_v]:
                raise ParcaHata("Ses değişiminde video paketleri değişti")
            _takas(hedef, yeni)
            if iz_veri is not None:
                _iz_yaz(hedef, iz_veri)
            else:
                print(f"Uyarı: iz {iz_hal}, güncellenmedi.")
            print(f"Ses güncellendi: {hedef.name}")
            _ses_olcumu(vid, hedef)
            _an_hatirlat(vid)
        elif args.komut == "tam":
            toplam, _ = sahneleri_oku(vid)
            # Telif güvenli görsel kuralının tek güvencesi: kayıtsız ya da değişmiş görselle render başlamaz.
            arsiv_hata, arsiv_uyari = arsiv.sorunlar(vid)
            if arsiv_hata and not args.arsiv_yoksay:
                satirlar = "\n  ".join(arsiv_hata)
                raise ParcaHata(f"Arşiv görseli sorunu, render başlamadı:\n  {satirlar}\n"
                                f"Bilerek geçmek için: npm run parca -- tam {vid} --arsiv-yoksay")
            veri = altyazi.kur(vid)
            paket = paketi_al()
            kusurlu = _gorsel_denetim(paket, vid)
            sessiz = is_kl / "sessiz.mp4"
            _parca_render(paket, vid, sessiz, 0, toplam)
            jpegs = _iz_render(paket, vid, is_kl / "iz_tum", 0, toplam)
            yeni = is_kl / "yeni.mp4"
            _zaman_denetle(_ses_ekle(sessiz, vid, yeni), toplam)
            _icerik_hatasi(_coz_ve_denetle(yeni, dict(enumerate(jpegs)))[1], "Tam render içerik denetimi")
            _takas(hedef, yeni)
            _gomulu_yaz(hedef, veri)
            _iz_yaz(hedef, [p.read_bytes() for p in jpegs])
            print(f"Tam render tamamlandı: {hedef.name} ({toplam} kare)")
            if kusurlu:
                print(f"UYARI: denetçi görsel hata buldu, yayından önce bak: cikti/denetim/{vid}/rapor.md")
            for m in arsiv_hata + arsiv_uyari:
                print(f"UYARI (arşiv): {m}")
            _ses_olcumu(vid, hedef)

        shutil.rmtree(is_kl, ignore_errors=True)
        print(f"Süre: {time.perf_counter() - t0:.1f} sn")
        return 0
    except (ParcaHata, altyazi.AltyaziHata, arsiv.ArsivHata) as e:
        print(f"HATA: {e}", file=sys.stderr)
        if is_kl and is_kl.exists():
            print(f"Geçici klasör: {is_kl}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
