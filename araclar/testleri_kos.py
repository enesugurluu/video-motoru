"""araclar/test_*.py ve araclar/test_*.mjs dosyalarını paralel çalıştırır."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ses_ortak import PROJE_KOKU, utf8_konsol

ESZAMANLI = 6
_PY_SAYI = re.compile(r"^Ran (\d+) test", re.MULTILINE)
_MJS_SAYI = re.compile(r"^# tests (\d+)", re.MULTILINE)


class _Sonuc(NamedTuple):
    ad: str
    basarili: bool
    zaman_asimi: bool
    kod: int
    sayi: int | None
    gecen: float
    cikti: str


def _test_sayisi(yol: Path, cikti: str) -> int | None:
    desen = _PY_SAYI if yol.suffix == ".py" else _MJS_SAYI
    eslesmeler = desen.findall(cikti)
    return int(eslesmeler[-1]) if eslesmeler else None


def _dosya_kos(yol: Path, kok: Path, sure: float, ortam: dict[str, str]) -> _Sonuc:
    goreli = yol.relative_to(kok).as_posix()
    if yol.suffix == ".py":
        komut = [sys.executable, "-X", "utf8", "-m", "unittest", goreli]
    else:
        komut = ["node", "--test", "--test-reporter=tap", goreli]

    bas = time.perf_counter()
    zaman_asimi = False
    try:
        p = subprocess.run(
            komut,
            cwd=kok,
            env=ortam,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=sure,
        )
        kod = p.returncode
        cikti = p.stdout.decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired as exc:
        zaman_asimi = True
        kod = -1
        ham = exc.stdout or b""
        cikti = ham.decode("utf-8", errors="replace") if isinstance(ham, bytes) else ham
    except OSError as exc:
        kod = -1
        cikti = str(exc)

    gecen = time.perf_counter() - bas
    sayi = _test_sayisi(yol, cikti)
    basarili = (not zaman_asimi) and kod == 0 and sayi is not None and sayi > 0
    return _Sonuc(goreli, basarili, zaman_asimi, kod, sayi, gecen, cikti)


def kos(kok: Path = PROJE_KOKU, sure: float = 180) -> int:
    """kok/araclar altındaki tüm test dosyalarını paralel çalıştırır."""
    kok = Path(kok).resolve()
    araclar = kok / "araclar"
    dosyalar = (
        sorted(p for p in (*araclar.glob("test_*.py"), *araclar.glob("test_*.mjs")) if p.is_file())
        if araclar.is_dir()
        else []
    )
    if not dosyalar:
        print(f"HATA: Test dosyası bulunamadı: {araclar}", file=sys.stderr)
        return 1

    ortam = {**os.environ, "NO_COLOR": "1"}
    bas = time.perf_counter()
    basarisizlar: list[_Sonuc] = []
    toplam_test = 0

    with ThreadPoolExecutor(max_workers=min(ESZAMANLI, len(dosyalar))) as havuz:
        isler = [havuz.submit(_dosya_kos, yol, kok, sure, ortam) for yol in dosyalar]
        for is_ in as_completed(isler):
            s = is_.result()
            toplam_test += s.sayi or 0
            if s.basarili:
                print(f"GEÇTİ  {s.ad} ({s.sayi} test, {s.gecen:.2f} sn)", flush=True)
            else:
                basarisizlar.append(s)
                if s.zaman_asimi:
                    neden = f"zaman aşımı >{sure:g} sn"
                elif s.sayi == 0:
                    neden = "0 test"
                elif s.kod == 0:
                    neden = "test sayısı okunamadı"
                else:
                    neden = f"çıkış {s.kod}"
                print(f"KALDI  {s.ad} ({neden}, {s.gecen:.2f} sn)", flush=True)

    for s in basarisizlar:
        print(f"\n--- KALDI: {s.ad} ---", flush=True)
        cikti = s.cikti.rstrip()
        if cikti:
            print(cikti, flush=True)

    toplam_sn = time.perf_counter() - bas
    kalan = len(basarisizlar)
    gecen_dosya = len(dosyalar) - kalan
    print(
        f"Toplam: {len(dosyalar)} dosya ({gecen_dosya} geçti, {kalan} kaldı), "
        f"{toplam_test} test, {toplam_sn:.2f} sn",
        flush=True,
    )
    return 1 if basarisizlar else 0


def main() -> int:
    utf8_konsol()
    return kos()


if __name__ == "__main__":
    sys.exit(main())
