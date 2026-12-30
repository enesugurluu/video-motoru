# Video motorunda render hızlandırma

*   **Author:** Claude (koordinatör), enesugurluu için
*   **Status:** Approved
*   **Date:** 2026-12-30

--------------------------------------------------------------------------------

## Overview

Video motoru, React bileşenleriyle yazılmış dikey videoları (1080x1920, 30 kare/saniye) Remotion 4.0.552 ve bilgisayarda kurulu Google Chrome ile MP4'e çevirir. `araclar/parca.py` bu işi yönetir:

*   `tam`: videonun tamamını üretir.
*   `sahne`, `aralik`, `altyazi`, `degisen`: yalnız değişen bölümü çizip bitmiş MP4'e yerleştirir ("parça render").
*   `kanca`: bitmiş videonun farklı açılışlı kopyalarını üretir.

Bu belgede geçen terimler:

*   **Paket:** `remotion bundle` komutunun ürettiği, tarayıcının açtığı web klasörü.
*   **İz:** Videonun her karesinin 0,25 ölçekli JPEG'i. `cikti/.iz/` içinde saklanır. `degisen` komutu yeni kareleri bununla karşılaştırır; `tam` ve parça render da MP4'ün doğru kareleri içerdiğini bununla denetler.
*   **Denetçi:** `araclar/gorsel_denetle.py`. Her beşinci kareyi ölçerek taşan ya da okunmayan yazıyı bulur. Kareleri `araclar/gorsel_denetle.mjs` toplar.
*   **Miks:** `araclar/ses_tasarim.py` aracının ürettiği `public/ses/miks/<ad>.wav`. Remotion videoyu ve parçaları her zaman sessiz çizer (`--muted`, `sesli: false`); `parca.py` miksi en sonda ffmpeg ile ekler. Bu yüzden ses dosyaları pakete girmez ve bölümlerin birleştiği yerde ses sorunu oluşmaz.
*   **Storyboard:** `araclar/storyboard.py`. Senaryonun her sahnesinden bir kare çizip onay için tek tabloda gösterir. Aynı paketi kullanır.
*   **İçerik bağlantıları:** `src/videolar/<ad>`, `src/marka` ve `public/arsiv` gibi klasörler, kullanıcının ayrı içerik klasörüne giden Windows dizin bağlantılarıdır.
*   **Anahtar kare:** MP4'ün kesilebildiği, kendi başına çözülebilen kare.

## The Problem

Kullanıcı motor için kapsamlı bir hız çalışması istedi. Bu yüzden belge asıl darboğaz olan renderla birlikte, aynı günlük akışta beklenen üç küçük işi de (paketleme, ses miksi, testler) kapsar.

30 Aralık 2026'da bu bilgisayarda (i5-12500H, 16 mantıksal çekirdek, 16 GB bellek, RTX 4050 Laptop) yapılan ölçümler:

`parca.py tam ornek` (yaklaşık 14 saniyelik örnek video) 128 saniye sürdü:

| Aşama | Süre |
|---|---|
| Video render (`_parca_render`) | 73,0 sn |
| İz render (`_iz_render`) | 22,3 sn |
| Paketleme (`_paketle`) | 13,9 sn |
| Denetçi (`_gorsel_denetim`) | 11,0 sn |
| Diğer (çözme, ses, denetim) | yaklaşık 8 sn |

Asıl neden: kurulu Chrome'da tek tarayıcı içindeki sekmeler kareleri paralel hazırlamıyor. `hayalet` videosunda 30 kare 1 sekmeyle 6,0 saniyede, 2 sekmeyle 6,1 saniyede çizildi. 60 karelik toplam süre 4 sekmeyle 15,1, 6 sekmeyle 15,5, 10 sekmeyle 17,0, 14 sekmeyle 19,2 saniye oldu. Kareler sırayla işleniyor, fazla sekme yalnız yük getiriyor.

(`hayalet` 42,8 saniyelik, 1284 karelik bir yayın videosudur; ağır sahneleri olduğu için ölçümde kullanıldı.)

Ayrı tarayıcı süreçleri ise gerçekten paralel çalışıyor. `hayalet` videosunun aynı 240 karesi:

| Düzen | Süre |
|---|---|
| 1 tarayıcı x 10 sekme (bugünkü) | 46,6 sn |
| 4 tarayıcı x 2 sekme | 23,3 sn |
| 6 tarayıcı x 2 sekme | 26,8 sn |

İz renderında 120 kare 11,4 saniyeden 7,9 saniyeye indi ve 120 JPEG'in hepsi bayt bayt aynı çıktı.

Çözüm: render edilecek kareleri en çok 4 bölüme ayırıp her bölümü kendi tarayıcısında çizmek, paketi önbelleğe almak ve ses miksindeki yinelenen ölçümleri kaldırmak.

## Goals

*   `parca.py tam ornek` süresi önbellek boşken 128 saniyeden en çok 85 saniyeye, paket önbellekteyken en çok 75 saniyeye iner.
*   Aynı kaynakla ikinci `parca`, `denetle` ya da `storyboard` komutu yeniden paketleme yapmaz.
*   Tarayıcının çizdiği kareler değişmez. MP4'ün kaynak karelere göre kalitesi düşmez: ortalama PSNR (görüntü benzerliği ölçüsü) tek parça rendera göre en çok 0,2 dB geride kalır.
*   Mevcut 10 videonun ses miksleri, değişiklikten önceki kodun ürettiğiyle bayt bayt aynı çıkar.
*   `npm test` aynı testlerin tamamını koşar ve 25 saniyenin altında biter (dosyalar bu bilgisayarda altılı paralel koşunca 18 saniye ölçüldü).

## Non-Goals

*   Yayına hazır 10 videonun kodu ve `cikti/*.mp4` dosyaları değiştirilmez, yeniden render edilmez.
*   Kare biçimi (PNG), CRF 16 ve kurulu Chrome değişmez.
*   Bileşenlerin (`src/kit/`) görünümü ya da kodu değişmez.
*   Yeni bağımlılık, indirme, ücretli araç ya da bulut render eklenmez.
*   `studyo` komutunun davranışı ve `npm run r -- render` komutunun çıktısı değişmez (yalnız sekme sayısı düşer).

## Open Questions

Yok.

## Critical User Journeys (CUJs)

### CUJ 1: Tam render

*   **Given**: `ornek` videosunun kodu ve miksi hazır.
*   **When**: `npm run parca -- tam ornek` çalıştırılır.
*   **Then**: MP4, iz ve denetim raporu bugünkü yerlerinde oluşur. Bugünkü bütün denetimler (kare sayısı, zaman damgaları, içerik karşılaştırması) çalışır ve geçer. Süre önbellek boşken en çok 85 saniyedir.

### CUJ 2: Bir sahneyi düzeltme

*   **Given**: Bitmiş bir MP4 ve değişmiş bir sahne kodu.
*   **When**: `npm run parca -- sahne <ad> 3` çalıştırılır.
*   **Then**: Yalnız o sahnenin anahtar kare aralığı çizilir ve yerleştirilir. Aralık 120 kareden kısaysa tek tarayıcı, uzunsa birden çok tarayıcı kullanılır. Parça dışındaki kareler değişmez.

### CUJ 3: Peş peşe komutlar

*   **Given**: Kaynak dosyalar değişmemiş ve bir önceki komut paketi önbelleğe almış.
*   **When**: `npm run denetle -- ornek` ya da başka bir `parca` komutu çalıştırılır.
*   **Then**: Paket önbellekten gelir. Kaynakta tek bayt değişirse yeni paket üretilir.

### CUJ 4: Bir bölümün renderı başarısız olur

*   **Given**: Dört tarayıcıdan biri hata verir.
*   **When**: `tam` ya da parça render çalışmaktadır.
*   **Then**: Öbür bölümler bitince komut `HATA:` mesajıyla ve 1 koduyla çıkar. Hedef MP4 değişmez, geçici klasörün yolu yazılır (bugünkü davranış).

## Technical Plan (Architecture)

```text
parca.py tam/sahne/kanca/...
   |
   +-- paketi_al() ---> .gecici/paket/<özet>/   (varsa yeniden kullanılır)
   |
   +-- _parca_render(a, b)
   |      _bolumler(a, b) -> [a,a1) [a1,a2) ... [an,b)
   |      her bölüm: ayrı `remotion render` süreci, 2 sekme, kendi portu
   |      ffmpeg concat -c copy -> tek MP4
   |
   +-- _iz_render(a, b)
          aynı bölme, her bölüm kendi alt klasörüne JPEG yazar
```

### 1. Bölünmüş render

`parca.py` içine iki sabit eklenir: `TARAYICI = 4` ve `SEKME = 2`. `_bolumler(a, b, tarayici=None)` fonksiyonu (`None` ise `_tarayici_sayisi()` kullanılır) yarı açık `[a, b)` aralığını böler:

*   Bölüm sayısı `n = max(1, min(tarayici, (b - a) // 60))` olur. Yani 120 kareden kısa aralık bölünmez. Bir tarayıcının açılışı yaklaşık 4 saniye sürdüğü için daha küçük bölümler kazandırmaz.
*   Bölüm boyları birbirine en çok 1 kare farkla eşittir: `i` numaralı bölüm `a + (b - a) * i // n` karesinde başlar. Örnek: `[0, 432)` dört adet 108 karelik bölüme ayrılır. Sınırın 60'ın katı olması gerekmez, çünkü her bölümün ilk karesi kendiliğinden anahtar kare olur. Parça render komutları da sabit bir 60 karelik düzen varsaymaz; kesim yerlerini bitmiş MP4'ün gerçek anahtar karelerinden okur (`_anahtar_kareler`). Bölümler sıralı ve boşluksuzdur, birleşimleri tam olarak `[a, b)` olur ve hiçbiri boş değildir.

`_parca_render` her bölümü `ThreadPoolExecutor(len(bölümler))` ile bugünkü `remotion render` komutuyla çizer; bölüme göre `--frames`, `--port`, çıktı yolu ve `--concurrency=2` (`SEKME`) değişir. Tek bölüm varken de 2 sekme kullanılır. Tek bölüm varsa doğrudan hedef dosyaya, birden çok bölüm varsa `<cikti.stem>_b<i>.mp4` dosyalarına yazar ve bunları ffmpeg `concat` ile kopyalayarak birleştirir. Liste dosyası `<cikti.stem>_liste.txt` adını alır, çünkü `yamala` aynı klasörde `liste.txt` kullanır. Birleştirmeden önce her bölümün kare sayısı, ilk karesinin anahtar kare olduğu ve `_AKIS_ALANLARI` değerlerinin ilk bölümle aynı ve `extradata_hash` alanının dolu olduğu denetlenir; uymazsa `ParcaHata` verilir. Birleşen dosyanın kare sayısı ve zaman damgaları `_zaman_denetle` ile denetlenir. Her bölüm anahtar kareyle başladığı için birleşim yeniden kodlama istemez. Bu yol 240 karede denendi: kare sayısı, zaman damgaları ve `_AKIS_ALANLARI` (codec, profil, seviye, piksel biçimi, boyut, renk uzayı ve başlık özeti) tek parça renderla aynı çıktı.

Bölünmüş dosya tek parça dosyayla bayt bayt aynı değildir, çünkü anahtar kareler farklı yerlere düşer. Kalite aynıdır: 36 kaynak PNG kareyle karşılaştırmada ortalama PSNR 37,63 dB (bölünmüş) ve 37,65 dB (tek parça) ölçüldü. Motor bitmiş videolara parça yerleştirirken zaten aynı birleştirme yöntemini kullanıyor.

`_iz_render` aynı `_bolumler`, aynı havuz, aynı sekme sayısı ve ayrı portlarla çalışır; her bölümü `klasor/b<i>/` alt klasörüne yazar (klasörü render öncesi kendisi açar), sonra bütün JPEG'leri kare numarasına göre sıralı tek liste olarak döndürür. Beklenen numaraların eksiksiz olduğunu denetleyen mevcut kontrol birleşik listeye uygulanır.

**Portlar.** `remotion render` paketi tarayıcıya yerel bir web sunucusundan verir; port bu sunucu içindir. `_bos_port` bugün portu seçip hemen kapatıyor. Aynı anda dört render başlayınca iki süreç aynı portu alabilir. Yerine `_bos_portlar(n)` gelir: `n` soketi aynı anda açık tutar, numaraları okur, sonra hepsini kapatır. `_bos_port()` bunu 1 ile çağırır; `storyboard.py` onu kullanmaya devam eder. Seçim ile sunucunun açılması arasında başka bir programın aynı portu alması bugün de mümkündür; o durumda komut hata verir ve hedef dosya değişmez.

**Hata.** Bir bölüm `ParcaHata` verirse `ThreadPoolExecutor` bağlamı kalan bölümlerin bitmesini bekler ve hata yukarı taşınır. Render hedef MP4'e hiç dokunmaz; hedef yalnız denetimlerden sonra `_takas` ile değişir. Bu sıra korunur.

**Bellek.** `hayalet` videosunda 4 tarayıcı x 2 sekme, en yüksek anında 1,8 GB ek bellek kullandı (5,9 GB boş bellekle başlandı, en az 4,1 GB boş kaldı). Daha zayıf bilgisayarlar için `VIDEO_TARAYICI` ortam değişkeni 1 ile 4 arasında bir sayı alır ve `TARAYICI` değerinin yerine geçer. `_tarayici_sayisi()` değişken yoksa ya da boşsa 4 döndürür; baştaki ve sondaki boşlukları atar; `1`, `2`, `3`, `4` dışındaki her değerde `ParcaHata` verir. `parca.py` bunu `is_kl` klasörünü açmadan önce, `liste` ve `ses` dışındaki komutlarda; `gorsel_denetle.py` ile `storyboard.py` ise (`iskelet` komutu dışında) `main` başında, klasör açmadan önce çağırır. Hata bugünkü biçimde (`HATA: ...`, çıkış kodu 1) yazılır. `VIDEO_TARAYICI=1` tek tarayıcılı render demektir ve geri dönüş yoludur.

### 2. Paket önbelleği

`parca._paketle` ve `gorsel_denetle._paketle_doku` neredeyse aynı işi yapıyor: ilki `public/` içinden `ses` dışındaki her şeyi, ikincisi yalnız `doku` ve `arsiv` klasörlerini alıyor. İlkinin kapsamı ikinciyi içerdiği için birleştirmek güvenlidir. İkisinin yerine `parca.py` içinde tek bir `paketi_al() -> Path` fonksiyonu gelir. `gorsel_denetle.py` ve `storyboard.py` zaten `parca` modülünü içe aktarıyor, ayrı modül gerekmez.

1.  **Özet.** Şu dosyaların göreli yolları ve içerikleri SHA-256 ile özetlenir: `src/` altındaki her şey, `public/` altında `ses/` dışındaki her şey, `remotion.config.ts`, `tsconfig.json`, `package.json`, `package-lock.json`. Dolaşım `os.walk(..., followlinks=True)` ile yapılır, çünkü kullanıcının videoları ve arşivi başka klasöre giden dizin bağlantılarıdır; Python 3.12 bunları kendiliğinden izlemez. `ses` klasörü yalnız `public/` kökünde budanır; başka yerdeki `ses` adlı klasör özete girer. Dosyalar sıralı işlenir; her dosya için `/` ayırıcılı göreli yol, `\0`, içerik uzunluğu, `\0` ve içerik özete girer. Bulunmayan `public/` ya da kök dosya atlanır. Okunamayan klasör hatayı yükseltir (`onerror`). İçerik okunur, değişiklik saatine güvenilmez. `src/` içinde `ses.json` gibi tarayıcının kullanmadığı bir dosyanın değişmesi de yeni paket ürettirir; bu yalnız 7-14 saniye kaybettirir ve hangi dosyanın önemli olduğuna karar vermekten daha güvenlidir.
2.  **Bulma.** `.gecici/paket/<özetin ilk 16 karakteri>/` klasörü varsa önce değişiklik saati güncellenir, sonra içindeki `index.html` denetlenir; dosya varsa klasör döndürülür.
3.  **Üretme.** Yoksa her deneme için `tempfile.mkdtemp(prefix=".yeni-", dir=<önbellek>)` ile yeni bir klasör açılır ve bugünkü yöntemle (`shutil.copytree` ile `public` kopyası, `ses` hariç; bağlantıların içeriği gerçek dosya olarak kopyalanır) paket üretilir: kopya `public/`, paket `paket/` alt klasöründedir. Sonra özet yeniden hesaplanır; paketleme sırasında kaynak değiştiyse 2. adımdan başlanarak bir kez kendiliğinden yinelenir, yine değişirse `ParcaHata` verilir. Bu denetim olmazsa eski kodun paketi yeni kodun adıyla saklanabilir. Özet aynıysa `paket/` klasörü `os.rename` ile son adına taşınır. Hedef klasör zaten varsa: içinde `index.html` varsa başka süreç önce bitirmiştir, onunki kullanılır; yoksa klasör bozuktur, `.sil-<pid>-<ad>` adına taşınıp silinir ve taşıma bir kez yinelenir. `.yeni-*` klasörü her durumda `finally` içinde `ignore_errors=True` ile silinir. `src/` yoksa `ParcaHata` verilir. 2. adımda `os.utime` hata verirse paket yok sayılıp 3. adıma geçilir. Kalan bütün `OSError` hataları `ParcaHata`ya çevrilir.
4.  **Temizleme.** Yeni paket üretildikten sonra `.gecici/paket/` içinde 24 saatten uzun süredir kullanılmayan klasörler (`st_mtime < time.time() - 86400`) (yarım kalmış `.yeni-*` ve `.sil-*` dahil) silinir. Süre bilerek uzundur: hiçbir komut 24 saat sürmediği için kullanılan bir paket silinmez ve süreçler arası kilit gerekmez. Paket klasörü önce `.sil-<pid>-<ad>` adına taşınır, sonra silinir; adı zaten `.sil-` ya da `.yeni-` ile başlayan klasör taşınmadan silinir. Taşınamayan ya da silinemeyen klasör atlanır. Bu klasörde dizin bağlantısı yoktur, silme işlemi kullanıcının içerik klasörüne ulaşamaz. İki süreç aynı anda aynı paketi üretirse ikisi de çalışır, sonuncusu öncekinin paketini kullanır; bugün de her komut kendi paketini ürettiği için bu yeni bir durum değildir.

`parca._paketle(is_kl)` ve `gorsel_denetle._paketle_doku(gecici_kl)` kaldırılır; `parca.py` içindeki beş, `storyboard.py` içindeki iki ve `gorsel_denetle.py` içindeki bir çağrı yeni fonksiyona geçer. `gorsel_denetle.py` `ParcaHata`yı `DenetimHata`ya çevirir; `storyboard.py` `ParcaHata`yı zaten yakalıyor. `gorsel_denetle.py --paket` seçeneği kalır; `parca.py` kendi paketini denetçiye bu seçenekle verir.

`altyazi.kur(vid)` `src/videolar/<ad>/altyazi.json` dosyasını yazar. Bugün altyazıyı kullanan bütün `parca.py` komutlarında paketlemeden önce çağrılıyor (`gorsel_denetle.py` ve `storyboard.py` bugün de çağırmıyor); bu sıra korunmalıdır, yoksa özet eski altyazıyı görür.

### 3. Denetçinin kare toplaması

`gorsel_denetle.mjs` kareleri tek `renderFrames` çağrısıyla topluyor. Bunun yerine kare aralığı 2 bölüme ayrılır ve her bölüm için ayrı `renderFrames` çağrısı aynı anda başlatılır; `puppeteerInstance` verilmediği için her çağrı kendi tarayıcısını açar. Deneme sonucu: `hayalet` 13,7 saniyeden 8,4 saniyeye, `ornek` 7,4 saniyeden 4,9 saniyeye indi ve `olcum.json` bayt bayt aynı çıktı. Üçüncü tarayıcı ek kazanç getirmedi (7,9 ve 5,0 saniye).

Aralık uçları dahildir (`frameRange` öyle çalışır). `ilk` ve `son` kareleri için `say = floor((son - ilk) / adim) + 1`, `orta = ilk + ceil(say / 2) * adim`; bölümler `[ilk, orta - 1]` ve `[orta, son]` olur. İkinci bölümün başlangıcı ilk kareye göre `adim`ın katı olmalıdır, yoksa `everyNthFrame` farklı kareler seçer. Çağrı başına `concurrency` 6 yerine 2 olur. `adim` ile seyreltilmiş, gerçekten çizilecek kare sayısı 30'dan azsa ya da `VIDEO_TARAYICI` tam olarak `1` ise bölünmez; başka değerler bu dosyada dikkate alınmaz. Portlar aynı anda açık tutulan soketlerden seçilir ve hepsinin kapanması beklendikten sonra kullanılır. İki çağrı aynı Node sürecindedir: ölçümler bugünkü gibi ortak `olcumHaritasi` nesnesinde kare numarası anahtarıyla toplanır (iki bölümün kareleri kesişmez), `yakalananKareler` kümesi de ortaktır, sonda kareye göre sıralanıp tek `olcum.json` (denetçinin yazı ve levha ölçümleri) olarak bir kez yazılır. JPEG adları kare numarası taşıdığı için çakışmaz. Bir çağrı hata verirse öbürü yarıda bırakılmaz: `Promise.allSettled` ile ikisinin de bitmesi beklenir, başarılı olanların `cleanup()` fonksiyonu çağrılır, sonra hata yukarı taşınır. `olcum.json` biçimi ve kare dosyalarının adları değişmez. JPEG karelerin birkaçında tek tük piksel oynayabilir; Chrome bunu aynı kodda da yapıyor ve denetçi kurallarını etkilemiyor.

### 4. Tek tarayıcılı komutların sekme sayısı

`remotion.config.ts` içindeki `Config.setConcurrency(10)` değeri 4 olur. Bu ayarı yalnız `npm run r -- render` gibi doğrudan Remotion komutları kullanır; ölçümde 4 sekme 10 sekmeden hızlıydı ve daha az bellek harcıyor. `storyboard.py` içindeki sabit `--concurrency=6` da 4 olur.

### 5. Ses miksi

`hayalet` videosunun miksi 14,2 saniye sürüyor ve bunun 6,8 saniyesi `ses_tasarim._master_isle` içinde geçiyor. Fonksiyon miksi (`y` dizisi) -14 LUFS ses düzeyine getirir: en çok 6 turda ölçer, düzeltir, sınırlar, yeniden ölçer ve hedef tutunca çıkar. Döngü en az bir tur döner ve tur sonundaki iki ölçümden sonra `y` değişmez. Döngü her turun başında `lufs_olc(y)` çağırıyor, oysa önceki turun sonunda aynı `y` için aynı değer hesaplanmış oluyor. Döngüden sonraki `true_peak_db(y)` çağrısı da son turun sonucunu yineliyor. İki değer saklanıp yeniden kullanılır. Her yineleme yaklaşık 0,5 saniyedir; çıktı aynı sayılardan üretildiği için bayt bayt aynı kalır.

### 6. Paralel testler

`araclar/testleri_kos.py` eklenir. `araclar/test_*.py` ve `araclar/test_*.mjs` dosyalarını bulur (`npm test` bugün Python dosyalarını tek süreçte sırayla koşuyor), her birini ayrı süreçte en çok 6'sı aynı anda olacak biçimde çalıştırır. Her dosya için ad, süre ve sonuç yazar; başarısız dosyanın tam çıktısını gösterir ve en az biri başarısızsa 1 ile çıkar. Python dosyaları `sys.executable -X utf8 -m unittest <dosya>`, Node dosyaları `node --test --test-reporter=tap <dosya>` ile proje kökünde koşar. Alt süreçlere `{**os.environ, "NO_COLOR": "1"}` ortamı verilir; çıktı ve hata akışı birleştirilip bayt olarak alınır ve UTF-8 (`errors="replace"`) ile çözülür. Test sayısı `.py` için `^Ran (\d+) test`, `.mjs` için `^# tests (\d+)` deseninin son eşleşmesinden okunur; sayı bulunamazsa ya da 0 ise dosya başarısız sayılır. Dosya başına süre sınırı 180 saniyedir; aşan dosya başarısız sayılır, o ana kadarki çıktısı gösterilir ve öbür dosyalar koşmaya devam eder. Hiç test dosyası bulunmazsa çıkış kodu 1 olur. Türkçe çıktı için `ses_ortak.utf8_konsol()` ve `PROJE_KOKU` kullanılır. Dosyanın adı `test_` ile başlamaz, böylece kendini test sanmaz. Arayüz: `kos(kok: Path = PROJE_KOKU, sure: float = 180) -> int`; test dosyaları `kok/araclar` içinde aranır ve alt süreçler `kok` klasöründe, `kok`a göreli yolla çalışır (Windows'ta geçici klasör başka sürücüde olabilir). Çıktıyı yalnız ana iş parçacığı, dosya bittikçe yazar; son satır toplam dosya ve test sayısıdır. `package.json` komutu: `.venv\\Scripts\\python -X utf8 araclar/testleri_kos.py`.

## Alternatives Considered

### Alternative A: JPEG kare biçimi

*   **Pros**: Aynı düzende 240 kare 20,0 saniyeye iniyor.
*   **Cons**: JPEG kalitesi 100 iken bile kareler bugünküyle 41 dB benzerlikte ve kare başına yaklaşık 14 bin pikselde fark 16 tonu aşıyor.
*   **Reason for Rejection**: 3 saniyelik ek kazanç, keskin grafik ve yazı kullanan bir videoda görüntü bozulmasına değmez.

### Alternative B: chrome-headless-shell

*   **Pros**: Tek tarayıcıda yüzde 30 kadar hızlı.
*   **Cons**: Kareler farklı çıkıyor (45 dB), bu yüzden mevcut izlerle karşılaştırma bozulabilir. Ayrıca yeni indirme ya da başka bir programın dosyalarına bağımlılık gerekir. 4 tarayıcılı düzende kazanç yok (22,6 ve 23,3 saniye).
*   **Reason for Rejection**: Risk var, ek kazanç yok.

### Alternative C: GPU ayarı (`--gl=angle`) ve NVENC

*   **Pros**: Yalnız ayar değişikliği.
*   **Cons**: `angle` süreyi değiştirmedi (17,0 ve 17,1 saniye). NVENC CRF ile çalışmaz ve darboğaz kodlama değil, kare çizimi.
*   **Reason for Rejection**: Ölçülen kazanç yok.

### Alternative D: İzi ayrı render yerine MP4'ten üretmek

*   **Pros**: İz render süresini tamamen kaldırır.
*   **Cons**: İz bugün MP4'ü denetleyen bağımsız kaynaktır. MP4'ten üretilirse bozuk bir render kendi kendini onaylar.
*   **Reason for Rejection**: Güvenlik denetimini zayıflatır.

### Alternative E: Bileşenleri tek tek hızlandırmak

*   **Pros**: Harita ve arşiv sahnelerinde kare başına hesap azalabilir.
*   **Cons**: Kod okunarak bulunan adaylar ölçülmedi. Her değişiklik görüntüyü değiştirebilir.
*   **Reason for Rejection**: Bu çalışmanın dışında bırakıldı; bkz. Future Improvements.

### Alternative F: Ses filtrelerinin frekans yanıtını önbelleğe almak

*   **Pros**: `biquad_uygula` çağrısı başına 0,17 saniye kazandırabilir.
*   **Cons**: Aynı filtre az sayıda yinelendiği için toplam kazanç 1-2 saniyeyi geçmez; önbellek 34 MB'lık diziler tutar.
*   **Reason for Rejection**: Kazanç, eklenen karmaşıklığa değmez.

### Alternative G: Yalnız Webpack disk önbelleğine güvenmek

*   **Pros**: Ek kod gerekmez; Remotion bu önbelleği zaten açık tutuyor.
*   **Cons**: Önbellek doluyken bile paketleme 6,6 saniye, `parca.py` içinde kopyalarla 13,9 saniye ölçüldü.
*   **Reason for Rejection**: Aynı kaynakla peş peşe çalışan komutlarda bu süre tamamen kaldırılabilir. Tek klasörlü daha basit bir önbellek de elendi: kullanıcı aynı anda birden çok komut ve oturum çalıştırıyor, tek klasör çalışan bir renderın paketini silebilir.

### Alternative H: `public/` kopyası yerine dizin bağlantısı

*   **Pros**: Kopyalama süresi kalkar.
*   **Cons**: `ses` dışındaki `public/` içeriği 1 MB'ın altında, kopyası ölçülür bir süre tutmuyor. Geçici klasördeki bağlantı silinirken hata olursa kullanıcının gerçek içeriği silinebilir.
*   **Reason for Rejection**: Kazanç yok, veri kaybı riski var.

### Alternative I: Tek Node sürecinde `@remotion/renderer` ile render

*   **Pros**: Süreç açılışında biraz zaman kazandırabilir.
*   **Cons**: `remotion.config.ts` ayarlarını (CRF, renk uzayı, tarayıcı) elle yinelemek gerekir; iki yerde tutulan ayar zamanla ayrışır.
*   **Reason for Rejection**: Mevcut komut satırı yolu ölçülen kazancı zaten sağlıyor.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Geri dönüş:** `VIDEO_TARAYICI=1` tek tarayıcıya döner. `.gecici/paket/` klasörünü silmek önbelleği sıfırlar; bu klasör depoya girmez.
*   **Uyumluluk:** Komut adları, seçenekler, çıktı yolları ve çıkış kodları değişmez. `parca.py` zaten yalnız Windows'ta çalışır.
*   **Veri güvenliği:** Hedef MP4 yalnız bütün denetimler geçtikten sonra değişir. Denemeler `--hedef` ile geçici kopyada yapılır.

### Risks & Mitigations

*   **Bellek yetmezliği:** Dört tarayıcı aynı anda açılır. Boş bellek azsa ya da ikinci bir render çalışıyorsa bir bölüm çökebilir. Komut hata verir, hedef dosya değişmez, `VIDEO_TARAYICI=2` ya da `1` ile yinelenir. Uygulamadan sonra ölçüm: tam render (denetçi ve iz dahil) en yüksek anında 4,1 GB ek bellek kullandı. Otomatik bellek denetimi eklenmez.
*   **Bir bölüm hata verince beklemek:** Kalan bölümler bitirilir, en çok bir bölüm süresi (yaklaşık bir dakika) kaybedilir. Süreçleri zorla öldürmek arkada açık Chrome bırakabileceği için seçilmedi. Kullanıcı Ctrl+C'ye basarsa Windows bu sinyali aynı konsoldaki alt süreçlere de iletir.
*   **Bölüm birleşim yerinde görüntü bozulması:** Birleştirme öncesi akış denetimi, sonrasında bütün karelerin çözülüp izle karşılaştırılması (mevcut `_icerik_hatasi`) bunu yakalar.
*   **Eski paketin kullanılması:** Özet içerikten hesaplanır ve paketlemeden sonra yeniden denetlenir. Şüphede `.gecici/paket/` silinebilir.
*   **Önbelleğin büyümesi:** Her farklı paket en çok 54 MB tutar; 40 değişiklik yapılan bir gün 2 GB eder ve ertesi gün kendiliğinden temizlenir.

### Future Improvements

*   **Bileşen maliyeti**: `src/kit/harita.tsx` tuvali her karede baştan çiziyor, `src/kit/baski.tsx` efekt dizisini her karede yeniden kuruyor. Bu katmanlar yayın videolarında kullanılmaya başlayınca kare süreleri ölçülüp ele alınabilir.
*   **Çözme belleği**: `_coz_ve_denetle` bütün kareleri belleğe alıyor (`hayalet` için 1,1 GB, parça yerleştirirken iki katı). Uzun videolarda akışla okunması gerekebilir.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Target Files to Create/Modify

#### 1. `araclar/parca.py` (Modify)

*   **Type / Scope**: Python modülü.
*   `TARAYICI`, `SEKME`, `_tarayici_sayisi()`, `_bolumler(a, b, tarayici=None)`, `_bos_portlar(n)` eklenir.
*   `_parca_render` ve `_iz_render` bölünmüş çalışır; imzaları ve dönüş değerleri aynı kalır. Birleştirme çağrısı: `_ff("-f", "concat", "-safe", "0", "-i", liste.resolve(), "-map", "0:v", "-c", "copy", cikti.resolve())`; liste satırları `yamala` içindeki biçimdedir. Birleştirme sonrası `_zaman_denetle(_probe(cikti)[1], b - a)` yalnız birden çok bölüm varken çalışır.
*   `main` başında `_tarayici_sayisi()` denetimi.
*   `_paketle` kaldırılır; `_kaynak_ozeti(kok)` ve `paketi_al(kok=None)` eklenir, beş çağrı yenilenir. İmza `paketi_al(kok: Path | None = None)` olur (`None` ise çağrı anındaki `PROJE_KOKU`); kaynak, `public` ve `.gecici/paket` yollarının hepsi `kok` altındadır, böylece test gerçek önbelleğe yazmaz. `remotion bundle` çağrısı testte değiştirilebilsin diye mevcut `_remotion` fonksiyonundan geçer.

#### 2. `araclar/gorsel_denetle.py` (Modify)

*   `_paketle_doku` kaldırılır, çağrısı `parca.paketi_al()` olur, `ParcaHata` `DenetimHata`ya çevrilir. Boşa çıkan `CLI` sabiti silinir. `main` başında, `gecici_kl` açılmadan önce `parca._tarayici_sayisi()` kendi `try/except parca.ParcaHata` bloğunda çağrılır; hata `HATA: ...` olarak yazılır ve 1 döndürülür.

#### 3. `araclar/gorsel_denetle.mjs` (Modify)

*   Kare toplama ikiye bölünür: `bosPortlar(n)`, `concurrency: 2`, `(process.env.VIDEO_TARAYICI ?? '').trim() === '1'` denetimi, `selectComposition` için de `bosPortlar(1)`, `Promise.allSettled` ve başarılı bütün sonuçlar için `cleanup()`.

#### 4. `araclar/storyboard.py` (Modify)

*   İki `parca._paketle(kl)` çağrısı `parca.paketi_al()` olur; `--concurrency=6` 4 olur. `main` içinde, mevcut `try` bloğunun başında ve `.gecici` açılmadan önce, `iskelet` dışındaki komutlarda `parca._tarayici_sayisi()` çağrılır (`ParcaHata` zaten yakalanıyor).

#### 5. `remotion.config.ts` (Modify)

*   `setConcurrency(4)` ve nedenini anlatan tek satır yorum.

#### 6. `araclar/ses_tasarim.py` (Modify)

*   `_master_isle` içindeki yinelenen ölçümler kaldırılır.

#### 7. `araclar/testleri_kos.py` (Create), `package.json` (Modify)

*   Paralel test çalıştırıcı ve `test` komutu.

#### 8. Testler: `araclar/test_paket.py`, `araclar/test_testleri_kos.py` (Create), `araclar/test_parca.py`, `araclar/test_ses_tasarim.py` (Modify)

*   `test_paket.py` (geçici `kok` klasöründe, `_remotion` taklit edilerek): içerik değişince özet değişir; `public/ses` değişince değişmez; dizin bağlantısının içindeki değişiklik görülür (bağlantı `cmd /c mklink /J` ile kurulur, Windows dışında atlanır); ikinci çağrı üretim yapmaz; kaynak paketleme sırasında bir kez değişince ikinci deneme başarılı olur, iki kez değişince `ParcaHata` verilir; `index.html` olmayan bozuk klasör yenilenir; 24 saatten eski paket ve yarım klasörler silinir, yeniler kalır.
*   `test_parca.py`: `_bolumler` için 1, 59, 60, 119, 120, 432 ve 1284 kare ile sıfırdan başlamayan aralıklar; `_bos_portlar` için ayrı numaralar; `VIDEO_TARAYICI` için geçerli, boş ve geçersiz değerler, geçersiz değerde `parca.main`, `gorsel_denetle.main` ve `storyboard.main` fonksiyonlarının 1 döndürüp klasör açmadığı; `_remotion` taklit edilerek çok bölümlü `_parca_render` için doğru birleşme, akış alanı uyuşmazlığının ve bir bölümdeki hatanın `ParcaHata` vermesi; `_iz_render` için alt klasörlerden sıralı toplama ve eksik karenin reddi. Test sınıfları `VIDEO_TARAYICI` değişkenini kendileri belirler.
*   `test_testleri_kos.py` (geçici klasördeki küçük test dosyalarıyla): geçen, kalan ve 0 test içeren `.py`; geçen `.mjs`; test dosyası olmayan klasör; `sure=1` ile zaman aşımı.
*   `test_ses_tasarim.py`: `_master_isle` içinde `lufs_olc` çağrı sayısının tur sayısı + 2 olduğu (ilk hizalama ve döngü öncesi birer kez, sonra tur başına bir kez).
*   `gorsel_denetle.mjs` bölmesi için birim testi yazılmaz; bölünmüş ve bölünmemiş `olcum.json` doğrulama planında karşılaştırılır.

#### 9. `KULLANIM.md` (Modify)

*   "Render ve düzeltme" bölümüne iki cümle: `VIDEO_TARAYICI` (1-4, varsayılan 4; bellek yetmezse düşür) ve `.gecici/paket/` önbelleği (şüphede silinebilir).

### Görev sırası

*   **Görev A** (madde 1, 2, 3, 4, 5, 9 ve 8'in `test_paket.py`, `test_parca.py` kısmı): render ve paket. Ara denetim: `test_paket.py`, `test_parca.py`, `test_gorsel_denetle.py`, `test_storyboard.py`.
*   **Görev B** (madde 6, 7 ve 8'in `test_testleri_kos.py`, `test_ses_tasarim.py` kısmı): ses ve test çalıştırıcı. Ara denetim: bu iki test dosyası.

İki görev ortak dosyaya yazmaz.

### Verification Plan

1.  `npm test` ve `npm run tip` geçer; test sayısı bugünkünden az değildir (17 dosya, yeni testler hariç).
2.  `parca.py tam ornek --hedef <geçici kopya>` `.gecici/paket/` yokken bir kez, sonra bir kez daha çalıştırılır. İlki en çok 85, ikincisi en çok 75 saniye sürer ve ikincisinde `.gecici/paket/` içindeki klasör sayısı artmaz. `--hedef` MP4'ün yolunu değiştirir, iz de o MP4'ün yanına yazılır; denetim raporu her durumda `cikti/denetim/ornek/` klasörüne gider.
3.  `hayalet` ya da `ornek` videosundan bir bölüm birleşim yerini ortalayan 36 kare `remotion render --sequence --image-format=png` ile kaynak olarak çizilir; yeni MP4 ve tek tarayıcıyla (`VIDEO_TARAYICI=1`) üretilen MP4 bunlarla numpy kullanılarak karşılaştırılır; ortalama PSNR tek parça renderdan en çok 0,2 dB düşüktür. Bölüm birleşim yerlerindeki kareler gözle bakılır.
4.  `parca.py sahne ornek 2 --hedef <2. adımda üretilen MP4>` parça dışındaki kareleri değiştirmeden tamamlanır.
5.  `node araclar/gorsel_denetle.mjs <paket> ornek <geçici> 5` çıktısındaki `olcum.json`, `VIDEO_TARAYICI=1` iken ve değilken bayt bayt aynıdır. Denetçinin `ornek` için yazdığı `bulgular.json` değişiklik öncesiyle aynıdır.
6.  10 yayın videosunun ve `ornek` videosunun miksi `ses_tasarim.py <ad> --cikti <geçici> --ses seslendirme/<ad>.wav` ile (seslendirmesi olmayanda `--ses` verilmez) geçici klasöre üretilir ve `public/ses/miks/` içindekilerle bayt bayt karşılaştırılır. Değişiklikten önce de aynı çıkmayan bir miks varsa karşılaştırma eski kodun çıktısıyla yapılır.
7.  `cikti/*.mp4` dosyalarının özetleri iş öncesi ve sonrası aynıdır.
