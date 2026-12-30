# An sistemi: tek satırla görüntü ve ses vuruşu

*   **Author:** enesugurluu (taslak: Claude)
*   **Status:** Implemented
*   **Date:** 2026-12-30

--------------------------------------------------------------------------------

## Overview

Video motoru dikey kısa videoları (1080×1920, 30 fps) koddan üretir. Görüntüyü Remotion, sesi Python çizer. Bu tasarım motora **an** kavramını ekler. An, videonun izleyiciyi yakalaması gereken noktasıdır: bir çarpma, bir ifşa, bir kopuş. Kullanıcı `ses.json` dosyasına tek satır yazar; motor aynı satırdan hem ekran hareketini hem katmanlı ses efektini hem de müziğin o andaki davranışını üretir.

Tasarım ayrıca sahne içinde kullanılacak dört yeni hareket bileşeni ve bir ritim raporu ekler. Kullanım yeri Kupür kanalının Reels, Shorts ve TikTok videolarıdır.

Terimler:

- **Sahne zamanı:** `Video.tsx` içindeki saniye. `ses.json` da bu zamanı kullanır.
- **Video zamanı:** Bitmiş videodaki saniye. `esitleme.json` içindeki `capa` çiftleri sahne zamanını video zamanına çevirir; `src/kit/zaman.tsx` görüntüde, `araclar/esitle.py` seste aynı kuralı uygular.
- **Eski videolar:** `araclar/ses_tasarim.py` içindeki `ESKI_VIDEOLAR` listesindeki 10 video.
- **Seslendirme:** Anlatıcı kaydı. `ses_tasarim.py` komutuna `--ses` ile verilir.
- **Kanca:** Videonun ilk sahnesinin yerine geçen deneme açılışı (`kancalar.tsx`). Efektleri `ses.kanca.json` dosyasındadır; yapısı `{"<kanca adı>": [olay, ...]}` biçimindedir ve zamanlar videonun başından sayılır.
- **Eşitleme:** Seslendirmeli videoda `araclar/esitle.py <ad>` komutu `ses.json` dosyasını okur, zamanları video zamanına çevirir ve `ses.esit.json` dosyasını yazar. Miks bu dosya varsa onu, yoksa `ses.json` dosyasını kullanır. Eşitleme çalıştırılmayan videolarda `capa` birebirdir, yani iki zaman aynıdır.
- **Müzik kanalı, efekt kanalı, an kanalı:** Miks öncesi ayrı tutulan stereo sesler. An kanalı bu tasarımla eklenir.
- **Earshot:** Bilgisayarda `.venv-earshot` ortamında kurulu, internetsiz çalışan ses üretme paketi (Python, MIT). Kayıtlar önceden üretilip `public/ses/earshot/` klasörüne konur; miks yalnız hazır dosyaları okur.

### Bu tasarımın dayandığı mevcut parçalar

| Parça | Bugünkü davranışı |
|---|---|
| `Zaman` (`src/kit/zaman.tsx`) | Bütün videoyu sarar; `capa` ile uzatılan bölümde içeriği yavaşlatır. |
| `Sahne` (`src/kit/bilesen.tsx`) | `bas` ve `son` arasında çocuklarını çizer; zemin rengini doldurur. |
| `useSn()` (`src/kit/temel.ts`) | Sahnenin başından geçen sahne zamanını verir; uzatılan bölümde yavaş ilerler. |
| `sarsinti()`, `KesikGecis`, `Gren`, `Yazi` (`src/kit/bilesen.tsx`) | Sırasıyla titreşim, eğik levhayla geçiş, bütün videonun üstündeki film greni ve ana hareketli yazı. `Yazi`nin `gir` alanı giriş hareketini seçer (`carp`, `maske`, `genisle` bunlardandır). |
| `ses.json` olayları | `efekt`: çalacak ses; `db`: seviye eki; `hiza: "tepe"`: sesin en güçlü yeri `t` anına gelsin. `yazi`: hareketli yazının türü, `araclar/yazi_ses.py` onu efektlere açar; `sure`: o hareketin süresi. |
| `sus` (`ses.json`) | Kodla üretilen müziğin elle yazılan sessiz aralıkları. |
| Efekt kaynağı (`ses.json`, `efektKaynak`) | `earshot` ya da `kutuphane`. Yeni videolarda `earshot`, eski videolarda `kutuphane` varsayılandır. |
| `_seyrelt` (`ses_tasarim.py`) | Yalnız seslendirme varken çalışır. `KONUSMALI_DB` tablosundaki ek seviyeyi uygular (ör. `vurus` −2 dB), tabloda `None` olanı atar, 0,9 saniyeden yakın olanların önemlisini bırakır. |
| `_seslendirme_ducking_uygula` (`ses_tasarim.py`) | Konuşma yüksekliğini izleyen bir zarfla müziği en çok 9, efekti en çok 8 dB kısar; `(müzik, efekt)` döndürür. |
| `araclar/ses_olc.py` | Bitmiş mikste her efektin planlanan anda olup olmadığını (`plan_uyumu`) ve görüntüdeki değişimle uyumunu (`gorsel_uyum`) ölçer. |
| Görsel denetçi (`npm run denetle`) | Çizilen karelerdeki yazı ve dikdörtgenleri ölçer. Kusur en az 0,5 saniye sürerse bildirir; yazı ekran kenarına 16 pikselden yakınsa uyarır. Güvenli alan soldan 84 pikselde başlar. |
| Paket önbelleği (`araclar/parca.py`) | Render paketi, `src` içindeki dosyaların özeti değişince yeniden kurulur. |

### Komutlar

| Komut | İşi |
|---|---|
| `npm run ses -- <ad>` | Yalnız miks WAV dosyasını üretir. Seslendirme için `--ses seslendirme/<ad>.wav` eklenir. |
| `npm run parca -- tam <ad>` | Videoyu baştan çizer ve miksi ekler. |
| `npm run parca -- ses <ad>` | Bitmiş MP4'ün yalnız sesini değiştirir. |
| `npm run efekt -- --yalniz <ad>` | Tarifteki bir efektin kayıtlarını üretir; `--denetle` tarif ile dosyaları karşılaştırır. |
| `npm run denetle -- <ad>` | Görsel denetçiyi çalıştırır. |
| `npm run tip`, `npm test` | TypeScript tip denetimi; bütün testler. |

## The Problem

Son üretilen `muhur` videosunun karelerinden ve koddan görülenler:

1. **Açılış durağan.** İlk 2,38 saniyede başlık ve arma sabit durur; yalnız %7'lik yavaş bir yakınlaşma vardır. `kuvoz` videosunun ilk 1 saniyesi de böyledir.
2. **Vuruş anı zayıf.** Motorda vuruş için yalnız `sarsinti()` vardır. Yakınlaşma, parlama, hız çizgisi ve parça saçılması yoktur. Sahne geçişleri ya sert kesme ya da hep aynı `KesikGecis` levhasıdır.
3. **Efektler sesin altında kayboluyor.** Seslendirme varken bütün efektler 8 dB kısılır, `vurus` ve `damga` 2 dB daha kısılır, birbirine 0,9 saniyeden yakın olanların yalnız biri kalır. Her olay tek katmanlıdır.
4. **Müzik olaya tepki vermiyor.** Efekt anında en çok 4 dB kısılır. Büyük andan önce kendiliğinden gelen bir gerilim yoktur.
5. **Ses ile görüntü ayrı yerlere yazılıyor.** Aynı an hem `Video.tsx` hem `ses.json` içinde elle tutulur.
6. **Hazır yetenek kullanılmıyor.** Derinlikli kamera, nesneyle geçiş ve baskı görünümü hiçbir yayın videosunda yok. Bu yüzden yeni yetenek tek satırla açılmalı ve eksikliği raporda görünmelidir.

## Goals

*   `ses.json` içindeki tek `an` satırı hem görüntüyü hem sesi üretir; ikisi için ayrıca kod yazılmaz.
*   Altı an türü vardır: `carpma`, `savurma`, `ifsa`, `deklansor`, `yarik`, `nabiz`.
*   Seslendirme ve müzik eşitlenince (`capa` ile süre uzayınca) anın görüntüsü ile sesi arasındaki fark en çok 1 kare (33 ms) olur. Efektin iç hızı uzatmadan etkilenmez.
*   `carpma`, `ifsa` ve `yarik` anının 0,03 saniye öncesiyle 0,07 saniye sonrası arasında an kanalının RMS değeri, müziğin andan önceki, kısılmamış RMS değerinden en az 6 dB yüksektir. Aynı koşul iki kanal da 180 Hz üstünü geçiren süzgeçten geçirilince sağlanır; bu, telefon hoparlörünün yaklaşık karşılığıdır.
*   İçinde `an` olmayan bütün videoların görüntüsü ve miksi değişmez. Eski 10 videonun ve `ornek` videosunun miksi bayt bayt aynı kalır.
*   Kupür'ün görsel dili korunur: mürekkep, kâğıt ve tek vurgu rengi; −12 derece kesik; düz kâğıt parçaları.
*   Yanıp sönme güvenlidir: iki an arasında video zamanında en az 0,6 saniye vardır; üç parlama 1,2 saniyeden kısa sürede olamaz.

## Non-Goals

*   Eski 10 videonun ve `muhur` videosunun koduna, sesine ya da MP4'üne dokunulmaz.
*   Yeni müzik üretimi, seslendirme değişikliği ve indirme yapılmaz. Yeni sesler, bilgisayarda kurulu Earshot paketinden üretilir.
*   Kesmeleri müziğin vuruşuna oturtmak kapsam dışıdır. Kesme zamanını anlatıcının sözü belirler.
*   Storyboard (kod yazmadan önce sahneleri durağan kare olarak gösteren ayrı kompozisyon) anları çizmez; `Sahne` bileşenini kullanmadığı için bu kendiliğinden böyledir.
*   Mevcut efekt adlarının (`vurus`, `whoosh` ve öbürleri) sesi, seviyesi ve seyreltme kuralı değişmez.
*   `sus` alanının yalnız kodla üretilen müzikte çalışması değişmez.
*   GitHub'a gönderme bu işin parçası değildir.

## Open Questions

*   **Son denetim turu:** Hazırlık aşamasının ikinci turundaki bulgular belgeye işlendi, ama kural gereği üçüncü kez denetlenmedi.
*   **Kancada aralık:** Kancanın son anı ile ikinci sahnenin ilk anı 0,6 saniyeden yakınsa Studio ikisini de çizer. Miks bu durumda hata verdiği için yayına çıkamaz.
*   **Seslerin güzelliği:** Ölçüm bir sesin iyi duyulduğunu göstermez. Deneme videosunu kullanıcı dinler; beğenmediği katmanın `araclar/earshot_tarif.json` içindeki `ses` alanı değiştirilir. Uygulamayı engellemez.

## Critical User Journeys (CUJs)

### CUJ 1: Yeni videoya vuruş eklemek

*   **Given**: Kullanıcının `src/videolar/<ad>/` klasöründe çalışan bir videosu vardır.
*   **When**: `ses.json` içindeki `olaylar` listesine `{"t": 2.38, "an": "carpma"}` satırını ekler, varsa seslendirme eşitlemesini yeniler (`araclar/esitle.py <ad>`), miksi üretir (`npm run ses -- <ad>`) ve videoyu çizer (`npm run parca -- tam <ad>`).
*   **Then**: 2,38. saniyede ekran kısa süre yakınlaşır, sarsılır, parlar; hız çizgileri ve kâğıt parçaları çıkar. Aynı anda müzik 6 dB kısılıp geri gelir, üç katmanlı vuruş duyulur. Müzik hiç susmaz. `Video.tsx` değişmemiştir.

### CUJ 2: Sahne değişimini savurmayla bağlamak

*   **Given**: Bir sahne 13,62. saniyede biter, sonraki orada başlar.
*   **When**: Kullanıcı `{"t": 13.62, "an": "savurma", "yon": 1}` yazar.
*   **Then**: Eski sahne zeminiyle birlikte hızlanıp bulanıklaşarak soldan çıkar; en çok birkaç kare süren mürekkep rengi boşlukta yatay çizgiler akar; yeni sahne sağdan gelip oturur. Savurma sesi sağdan sola geçer ve en güçlü yeri kesme anındadır.

### CUJ 3: Yanlış satır

*   **Given**: Kullanıcı `{"t": 3, "an": "patlama"}` ya da birbirine 0,2 saniye uzak iki an yazar.
*   **When**: `npm run ses -- <ad>` çalıştırır.
*   **Then**: Komut 1 koduyla biter. Mesaj olayın sırasını, yanlış değeri ve geçerli değerleri söyler. Miks dosyası yazılmaz.

### CUJ 4: Eşitlemeyi unutmak

*   **Given**: Seslendirmeli videoda `ses.esit.json` vardır. Kullanıcı `ses.json` içindeki bir anı değiştirir ama `esitle.py` çalıştırmaz.
*   **When**: Miksi üretir.
*   **Then**: Komut hata verir ve `araclar/esitle.py <ad>` çalıştırılmasını söyler. Görüntü yeni, ses eski anla kalmaz.

### CUJ 5: Videonun ritmini görmek

*   **Given**: Videonun sahneleri ve `ses.json` dosyası hazırdır.
*   **When**: `npm run ritim -- <ad>` çalıştırır.
*   **Then**: İlk anın zamanını, en uzun olaysız aralığı ve an sayısını görür. Eşik aşılırsa öneri yazılır; komut yine 0 koduyla biter.

## Technical Plan (Architecture)

```text
                     src/videolar/<ad>/ses.json
                     {"t": 2.38, "an": "carpma"}
                       |                      |
          (görüntü)    v                      v    (ses)
   Root.tsx: AnBaglami.Provider         esitle.py: t -> video zamanı
                       |                      |
   bilesen.tsx: Sahne -> AnSarmal       ses_tasarim.plan_oku -> an_ses.ac
                       |                      |  (katmanlara açılır)
   an-hesap.ts: anHali(d, an)           an kanalı + müzik davranışı
                       |                      |
                       +------ MP4 -----------+
```

### Olay biçimi

`ses.json` ve `ses.kanca.json` içindeki olaylar bugün `efekt` ya da `yazi` alanı taşır. Üçüncü biçim eklenir:

| Alan | Zorunlu | Değer |
|---|---|---|
| `t` | evet | Anın sahne zamanı, saniye. 0 ya da büyük. |
| `an` | evet | `carpma`, `savurma`, `ifsa`, `deklansor`, `yarik`, `nabiz` |
| `guc` | hayır | 0,3 ile 1,5 arası; varsayılan 1. Hareketi doğru orantılı büyütür, sese `20·log10(guc)` dB ekler. |
| `yon` | hayır | 1 (içerik sola akar) ya da −1; varsayılan 1. Yalnız `savurma` kullanır. |
| `renk` | hayır | `src/kit/temel.ts` içindeki `R` tablosunun adı (`kirmizi`, `sari`, `mavi`, `nane`, `kagit`, `murekkep`, `komur`, `gri`); varsayılan `kirmizi`. Yalnız görüntü kullanır. |

`an` ile `efekt`, `yazi`, `hiza`, `db` ya da `sure` aynı olayda yazılamaz. `ifsa` için `t` en az 1,5 olmalıdır, çünkü hazırlığı 1,5 saniye önce başlar. `renk` tabloda yoksa ya da `yon` `savurma` dışındaki bir anda yazıldıysa hata verilir. `t`, videonun `sureSn` değerini aşamaz. `ifsa` sınırı ve iki an arasındaki 0,6 saniye video zamanında, 1e−6 payla ölçülür. Doğrulamayı `an_ses.dogrula(olaylar, sure_sn, cevir=None)` yapar. Bu fonksiyon hem `esitle.py` içinde hem `plan_oku` içinde, `yazi` olayları açılmadan önce çağrılır. `esitle.py` çevirme fonksiyonu `m`'yi `cevir` olarak verir; `plan_oku` listesi zaten video zamanındadır. `ifsa` ve aralık sınırı iki yerde de video zamanında ölçülür; böylece hatadaki sıra numarası dosyadakiyle aynıdır. `yazi_ses.ac` da `an` taşıyan bir `yazi` olayını reddeder. TypeScript tarafı videoyu durdurmaz: `an-hesap.ts` içindeki `gecerliAnlar`, tanımadığı tür ve rengi ve bir öncekine 0,6 saniyeden yakın anı çizmez, konsola uyarı yazar. Böylece Remotion Studio önizlemesinde de parlama sınırı aşılmaz.

### An türleri

`d`, videonun o anki zamanı eksi anın video zamanıdır (saniye). `g`, `guc` değeridir.

| Tür | Ne zaman kullanılır | Pencere (`d`) | Görüntü | Ses katmanları | Müzik |
|---|---|---|---|---|---|
| `carpma` | Kanca, sonuç, büyük sözcük | 0 … 0,45 | Yakınlaşma, sarsıntı, parlama, hız çizgileri, kâğıt parçaları | `catirti` +1,5 dB, `darbe` +3, `alt_dusus` +1 | Öncesinde değişmez; anda 6 dB kısılır, 0,5 sn'de döner |
| `savurma` | Sahne değişimi | −0,17 … 0,25 | Yatay savrulma, yatay bulanıklık, yatay çizgiler | `savur` −1, tepesi `t` anında, soldan sağa ya da sağdan sola | değişmez |
| `ifsa` | Videonun en büyük anı; bir kez | −1,5 … 0,6 | Hazırlıkta yavaş yakınlaşma ve kararma; anda 1,4 kat güçlü `carpma` | `gerilim` −3 (tepesi `t` − 0,05), `braam` −2, `catirti` +0,5, `alt_dusus` +2 | Hazırlıkta bası incelir ama müzik çalmayı sürdürür; anda bas geri gelir, sonra `carpma` gibi döner |
| `deklansor` | Belge, fotoğraf, kanıt | 0 … 0,35 | Beyaz parlama, vizör köşeleri, küçük yakınlaşma | `deklansor` 0, `catirti` −10 | değişmez |
| `yarik` | Ters köşe, çelişki | 0 … 0,45 | Ekran −12 derecelik çizgiden ikiye ayrılır, arada `renk` görünür, sonra kapanır | `yirt` +3, `catirti` 0, `darbe` +3 | değişmez |
| `nabiz` | Gerilim, bekleyiş | 0 … 1,1 | 0 ve 0,28 saniyede iki kısa yakınlaşma ve kenar kararması | `kalp` 0; `tok` −8, anda ve 0,28 sn sonra | değişmez |

### Görüntü hesabı

`src/kit/an-hesap.ts` Remotion'dan bağımsızdır; bu sayede Node testiyle denenir. `src/kit/derinlik-hesap.ts` ve `src/kit/gecis-hesap.ts` aynı düzendedir. Ana fonksiyon:

```ts
export type AnTuru = 'carpma' | 'savurma' | 'ifsa' | 'deklansor' | 'yarik' | 'nabiz';
export type An = {t: number; an: AnTuru; guc?: number; yon?: 1 | -1; renk?: string};
export type AnHali = {
  olcek: number; x: number; y: number; r: number;   // içeriğin dönüşümü (ekran ortasına göre)
  bulanik: number;                                   // yatay bulanıklık, piksel
  parlama: number; karartma: number;                 // 0..1
  isin: number; parca: number; akis: number;         // hız çizgisi, kâğıt parçası, yatay çizgi: 0..1 ilerleme; -1 çizilmez
  vizor: number; yarik: number;                      // vizör saydamlığı 0..1; yarık açıklığı, piksel
};
export const PENCERE: Record<AnTuru, [number, number]>;
export const anHali: (d: number, a: An) => AnHali | null;   // pencere dışında null
```

Formüller (`exp`, doğal üstel; `sinir`, 0..1 arasına sıkıştırma):

- `carpma`: `olcek = 1 + 0,10·g·exp(−9d)`. `x = 26·g·exp(−12d)·sin(95d)`, `y = 26·g·exp(−12d)·cos(80d)`, `r = 1,2·g·exp(−12d)·sin(70d)` derece. `parlama = 0,85` (`d < 0,05`), sonra doğrusal inip `d = 0,12` saniyede 0 olur. `isin = d / 0,30`; `d ≥ 0,30` saniyede −1 olur, yani çizgi kaybolur. `parca = d / 0,45`; `d ≥ 0,45` saniyede −1 olur. Ölçek sarsıntıdan yavaş söndüğü için kenarda boşluk açılmaz.
- `savurma`: `d < 0` iken `q = ((d + 0,17) / 0,17)³`, `x = −yon·q·1080`. `d ≥ 0` iken `q = (1 − d / 0,25)³`, `x = +yon·q·1080`. İkisinde de `bulanik = 70·q`, `akis = q`. 1080 ekran genişliğidir. İki sahne hiçbir karede birlikte çizilmez, sırayla kayar. `guc` yalnız `bulanik` değerini çarpar.
- `ifsa`: `d < 0` iken `u = (d + 1,5) / 1,5`, `olcek = 1 + 0,08·g·u²`, `karartma = 0,55·u`. `d ≥ 0` iken `carpma` formülü `min(1,8, 1,4·g)` gücüyle kullanılır; `d ≥ 0,45` iken de aynı üstel formüller sürer (`anHali('carpma')` çağrılmaz, ortak iç fonksiyon kullanılır), `isin` ve `parca` −1'dir.
- `deklansor`: `parlama = 1` (`d < 0,067`), sonra doğrusal inip `d = 0,20` saniyede 0 olur. `olcek = 1 + 0,04·g·(1 − sinir(d / 0,35))`. `vizor = 1 − sinir((d − 0,25) / 0,10)`.
- `yarik`: açıklık `70·g` piksele ilk 0,04 saniyede çıkar, `d = 0,22` saniyeye kadar kalır, `d = 0,45` saniyede sıfırlanır (açılış doğrusaldır; kapanışta kalan açıklık `1 − E.cikis(u)` ile çarpılır. `E.cikis`, `src/kit/temel.ts` içindeki hızlı başlayıp yumuşayan eğridir, `u` kapanışın 0..1 ilerlemesidir).
- `nabiz`: `v(d) = exp(−10d) + (d ≥ 0,28 ise 0,7·exp(−10(d − 0,28)))`. `olcek = 1 + 0,035·g·v`, `karartma = 0,35·v`, en çok 0,5.

### Görüntünün çizilmesi

`src/kit/an.tsx` iki şey verir: `AnBaglami` (React bağlamı, `{anlar: An[]; kanca: An[] | null}`) ve `AnSarmal`. `src/kit/bilesen.tsx` içindeki `Sahne`, çocuklarını `AnSarmal` ile sarar. Böylece hiçbir `Video.tsx` değişmez ve sahnelerin üstündeki `KesikGecis` ile `Gren` etkilenmez.

`AnSarmal` özellikleri: `bas` ve `son` (sahnenin sahne zamanındaki sınırı), `zemin`, `children`. Çalışması:

1. Bağlamda bu sahnenin penceresine girebilecek an yoksa çocukları olduğu gibi döndürür; ek öğe üretmez. `an` kullanmayan videoların piksellerinin aynı kalması buna dayanır.
2. Varsa ama şu an hiçbiri etkin değilse aynı öğe ağacını dönüşümsüz çizer. İçerik ağaçta hep aynı yerdedir; `yarik` penceresinde yanına yalnız ikinci bir kopya eklenir.
3. Hangi anın hangi sahnede çizileceği: Karşılaştırma video zamanındadır. Bütün türler `bv ≤ tv < sv` olan sahnede çizilir; sınırdan sonraki `savurma` ve `ifsa`nın hazırlık bölümü ayrıca önceki sahneye taşar; böylece vuruşun kuyruğu sonraki sahneye sızmaz. Karşılaştırmalarda pay 1e−6'dır.
   Sahne sınırı tam kareye yuvarlandığı için `d` işareti sınır karesinde yanlış tarafta kalabilir. Bu yüzden sahnenin rolüne göre sıkıştırılır: an sahnenin bitişindeyse ya da sonrasındaysa (`t ≥ son − 1e−6`) `d = min(d, −0,001)`, başındaysa (`t ≤ bas + 1e−6`) `d = max(d, 0)`. Çıkan sahne giriş hareketini, giren sahne çıkış hareketini hiçbir karede çizmez. An sahnenin ortasındaysa `d` olduğu gibi kullanılır.
4. İki an birlikte etkinse içeriğin dönüşümü birleştirilir: ölçekler çarpılır, `x`, `y`, `r` toplanır, `bulanik` değerinin büyüğü, `yarik` değeri 0'dan büyük olan anların en sonuncusu ve onun rengi alınır. Karartma, çizgi, parça, vizör ve parlama her an için kendi rengi ve tohumuyla ayrı çizilir.

Zaman, `src/kit/zaman.tsx` içine eklenen `useVideoZamani(bas = 0)` kancasından gelir: `{sn, cevir}`. `AnSarmal`, `bas` olarak kendi sahnesinin başını verir. `sn` gerçek video saniyesidir, `cevir(t)` sahne zamanını video zamanına çevirir. `Zaman` dışında kullanılırsa `cevir` birim fonksiyondur ve `sn = bas + useSn()` alınır. `useSn()` tek başına yeterli değildir, çünkü uzatılan bölümde yavaşlar ve sönümlenmeyi de yavaşlatır.

Çizim sırası alttan üste: dönüştürülmüş içerik, karartma, yatay çizgiler, hız çizgileri, kâğıt parçaları, vizör köşeleri, parlama.

- **Zemin:** `Sahne` zemin rengini bugünkü gibi dışta boyar. `AnSarmal` içinde an olan sahnede zemin, dönüştürülen içeriğin arkasına bir kez daha konur ve onunla birlikte hareket eder. `savurma` penceresinde bu levhanın arkası `R.murekkep`, `yarik` penceresinde `renk` ile doldurulur; `yarik`ın iki yarısı da kendi zeminini taşıdığı için renk yalnız aralıkta görünür.
- **İçerik:** `transform: translate(...) rotate(...) scale(...)`, `transform-origin` ekran ortası.
- **Yatay bulanıklık:** SVG `feGaussianBlur stdDeviation="N 0"` süzgeci. CSS `blur()` her yöne bulanıklaştırdığı için uygun değildir. Yalnız `bulanik > 0,5` iken uygulanır. Süzgeç kimliği `useId()` ile benzersizdir; süzgeç bölgesi `x="-25%" width="150%"` olur, yoksa bulanıklık yanlardan kesilir. Zemin de bulanıklığın içindedir, bu yüzden kenar kararmaz.
- **Yarık:** Açıklık sıfırdan büyükken içerik iki kez çizilir; her kopya −12 derecelik çizginin bir yanına `clip-path` ile kesilir ve çizgiye dik yönde açıklığın yarısı kadar, çizgi boyunca da açıklığın yarısı kadar zıt yöne kayar. Aradaki boşluk böylece `yarik` piksel olur. Alttaki dolgu `renk` rengidir. Pencere 0,45 saniye, yani en çok 14 kare sürer. İkinci kopya `data-denetim="muaf"` taşır, yoksa denetçi her yazıyı iki kez sayar. Kopyadaki SVG `id` değerleri ilkiyle aynıdır; tanımları da aynı olduğu için tarayıcının ilkini kullanması sonucu değiştirmez. Kopyadaki resimler önbellekten gelir ve Remotion kareyi onlar yüklenmeden çekmez.
- **Renk seçimi:** Çizgi ve parçaların rengi `renk`tir. Sahnenin `zemin` rengi `renk` ile aynıysa `R.murekkep`, zemin de `R.murekkep` ise `R.kagit` kullanılır. Parlama rengi `R.kagit`tır; zemin `R.kagit` ise `renk`, o da `kagit` ise `R.murekkep` kullanılır.
- **Denetçi uyumu:** Çizgi, parça ve köşeler SVG `polygon` ya da `path` olarak çizilir. Görsel denetçi (`src/kit/denetim.tsx`) yalnız yazıları ve dikdörtgenleri ölçtüğü için bunlar sahte uyarı üretmez. 0,5 saniyeden kısa dönüşümler denetçinin kalıcılık eşiğinin altındadır. `ifsa` hazırlığında ölçek en çok 1,12'dir; güvenli alandaki (84 piksel) yazı kenardan 29 piksel içeride kalır, denetçinin sınırı 16 pikseldir.

Rastgelelik için `temel.ts` içindeki tohumlu `rast` kullanılır; tohum anın video zamanından (`tv`) türetilir. `Math.random` kullanılmaz.

### Anların görüntüye ulaşması

`src/Root.tsx` bugün `esitleme.json` ve `altyazi.json` dosyalarını `require.context` ile okur. Desene `ses.json` ve `ses.kanca.json` eklenir. `olaylar` içinden `an` alanı olanlar seçilir ve `AnBaglami` ile verilir. Görüntü `ses.json` dosyasını okur, `ses.esit.json` dosyasını okumaz, çünkü sahne zamanı gerekir. `src` klasöründeki her dosya paket önbelleğinin özetine zaten girdiği için `ses.json` değişince paket kendiliğinden yenilenir.

Kanca kompozisyonunda ses tarafı ilk sahnenin olaylarını kancanınkilerle değiştirir (`kancayi_uygula`). Görüntü aynı kuralı uygular: ilk sahne (`bas = 0`) kancanın anlarını ve `t ≥ son − 1e−6` olan asıl anları kullanır (ikinci sahnenin başındaki `savurma` ya da `ifsa` hazırlığı ilk sahnenin sonunda başladığı için); öbür sahneler asıl anları kullanır. Kancanın `ses.kanca.json` içinde kaydı yoksa asıl anlar geçerlidir. Kancanın olay zamanları **video zamanıdır**; ses tarafı onları bugün de çevirmeden kullanır. Bu yüzden görüntü, kanca anlarına `cevir` uygulamaz ve sahneye düşüp düşmediklerine `cevir(bas)` ve `cevir(son)` ile bakar. `ses.kanca.json` içinde kaydı olmayan kancada ses tarafı da asıl miksi kullanır (`parca.py` içindeki `_kanca_sesi`), yani iki taraf aynıdır. Kancanın `sure` alanı varsa açılış o süre sonunda asıl ilk sahneye döner; sesteki gibi, ilk sahnenin tamamında kancanın anları geçerli kalır. Renk seçiminde o karede gerçekten çizilen zemin (`kanca.zemin` ya da sahnenin zemini) kullanılır.

### Ses

`araclar/an_ses.py`, `yazi_ses.py` ile aynı düzendedir. `ac(olaylar)` her an olayını katman olaylarına çevirir:

```python
{"t": 2.38, "efekt": "catirti", "db": 1.5, "hiza": "tepe", "an": "carpma", "anT": 2.38}
{"t": 2.38, "efekt": "darbe", "db": 3.0, "hiza": "tepe", "an": "carpma", "anT": 2.38, "katman": True}
```

- `braam` ve `kalp` dışındaki katmanlar `"hiza": "tepe"` taşır: en güçlü yerleri aynı ana gelir. `braam` ve `kalp` anda başlar, çünkü yükselişleri sesin parçasıdır. `gerilim` için `t`, anın 0,05 saniye öncesidir; kuyruğu da 0,05 saniye olduğu için vuruşa boşluksuz bağlanır. `nabiz` içindeki ikinci `tok` için `t`, anın 0,28 saniye sonrasıdır.
- `anT`, anın video zamanıdır ve hiç kaymaz. `hiza` uygulanınca katmanın `t` değeri kaydın yükseliş süresi kadar geri gider; uzaklık ve görüntü uyumu bu yüzden `anT` ile hesaplanır.
- Her türün bir öncü katmanı vardır; öbürleri `"katman": True` taşır. Öncü katmanlar: `catirti` (`carpma`, `ifsa`), `savur`, `deklansor`, `yirt`, `kalp`. Bu işareti yalnız `ses_olc.py` okur: aynı andaki üç katmanı üç ayrı efekt saymamak için.
- `savurma` olayı ayrıca `"pan": [bas, son]` taşır: `yon = 1` için `[0.8, -0.8]`, `yon = −1` için tersi.

`esitle.py` an olaylarını açmaz; önce `dogrula` çağırır, sonra mevcut kodla yalnız `t` değerini video zamanına çevirir. Açma işi `plan_oku` içinde, video zamanında yapılır; böylece katman aralıkları (ör. 0,28 saniye) uzatmadan etkilenmez.

`plan_oku` değişiklikleri:

1. `yazi_ses.ac` çağrısından sonra `an_ses.ac` çağrılır. Kanca olayları da aynı yoldan geçer.
2. An varken efekt kaynağı `earshot` değilse hata verilir; yeni sesler yalnız oradadır.
3. `ses.esit.json` varsa eskimiş mi diye bakılır. İki dosyada da an yoksa denetim atlanır ve `esitleme.json` okunmaz. Denetim, kanca olayları listeye karışmadan önce ve kanca kullanılsa da kullanılmasa da yapılır. `ses.json` içindeki an olaylarının `t` değeri `esitleme.json` içindeki `capa` çiftleriyle video zamanına çevrilir (`esitle.genislet` önce uzatılan her bölümün başına ara çapa ekler, böylece bölümün ilk 0,5 saniyesi doğal hızda kalır; `zaman.tsx` aynı kuralı uygular. Sonra doğrusal aradeğer alınır) ve `ses.esit.json` içindeki an olaylarıyla sırayla karşılaştırılır. Sayı, tür, `guc` ya da `yon` farklıysa veya zaman farkı 2 ms'den büyükse hata verilir (CUJ 4). `esitle` modülü döngü olmasın diye fonksiyonun içinde içe aktarılır.
4. Dönen sözlüğe `anlar` eklenir: açılmadan önceki, video zamanındaki an listesi.

`_seyrelt` değişiklikleri: `an` taşıyan olaylar her zaman kalır ve `KONUSMALI_DB` eklemesi almaz. Bir anın `anT` değerine 0,9 saniyeden yakın sıradan efektler atılır. `an` yoksa fonksiyonun sonucu bugünküyle aynıdır.

`_olaylari_yerlestir` değişiklikleri: Kaynak `earshot` ise geçerli adlar `EFEKT_ADLARI` ile katalogdaki adların birleşimidir. `pan` varsa ses `ses_efekt.pan_uygula` ile, sesin başından sonuna doğrusal giden değerle konumlanır. Bu fonksiyon hazırdır, her örnek için ayrı değer alabilir ve sabit güç kuralını kullanır; `ses_efekt.py` değişmez.

`main` içindeki miks sırası, yalnız `anlar` boş değilse değişir:

1. Sıradan efektler ve an efektleri iki ayrı kanala yerleştirilir. Bunu `efekt_kanallari(plan, toplam_ornek) -> (efekt, an | None)` yapar: `_olaylari_yerlestir` önce sıradan olaylarla, an varsa ikinci kez an katmanlarıyla çağrılır. `ses_olc.py` da aynı fonksiyonu kullanır ve iki kanalı toplar; böylece kayıt seçimi mikstekiyle aynı olur. An katmanlarının hepsi katalogdaki hazır kayıtlardır, rastgele üretim kullanmaz.
2. Müziğe `an_ses.muzik_isle(muzik, anlar, sr)` uygulanır:
   - Susma yoktur. Kullanıcı `muhur` videosunda ters köşe öncesi müzik susturmayı kesinti gibi duymuş ve kaldırtmıştır; motor da kendiliğinden susturma üretmez.
   - Kısma: `carpma` ve `ifsa` anında kazanç 4 ms'de 0 dB'den −6 dB'ye iner.
   - Geri dönüş: Aynı iki türde kazanç −6 dB'den 0 dB'ye 0,5 saniyede doğrusal (dB) çıkar.
   - Bas incelmesi: `ifsa` hazırlığında müzik ile 300 Hz üstü geçiren kopyası arasında 0'dan 1'e doğrusal geçiş yapılır; andan sonraki 4 ms'de doğrusal olarak asıl müziğe dönülür; böylece tıklama oluşmaz.
   - Çakışma: Yakın anların etkileri üst üste gelirse her örnekte kazançların en küçüğü, bas incelmesinde geçiş oranının en büyüğü alınır. Videonun başından önceye düşen bölüm kesilir.
   - Müzik hazır WAV da olsa kodla üretilmiş de olsa aynı işlem uygulanır.
3. `_efekt_ducking_uygula` sıradan efekt ve an kanalının toplamıyla çalışır.
4. Seslendirme varsa sıradan efektler bugünkü gibi 8 dB kısılır. An kanalı en çok 3 dB kısılır. Vuruş kısa sürdüğü için süzgeçle inceltilmez; konuşmayı örtüp örtmediği aşağıdaki ölçümlerle denetlenir.
5. `an_ses.one_cikma(an_kanali, ham_muzik, anlar, sr)` `anT − 0,03` ile `anT + 0,07` arasındaki 100 ms'de an kanalının RMS değerinin müzikten kaç dB yüksek olduğunu ölçer: bir tam bantta, bir de 180 Hz üstünü geçiren süzgeçten sonra. An kanalı, konuşma kısması uygulanmış son hâlidir. `ham_muzik`, hiçbir kısma uygulanmamış müziktir ve anın 1,0 ile 0,3 saniye öncesinden alınır (an 1 saniyeden erkense ya da bu aralık −45 dBFS'den sessizse bütün müzikten); böylece ölçüm kendini iyi göstermez. `main` her an için bir satır yazar. `carpma`, `ifsa` ya da `yarik` için sonuç `6 + 20·log10(min(guc, 1))` dB'nin altındaysa satır `UYARI` ile başlar.
   `_netlik_yaz` çağrısına efekt olarak iki efekt kanalının toplamı verilir; an kanalının konuşmayı örtüp örtmediği raporda görünür.
6. Kanallar toplanır ve `_master_isle` aynı şekilde uygulanır (−14 LUFS, en çok −1,2 dBTP).

`_seslendirme_ducking_uygula` imzasına isteğe bağlı `an_kanali=None` eklenir ve verilmişse üçüncü değer olarak döner.

### Uygulama sözleşmeleri: ses

- `dogrula(olaylar, sure_sn, cevir=None) -> None`: Önce ham değerlere bakar: `t` sayı mı, `0 ≤ t ≤ sure_sn` mi (pay 1e−6; `esitle.py` burada sahne süresini verir). Ancak bundan sonra `cevir` uygulanır, çünkü `np.interp` aralık dışını sessizce uca çeker. Yalnız `an` taşıyan olaylara bakar. Tanımadığı anahtarı, `bool` değeri ve sonlu olmayan sayıyı reddeder; `yon` için yalnız 1 ve −1 geçerlidir (1.0 da olur). Aralık denetiminden önce anları `t` değerine göre sıralar; hata iletisinde dosyadaki sıra numarasını yazar.
- `AN_SESLER: dict[str, list[tuple[float, str, float, bool, bool]]]`: `(anın kaç saniye sonrası, efekt, dB, tepe hizası, öncü mü)`. Anahtarlar satır başında, çift tırnakla yazılır; `test_an.mjs` onları metinden okur. `20·log10(guc)` bütün katmanlara eklenir.
- `ac(olaylar) -> list[dict]`: Doğrulanmış listeyi açar; an olmayan olayları olduğu gibi ve aynı sırada bırakır.
- `muzik_isle(muzik, anlar, sr)`: Rampalar doğrusaldır. Kazanç `t` anına kadar 1'dir (0 dB), `t + 0,004` saniyede −6 dB'ye iner ve oradan 0,5 saniyede 0 dB'ye çıkar. `ifsa` bas incelmesinde geçiş oranı `t − 1,5` ile `t` arasında 0'dan 1'e çıkar, `t + 0,004` saniyede 0'a döner. Süzgeç `ses_ortak.biquad_highpass(300, sr, q=0.70710678)` olur ve `biquad_uygula` ile uygulanır.
- `one_cikma(an_kanali, ham_muzik, anlar, sr) -> list[dict]`: Her an için `{"t", "an", "tam_db", "telefon_db", "yeterli"}`. RMS, iki kanal birlikte `sqrt(mean(x²))` ile hesaplanır, tabanı 1e−12'dir. 180 Hz süzgeci varsayılan Q ile `biquad_highpass(180, sr)` art arda iki kez uygulanarak elde edilir. −45 dBFS kuralı her bantta ayrı uygulanır. Pencere dosyanın dışına taşarsa kırpılır. Referans RMS bütün müzikte de −45 dBFS altındaysa −45 dBFS alınır. `yeterli`, iki değerin de eşiği geçmesidir; eşik aranmayan türlerde `True` olur. `main` satırı: `An carpma 2.38 sn: müzikten +11.2 dB (telefon +9.0 dB)`; yetersizse başına `UYARI: ` gelir. Çıkış kodu değişmez.
- `plan_oku` sözlüğüne `video_id` ve `anlar` eklenir. `anlar`, açılmamış an olaylarının listesidir. İmza: `efekt_kanallari(plan, toplam_ornek, sr=ORNEK_HIZI)`.
- `ses_olc.py`: Süzme ve `anT` seçimi yalnız çağrı noktasında yapılır: `plan_uyumu` için `katman` taşımayan olaylar, `gorsel_uyum` için aynı liste ama `t` yerine `anT` konmuş kopyası verilir. Fonksiyonların içi değişmez.

### Uygulama sözleşmeleri: görüntü

`an-hesap.ts`, `temel.ts` dosyasını içe aktarmaz; o dosya CSS ve Remotion yüklediği için Node testini çökertir. `cikis` eğrisini (`x ≥ 1 ise 1, değilse 1 − 2^(−10x)`), `sinir` fonksiyonunu ve renk adları listesini kendisi tanımlar. Node 22.18 ve üstü `.ts` dosyasını doğrudan içe aktarır; `test_derinlik.mjs` bugün böyle çalışır, test koşucusu değişmez. Pencereler başta kapalı, sonda açıktır.

- `type AnV = An & {tv: number}`: `tv`, anın video zamanıdır. Aşağıdaki iki fonksiyondan sonra kimse `t` değerini yeniden çevirmez.
- `gecerliAnlar(anlar: An[], cevir: (t: number) => number): {anlar: AnV[]; uyarilar: string[]}`: Girdi ham JSON'dur. `t`, `guc` ya da `yon` geçersizse, tür ya da renk tanınmıyorsa ve `tv < 1,5` olan `ifsa` ise an atılır; değer kırpılmaz. Kalanlar çevrilir, `tv` değerine göre sıralanır, bir öncekine 0,6 saniyeden yakın olan (pay 1e−6) atılır. Kanca anları için `cevir` birim fonksiyondur. `AnSarmal` içinde `useMemo` ile çağrılır. Her karede yinelenmesin diye `useVideoZamani` `cevir` fonksiyonunu `useCallback` ile `noktalar`a bağlar ve `Root.tsx` bağlam değerini kompozisyon başına bir kez kurar. Uyarı, daha önce yazılmışları tutan modül düzeyindeki bir `Set` ile bir kez yazılır.
- `sahneninAnlari(anlar: AnV[], kanca: AnV[] | null, bv: number, sv: number): AnV[]`: `bv` ve `sv` sahnenin video zamanındaki sınırıdır. Sınır karşılaştırması `bv − 1e−6 ≤ tv < sv − 1e−6` biçimindedir. `tv < bv − 1e−6` olan hiçbir an sahneye verilmez. `tv ≥ sv − 1e−6` olanlardan yalnız penceresi sahneye uzanan `savurma` ve `ifsa` verilir. İlk sahne `bv ≤ 1e−6` ile tanınır. `kanca = null`, asıl anları kullan demektir; boş liste, kancanın sesi var ama anı yok demektir ve ilk sahnenin asıl anlarını kaldırır.
- `sahneD(sn: number, tv: number, bv: number, sv: number): number`: Yukarıda anlatılan sınır sıkıştırmasını uygular; `anHali` bunun sonucuyla çağrılır.
- `birlestir(haller: {an: AnV; hal: AnHali}[]): {olcek, x, y, r, bulanik, yarik, yarikRenk}`.

`AnSarmal` katmanları (`g`, `guc`; ölçüler piksel):

- **Karartma:** Kenar kararması. Ortası saydam radyal geçiş: `radial-gradient(ellipse at center, transparent 35%, R.murekkep 100%)`, saydamlığı `karartma`.
- **Yatay çizgiler:** 14 dikdörtgen `polygon`. Her birinin `y` değeri 0..1920, kalınlığı 6..26, uzunluğu 500..1300 arasında `rast` ile seçilir; renkleri sırayla `renk` ve `R.kagit`. `x = (rast·1080) − yon·(1 − akis)·900`, saydamlık `akis`.
- **Vizör:** Dört köşede L biçimi. Köşeler ekran kenarından 90 piksel içeride, kollar 130, kalınlık 14; renk parlama rengidir, saydamlık `vizor`.
- **Yarık:** Kesim doğrusu ekran ortasından −12 derecede geçer: sol kenarda `y = 960 + 114,8`, sağ kenarda `y = 960 − 114,8`. Kesim çokgenleri ekranın 200 piksel dışına taşar. Üst yarı doğruya dik yönde yukarı ve doğru boyunca sağa, alt yarı aşağı ve sola kayar.
- **Arka levha:** `yarik` ile `savurma` aynı karede etkinse `yarik` dolgusu kullanılır. Dolgu, çizgilerle aynı karşıtlık kuralına uyar. Sahnede `zemin` verilmemişse iç zemin çizilmez.
- **Çizgi ve parça:** Tohum `Math.round(tv·1000)` (video zamanı). Parça rengi `renkler[i % renkler.length]`. `HizCizgileri` ve `Sacilim` varsayılanlarıyla; `renkler` olarak `[renk, R.kagit, R.murekkep]`. Merkez ekran ortasıdır.

Sahne bileşenleri (`merkez?: [number, number]`, varsayılan `[540, 960]`; `tohum` varsayılanı 1):

- `HizCizgileri`: Tam ekran SVG. `sayi = 26`. Işın `i` için açı `(i + rast·0,7)·360/sayi`. İç yarıçap `420 + 900·cikis(p)`, uzunluk `(260 + 420·rast)·(1 − p)`, dışa doğru genişleyen üçgen, dış genişlik `10 + 26·rast`. Saydamlık `1 − p`. `p < 0` ya da `p ≥ 1` ise `null`.
- `Sacilim`: Tam ekran SVG. `sayi = 22`, `yol = 900`. Parça `i`: rastgele açı; uzaklık `yol·(0,45 + 0,55·rast)·cikis(p)`; düşüş `520·p²`; dönüş `(rast − 0,5)·720·p` derece. Şekil, kenarı 22..60 piksel olan düzensiz dörtgen. Saydamlık `p < 0,7` iken 1, sonra doğrusal 0. `p < 0` ya da `p ≥ 1` ise `null`.
- `Titrek`: `<div>`; `style?` alır, yer ve boyut çağırandan gelir. `guc = 1`. `k = floor(sn·12)` ile `x = (rast(tohum·97 + k·3) − 0,5)·4·guc`, `y` aynı biçimde `+1`, `r = (rast(... + 2) − 0,5)·1·guc` derece.
- `TekKelime`: `renk = R.kagit`, `vurgu = R.kirmizi`, `sigdir = 850`. `Yazi` bileşenine `hiza="center"`, `genislik={92}` verilir; kapsayıcı `sigdir` genişliğinde `<div>` olur ve `style?` alır. Sözcüğün tamamı `*...*` içindeyse yıldızlar atılır ve `vurgu` rengi kullanılır. İlk sözcükten önce, `son` anından sonra ve boş listede `null` döner. Yıldız kuralı en az 3 karakterli metinde uygulanır. Giriş süresi en az 0,01 saniyedir. Vurgu ve geçiş `useSn()` ile, `Titrek` `useVideoZamani()` ile zamanlanır.

### Yeni ses kayıtları

`araclar/earshot_tarif.json` dosyasına on ad eklenir. Tohumlar aynı sesin farklı kayıtlarıdır; art arda gelen iki an aynı kaydı çalmaz; bu sırayı `_olaylari_yerlestir` bugün de uygular.

| Ad | Earshot sesi | Tohumlar | hedefLufs | hedefTepeSn | tepeOncesiSn | tepeSonrasiSn |
|---|---|---|---|---|---|---|
| `catirti` | `door/slam` | 0, 1, 2 | −14 | 0,03 | 0,03 | 0,5 |
| `darbe` | `impact/punch` | 0, 1, 2 | −14 | 0,03 | 0,03 | 1,6 |
| `alt_dusus` | `sub_drop/punch` | 0, 1 | −15 | 0,03 | 0,03 | 0,7 |
| `braam` | `braam/hit` | 0, 2 | −13 | null | enCokSn 1,7 | |
| `savur` | `whoosh_fast/reverse` | 0, 1, 2 | −16 | 0,30 | 0,30 | 0,35 |
| `gerilim` | `riser/rush` | 0, 1 | −17 | 1,25 | 1,25 | 0,05 |
| `deklansor` | `camera/shutter` | 0, 1 | −18 | 0,03 | 0,03 | 0,35 |
| `yirt` | `paper/tear` | 0, 1, 2 | −16 | 0,05 | 0,35 | 0,5 |
| `kalp` | `heartbeat/pulse` | 0, 1 | −16 | null | enCokSn 0,9 | |
| `tok` | `hit/punch` | 0, 1, 2 | −16 | 0,03 | 0,03 | 0,3 |

`hedefLufs` kaydın getirileceği yüksekliktir. `hedefTepeSn` değeri `null` olan iki ad, mevcut `vurus` ve `damga` gibi tam olay anında başlar ve `enCokSn` saniyede kesilir; bunlara `hiza` yazılamaz. `tepeOncesiSn` ve `tepeSonrasiSn` kaydın en güçlü yerinin önünden ve arkasından ne kadar tutulacağını, `hedefTepeSn` ise `hiza` yazılmadığında en güçlü yerin olaydan kaç saniye sonra geleceğini söyler. Tepe −1 dBFS sınırına takılıp yüksekliğe ulaşılamazsa eksik kalan bölüm, en çok 6 dB, `kazancDb` olarak kataloğa yazılır ve mikste eklenir. Üretimi yapan kişi her kaydın `tepeSn` değerinin `tepeOncesiSn`'den büyük olmadığına ve `sureSn` değerinin 0,2 saniyeden kısa olmadığına çıktıdan bakar; `kazancDb` 6'ya ulaşıyorsa ilgili `hedefLufs` düşürülür. `deklansor` hem an türünün hem sesin adıdır.

Sesler 30 Aralık 2026'da geçici klasörde üretilip ölçüldü. Telefon hoparlörü yaklaşık 150 Hz altını duyurmaz; bu yüzden her kaydın 180 Hz üstü süzgeçten sonra kaç dB kaybettiğine bakıldı. `hit/crit` 7,6 dB, `impact/punch` 6,5 dB, `heartbeat/pulse` 24,5 dB kaybediyor; `door/slam` yalnız 0,1 dB. Bu yüzden vuruşun telefonda duyulan bölümünü `catirti` (`door/slam`), kalp atışınınkini `tok` (`hit/punch`, 4,7 dB) taşır. `riser/rush` düzenli yükselip 1,75. saniyede tepeye varır; `riser/build` kırpılınca 0,6 saniyeye düştüğü için seçilmedi.

### Sahne içi yeni bileşenler

`src/kit/etki.tsx` (`TekKelime` ayrı dosyadadır: `src/kit/tek-kelime.tsx`). `p` her yerde 0..1 ilerlemedir; `merkez` ekran pikselidir ve varsayılanı ekran ortasıdır:

- `HizCizgileri`: `{p, renk, tohum?, merkez?, sayi?}`. Merkezden dışa ışınlar. `AnSarmal` da bunu kullanır.
- `Sacilim`: `{p, renkler, tohum?, merkez?, sayi?, yol?}`. Merkezden saçılan, dönen ve düşen düz kâğıt parçaları. `yol`, en uzağa giden parçanın aldığı yol (piksel).
- `Titrek`: `{guc?, tohum?, children}`. İçeriği saniyede 12 kez (`floor(video saniyesi × 12)` değiştikçe) küçük miktarda oynatır (en çok 2 piksel ve 0,5 derece); elle yapılmış stop-motion hissi verir. Duran nesneyi canlı tutar.
- `TekKelime`: `{kelimeler: [string, number][], son, renk?, vurgu?, sigdir?, style?}`. Aynı anda tek sözcük gösterir, sözcüğü `sigdir` genişliğine (piksel) kadar büyük yazar, giriş hareketini `carp`, `maske`, `genisle` sırasıyla değiştirir. `*sözcük*` yazılırsa `vurgu` rengindedir. Sayı, sözcüğün sahne içindeki başlangıç saniyesidir; `son`, son sözcüğün kaybolduğu saniyedir. Mevcut `Yazi` bileşenini kullanır. Sözcükler sert kesmeyle değişir (`cik` verilmez, yoksa ikisi üst üste biner). `doldur` verilmez; `boyut` 420 olur, böylece `Yazi` sözcüğü genişliğe sığdırırken puntoyu 420 pikselde tutar. Giriş süresi, sözcüğün ekranda kaldığı sürenin %60'ı ile 0,28 saniyenin küçüğüdür.

### Ritim raporu

`araclar/ritim.py <ad>`, sahne başlarını (`parca.sahneleri_oku`) ve `ses.json` olaylarını video zamanında birleştirir (`esitleme.json` içindeki `capa`, `esitle.genislet` kuralıyla kullanılır). `yazi` satırları `yazi_ses.ac` ile açılır, böylece uzun bir hareketin içi boşluk sayılmaz. Tek sahneli videoda son sahne çıkarılmaz. Açma, `esitle.py` içindeki gibi çevirmeden önce yapılır. Boşluk hesabında 0 ile kapanış sahnesinin başı (tek sahnede videonun sonu) da sınır noktasıdır; bu süre `S` olsun. Olay sayılanlar: sahne başları ve `ses.json` içindeki bütün `efekt`, `yazi` ve `an` satırları. Yazdıkları ve öneri eşikleri:

| Ölçü | Öneri çıkar |
|---|---|
| İlk an | 1 saniyeden sonraysa ya da hiç yoksa |
| Olaylar arası en uzun boşluk (kapanış logosunu taşıyan en son `Sahne` hariç; hep son sahne sayılır) | 2 saniyeden uzunsa; zaman aralığı yazılır |
| An sayısı | `floor(S / 15)` değerinden azsa |
| `ifsa` sayısı | 1'den fazlaysa |

Eşikler ölçülmüş izlenme verisine değil, `muhur` ve `kuvoz` videolarındaki 2 saniyeyi aşan bekleyişlere dayanan başlangıç değerleridir. Bu yüzden rapor yalnız öneri verir.

## Alternatives Considered

### Alternative A: Her etkiyi `Video.tsx` içinde ayrı bileşen yapmak

*   **Pros**: `Root.tsx` ve `Sahne` değişmez.
*   **Cons**: Aynı an yine iki dosyaya yazılır ve kayabilir. Derinlikli kamera ve geçiş paketleri böyle eklendi ve yayın videolarında hiç kullanılmadı.
*   **Reason for Rejection**: Asıl sorunların ikisini (5 ve 6) çözmez.

### Alternative B: Ayrı bir `anlar.json` dosyası

*   **Pros**: `ses.json` yalnız sese ait kalır.
*   **Cons**: Eşitleme, kanca ve ses önerisi araçlarının hepsi ikinci bir dosyayı öğrenmek zorunda kalır.
*   **Reason for Rejection**: `ses.json` olayları zaten doğru zaman biriminde ve bütün araçlar onu okuyor.

### Alternative C: Bütün videonun üstünde tek bir an katmanı

*   **Pros**: `Sahne` değişmez.
*   **Cons**: Savurmada eski ve yeni sahne ayrı ayrı hareket edemez; geçiş levhaları ve gren de sarsılır.
*   **Reason for Rejection**: Sahne içinde sarmak bu sorunları çıkarmıyor.

### Alternative D: Efektlerin genel seviyesini yükseltmek

*   **Pros**: Tek satırlık değişiklik.
*   **Cons**: Bütün efektler öne çıkar, anlatıcı zor anlaşılır, eski mikslerin sesi değişir.
*   **Reason for Rejection**: Sorun bütün efektlerin kısık olması değil, önemli anın öbürlerinden ayrışmamasıdır.

--------------------------------------------------------------------------------

## Non-Functional Requirements

- **Geriye uyum:** `an` içermeyen videoda `AnSarmal` ek öğe üretmez, ses yolunda yeni hesap çalışmaz. Eski mikslerin aynı kaldığı SHA-256 ile doğrulanır.
- **Belirlenimcilik:** Aynı girdi aynı kareyi ve aynı miksi üretir. Render dört ayrı tarayıcıya bölündüğü için kareler arasında durum tutulmaz.
- **Performans:** Deneme videosunun tam render süresi, aynı videonun ansız sürümünden en çok %15 uzun olur.
- **İzleyici güvenliği:** İki an arasında video zamanında en az 0,6 saniye zorunludur.
- **Geri alma:** `ses.json` içindeki `an` satırları silinince video eski hâline döner.

--------------------------------------------------------------------------------

### Risks & Limits

| Risk | Azaltma |
|---|---|
| Yatay bulanıklık yazılımla çizildiği için yavaş olabilir. | Görev 2'nin ilk adımında `savurma` penceresi bulanıklıkla ve bulanıklıksız çizilip kare süresi ölçülür. Toplam render %15 sınırını aşarsa `bulanik` en çok 30 pikselle sınırlanır; yine aşarsa kaldırılır ve hızı yatay çizgiler anlatır. |
| Yalnız ses yenilenir, görüntü eski kalır. | `parca ses` hatırlatma yazar (3b). Komut hangi anın değiştiğini bilemediği için engellemez. |
| `parca sahne`, bir önceki sahneye taşan `savurma` (0,17 sn) ya da `ifsa` (1,5 sn) hazırlığını yenilemez. | An değiştiğinde `parca sahne` yerine farkı kendisi bulan `parca degisen` kullanılır; kılavuza yazılır. |
| Güçlü vuruş ortak sıkıştırıcıyı tetikleyip anlatıcıyı kısabilir. | Deneme miksi anlı ve ansız üretilir. Her anın 0,3 ile 1,0 saniye sonrasındaki yükseklik farkı 1,5 dB'yi aşarsa katman seviyeleri düşürülür. |
| Ses ile görüntü farklı dillerde aynı tabloyu tutar. | `test_an.mjs` an ve renk adlarının iki tarafta aynı olduğunu denetler. |
| `yarik` içeriği iki kez çizer; sahnede ses ya da video öğesi varsa o da ikilenir. | `yarik` yalnız çizim ve resim içeren sahnede kullanılır; kılavuza yazılır. Bugün hiçbir sahne içinde ses ya da video öğesi yoktur. |
| Sahne sınırı tam kareye yuvarlandığı için iki kattan çok uzatılan bölümde sınır, sesin 1 kareden fazla gerisinde ya da ilerisinde kalabilir. | Bu, motorun bugünkü davranışıdır. Sınıra an konacaksa `t` tam kareye (1/30 saniyenin katına) yazılır; kılavuzda belirtilir. |
| Çok sık kullanılan an etkisini yitirir. | Ritim raporu `ifsa` sayısını sınırlar; kılavuz bir videoda 4 ile 8 an önerir. |

### Additional Resources

*   [Render hızlandırma tasarımı](render-hizlandirma.md)
*   [KULLANIM.md](../../KULLANIM.md), "Ses" ve "Yazı hareketleri" bölümleri

### Future Improvements

*   **Vuruşa oturan kesme**: Konuşmasız videolarda kesmeler müziğin vuruşuna oturtulabilir.
*   **Storyboard'da an**: Storyboard anın en güçlü karesini çizebilir.
*   **Ölçülmüş eşik**: İzlenme verisi birikince ritim eşikleri gerçek kayba göre ayarlanabilir.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

Görevler sırayla yapılır: Görev 2'nin ad denetimi `an_ses.py` dosyasını okur, Görev 3 ikisini kullanır. Her görev kendi kontrolünden geçmeden sonraki başlamaz:

- **Görev 1 bitti:** `npm test` geçer, `npm run efekt -- --denetle` temizdir, 12 miksin SHA-256 değeri başlangıçla aynıdır.
- **Görev 2 bitti:** `npm run tip` ve `npm test` geçer, `ornek` kareleri değişmemiştir, `savurma` bulanıklığının kare süresi ölçülmüş (`ornek` videosunun `.gecici` altındaki geçici bir kopyasında 2,4. saniyeye `savurma` konur, 66-80. kareler bulanıklıkla ve bulanıklıksız çizilir; fark, deneme videosundaki savurma sayısıyla çarpılıp ansız tam render süresine bölünür) ve gerekiyorsa "Risks & Limits" tablosundaki azaltma uygulanmıştır.
- **Görev 3 bitti:** "Verification Plan" bölümünün tamamı geçer.

### Görev 1: Ses

#### 1. `araclar/an_ses.py` (Create)

*   **Type / Scope**: Python modülü, yalnız numpy ve `ses_ortak`.
*   **Proposed Changes**: `AN_SESLER` tablosu, `ac(olaylar) -> list[dict]`, `muzik_isle(muzik, anlar, sr) -> np.ndarray`. `dogrula` ve `one_cikma`; imzaları "Uygulama sözleşmeleri: ses" bölümündedir. Doğrulama hataları `ValueError` olur ve `yazi_ses.py` biçimindedir: `Olay #3 bilinmeyen an: 'patlama'. Geçerli olanlar: ...`. İki an arası ölçü video zamanındaki `t` farkıdır; 0,6 saniyeden küçükse hata verilir. `plan_oku` eşitlenmiş zamanı doğruladığı için daraltılmış bölümler de yakalanır.

#### 2. `araclar/ses_tasarim.py` (Modify)

*   **Proposed Changes**: "Ses" bölümündeki `plan_oku`, `_seyrelt`, `_olaylari_yerlestir`, `_seslendirme_ducking_uygula` ve `main` değişiklikleri.

#### 3. `araclar/ses_olc.py` (Modify)

*   **Proposed Changes**: Efekt kanalı `ses_tasarim.efekt_kanallari` ile kurulur; `plan_uyumu` ve `gorsel_uyum` yalnız `katman` taşımayan olayları alır. `plan_uyumu` sesin mikste başladığı yeri aradığı için `t` değerini, `gorsel_uyum` ise ekrandaki değişimle karşılaştırdığı için `anT` değerini kullanır. Yoksa aynı andaki üç katman ayrı efekt sayılır.

#### 3a. `araclar/esitle.py`, `araclar/yazi_ses.py` (Modify)

*   **Proposed Changes**: `esitle.py` içinde `yazi_ses.ac` çağrısından önce, `an_ses.dogrula(ham["olaylar"], ham["sureSn"], m)` çağrılır. `ValueError`, `SystemExit(f"HATA: {e}")` olarak verilir. Çağrı, konuşma dosyası üretilmeden önce yapılır; hata olursa hiçbir dosya yazılmaz. `plan_oku` eskime denetimi de çevirmeden önce aynı doğrulamayı yapar. `yazi_ses.ac`, `an` taşıyan `yazi` olayını `efekt` çakışmasıyla aynı biçimde reddeder.

#### 3b. `araclar/parca.py` (Modify)

*   **Proposed Changes**: `parca ses <ad>` komutu, `ses.json` içinde an varsa işin sonunda şunu yazar: `Anlar görüntüyü de değiştirir. An ekleyip çıkardıysan: npm run parca -- degisen <ad>`.

#### 4. `araclar/earshot_tarif.json`, `public/ses/earshot/` (Modify)

*   **Proposed Changes**: Tablodaki on ad. Kayıtları uygulamayı yöneten kişi `npm run efekt -- --yalniz <ad>` ile üretir.

#### 5. `araclar/test_an_ses.py` (Create), `araclar/test_earshot_uret.py`, `araclar/test_ses_tasarim.py`, `araclar/test_ses_olc.py`, `araclar/test_parca.py` (Modify)

*   **Proposed Changes**: Her türün katmanları; her doğrulama hatası; müzik kazancının hiçbir yerde −6 dB'nin altına inmemesi ve andan önce 0 dB kalması; `an` yokken `_seyrelt` sonucunun aynı kalması; an varken yakındaki sıradan efektin atılması; `pan` yönü; eskimiş `ses.esit.json` hatası; efekt sayısının 10'dan 20'ye çıkması ve toplam kayıt sayısının güncellenmesi (32 + 25 = 57). Ayrıca:
    *   `test_an_ses.py`: `one_cikma` (iki bant, sessiz müzik, `guc < 1` eşiği, eşiksiz tür); `muzik_isle` (bas incelmesi, çakışan anlar, videonun başındaki an); `yazi` ile `an` birlikteyken ret; `esitle.py` geçersiz anda dosya yazmadan durur.
    *   `test_ses_tasarim.py`: `an_kanali` yokken iki, varken üç değer dönmesi ve en çok 3 dB kısılması; `efektKaynak = "kutuphane"` ile an yazılınca hata.
    *   `test_ses_olc.py`: `katman` olaylarının ölçüme girmemesi, `gorsel_uyum` için `anT` kullanılması.
    *   `test_parca.py`: hatırlatmanın an varken yazılması, `ses.json` yokken sessizce geçilmesi.

### Görev 2: Görüntü

#### 6. `src/kit/an-hesap.ts` (Create)

*   **Proposed Changes**: "Görüntü hesabı" bölümündeki türler, `PENCERE`, `anHali`, birleştirme fonksiyonu `birlestir(haller)` ve sahneye düşen anları seçen `sahneninAnlari`, `sahneD` ve `gecerliAnlar`; imzaları "Uygulama sözleşmeleri: görüntü" bölümündedir.

#### 7. `src/kit/etki.tsx`, `src/kit/tek-kelime.tsx`, `src/kit/an.tsx` (Create)

*   **Proposed Changes**: Dört sahne bileşeni; `AnBaglami` ve `AnSarmal`. `bilesen.tsx`, `an.tsx` dosyasını; o da `etki.tsx` dosyasını içe aktarır. Döngü olmaması için `an.tsx` ve `etki.tsx`, `bilesen.tsx` dosyasını içe aktarmaz. `TekKelime`, `Yazi` bileşenini kullandığı için ayrı dosyadadır.

#### 8. `src/kit/zaman.tsx`, `src/kit/bilesen.tsx`, `src/Root.tsx` (Modify)

*   **Proposed Changes**: `genislet` ve çapa çevirisi (`capaCevir`) Node testinde kullanılabilsin diye `an-hesap.ts` dosyasına taşınır, `zaman.tsx` yeniden dışa aktarır. `useVideoZamani`; `Sahne` içinde `AnSarmal`; `ses.json` ve `ses.kanca.json` okuma ve bağlam. Hem sıradan sahne hem kanca kullanan ilk sahne sarılır.

#### 9. `araclar/test_an.mjs` (Create)

*   **Proposed Changes**: Pencere dışında `null`; `carpma` ve `ifsa` boyunca sarsıntının kenarda boşluk açmaması (dönüşüm sonrası içerik dikdörtgeni ekranı kaplar); `savurma`nın iki yanda zıt yönlü ve anda en büyük olması; sınır karesinde çıkan sahnenin giriş, giren sahnenin çıkış hareketini çizmemesi (`t = 13,61` ve kesirli kare örnekleri); `yarik`ın sıfırda bitmesi; vuruşun sonraki sahneye sızmaması; kancada doğru anların seçilmesi; an türü adlarının `an_ses.py` içindeki `AN_SESLER` adlarıyla ve renk adlarının `temel.ts` içindeki `R` adlarıyla aynı olması (dosya metninden okunur).

### Görev 3: Ritim, belge ve deneme

#### 10. `araclar/ritim.py`, `araclar/test_ritim.py` (Create), `package.json` (Modify)

*   **Proposed Changes**: "Ritim raporu" bölümü ve `ritim` komutu (`.venv\\Scripts\\python -X utf8 araclar/ritim.py`). Hesap `olc(sahneler, olaylar, sure) -> dict` adlı saf fonksiyondadır. `sahneler`: `(bas, son)` saniye çiftleri. `olaylar`: `yazi` satırları açılmış, video zamanına çevrilmiş liste; an olayları açılmaz, her biri bir olaydır. Dönüş: `{"S", "ilk_an", "bosluk": [bas, son], "an_sayisi", "ifsa_sayisi", "oneriler": [metin]}`. `S` sonrasındaki olaylar hiçbir sayıma girmez. `ses.json` ya da `esitleme.json` yoksa `HATA:` yazılır ve çıkış kodu 1 olur. Testler: dört önerinin her biri; öneri çıkmayan video; tek sahne; kapanış sahnesinin dışarıda kalması; `capa` ile uzatılmış bölüm; öneri varken de 0 çıkış kodu.

#### 11. `KULLANIM.md`, `.claude/skills/ses-efekti/SKILL.md` (Modify; ikincisi Claude'un efekt yerleştirirken okuduğu yönergedir ve depoya girmez)

*   **Proposed Changes**: An tablosu, örnek satır, hangi anın ne zaman kullanılacağı, dört bileşen, ritim komutu. `an` değiştikten sonra yalnız `parca ses` çalıştırmanın yetmediği, görüntünün de çizilmesi gerektiği yazılır.

#### 12. Deneme videosu `an-deneme` (Create, depoya girmez)

*   **Proposed Changes**: `muhur` videosunun `an-deneme` adlı kopyası: aynı anlatıcı kaydı, sahneler ve müzik ayarı. `ses.json` dosyasına altı türün hepsi eklenir. Açılışa 0,3 saniyede `carpma` konur ve durağan bölümde `Titrek` kullanılır. Kopyalanan dosyalar: `src/videolar/muhur/`, `seslendirme/muhur.*`, `altyazi/muhur.txt`; hazır müziği yoktur, müzik kodla üretilir. Miks tohumu video adından geldiği için deneme videosunun müziği `muhur`unkinden farklı duyulur. Anlar: `carpma` 0,3; `carpma` 2,38; `deklansor` 5,0; `yarik` 11,62; `savurma` 13,62; `nabiz` 21,0; `savurma` 30,2333; `ifsa` 37,8; `carpma` 41,27. Bu listedeki yerler kare incelemesine göre kaydırılabilir. `Titrek`, ilk sahnedeki armayı `guc = 1` ile sarar. Sıra: `araclar/esitle.py an-deneme`, `npm run ses -- an-deneme --ses seslendirme/an-deneme.wav`, `npm run parca -- tam an-deneme`. Klasör, kullanıcı karar verene kadar kalır. `muhur` klasörü değişmez. Çıktı `cikti/an-deneme.mp4` olur.

### Verification Plan

*   **Başlangıç kaydı**: Kod değişmeden önce eski 10 video, `ornek` ve `muhur` miksleri geçici klasöre üretilir ve SHA-256 değerleri yazılır. Değişiklikten sonra yeniden üretilip karşılaştırılır; hepsi aynı olmalıdır.
*   **Tip denetimi**: `npm run tip`
*   **Testler**: `npm test`
*   **Efekt kataloğu**: `npm run efekt -- --denetle`
*   **Görüntünün değişmediği**: `ornek` videosunun 10, 80, 160, 230, 310 ve 400. kareleri değişiklikten önce ve sonra çizilir. Karşılaştırma `parca.py` içindeki piksel farkıyla yapılır, çünkü Remotion aynı kodda bile tek tük pikselde birkaç ton oynatabilir. Ölçü `parca.py` içindeki `icerik_farki`, eşik `ICERIK_ESIK` değeridir.
*   **Deneme videosu**: `npm run denetle -- an-deneme` hata vermez; `npm run parca -- tam an-deneme` çalışır; her anın en güçlü karesi gözle incelenir.
*   **Ses seviyesi**: `npm run ses` çıktısında deneme videosunun hiçbir anı için `UYARI` satırı yoktur (`one_cikma`, 6 dB, tam bant ve 180 Hz üstü). Sonuç −14 ± 0,7 LUFS ve en çok −1,2 dBTP'dir.
*   **Anlatıcı**: Anlı ve ansız deneme miksinde, her anın 0,3 ile 1,0 saniye sonrasındaki, son mikste `lufs_olc` ile ölçülen yükseklik farkı en çok 1,5 dB'dir.
*   **Eşzamanlılık** (`test_an.mjs`; beklenen değerler `esitle.genislet` ile hesaplanıp teste sabit yazılır): Uzatılmış çapalı küçük bir örnekte `cevir(t)` ile `esitle.py` zamanı en çok 1 kare farklıdır.
*   **Kulak**: Son kararı kullanıcı verir.

--------------------------------------------------------------------------------

*Drafted with EGM*
