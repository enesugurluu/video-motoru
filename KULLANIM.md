# Kullanım

Komutlar depo klasöründe, PowerShell'de çalıştırılır. `<ad>` videonun klasör adıdır.

## Dosyalar

| Yer | Ne |
|---|---|
| `src/kit/` | Ortak bileşenler: yazı, kamera, geçiş, nesneler, altyazı |
| `src/videolar/<ad>/Video.tsx` | Videonun sahneleri |
| `src/videolar/<ad>/esitleme.json` | Süre ve sahneleri konuşmaya bağlayan noktalar |
| `src/videolar/<ad>/ses.json` | Müzik ve efektler |
| `seslendirme/<ad>.mp3`, `<ad>.zaman.json` | Seslendirme ve sözcük zamanları (isteğe bağlı) |
| `altyazi/<ad>.txt` | Altyazı metni (araç oluşturur) |
| `senaryolar/<ad>.sahne.json` | Storyboard (isteğe bağlı) |
| `public/ses/miks/<ad>.wav` | Üretilen ses miksi |
| `cikti/` | Bitmiş videolar ve raporlar |

## İçeriği ayrı klasörde tutmak

| İş | Komut |
|---|---|
| İçeriği taşı ve bağla | `npm run icerik -- bagla D:\Videolarim` |
| Yeni video aç | `npm run icerik -- yeni <ad>` |
| Bağlantıları gör | `npm run icerik -- durum` |

- Tablodaki yerler motorda dizin bağlantısı olur; komutlar ve kod aynı yolları kullanır, dosyalar içerik klasöründedir.
- Videoyu elle `src/videolar/` içine açtıysan `npm run icerik -- bagla` onu da taşır. Var olan dosyanın üstüne yazmaz; çakışma varsa hiçbir şeyi taşımaz.
- Videoların ortak kullandığı kod içerik klasöründe `kod/<ad>/` içine konur, motorda `src/<ad>/` olarak görünür.
- İçerik klasörünü taşırsan ya da adını değiştirirsen bağlantılar kopar. Eski yerine geri al ya da motordaki bağlantı klasörlerini `cmd /c rmdir <klasör>` ile kaldırıp (yalnız bağlantıyı siler, dosyalara dokunmaz) `bagla` komutunu yeni yerle çalıştır.

## Sahneler

```tsx
<Sahne bas={0} son={2.4} zemin={R.murekkep}>
  <Kilit genislik={440} vurgu={R.kirmizi} />
  <HareketliYazi tur="sansur" metin={'CEVABI\n*SONRA*\nAÇAR'} boyut={190} bas={0.15} />
</Sahne>
```

- `bas` ve `son` saniyedir. Sayı ya da dosyanın başında tanımlı sabitlerle yazılmış basit işlem olmalı; parça render sahneleri buradan okur. Sahneler arasında boşluk bırakma.
- Sahne içindeki zaman (`useSn()`, `bas`) sahnenin başından sayılır.
- Renkler `R` içindedir. Bir videoda mürekkep, kâğıt ve tek bir vurgu rengi (`kirmizi`, `sari`, `mavi`, `nane`) kullan.
- Önemli yazıyı `GUVENLI` kutusunda tut; dışına uygulamaların düğmeleri gelir.
- Bütün nesneleri görmek için: `npm run storyboard -- katalog` → `cikti/storyboard/katalog.jpg`

## Yazı hareketleri

| `tur` | Metin | Ne zaman |
|---|---|---|
| `daktilo` | düz metin | Tutanak, tarih, yer |
| `fosfor` | `*sözcük*` | Cümlede tek sözcük önemliyse |
| `sansur` | `*sözcük*` | Gizlenen isim, geciken cevap |
| `degis` | `[eski>yeni]` | Ters köşe, düzeltme |
| `fidye` | 2-3 sözcük | Suç, tehdit, sahte belge |
| `yanki` | tek sözcük, tek satır | Vurucu an |

- `\n` satır böler. Metin `sigdir` genişliğine (850 piksel) kendiliğinden sığar.
- `daktilo` dışındakiler büyük harfe çevirir; `ham` bunu kapatır.
- Bir videoda en çok 3 tür kullan; `fidye` ve `yanki` birer kez geçsin. Storyboard aşımı uyarır.
- Vurgu renginde zemine `fosfor` koyacaksan `vurgu` için başka renk ver.

## Ses

`ses.json` örneği: [src/videolar/ornek/ses.json](src/videolar/ornek/ses.json). `tarz`: `tekno`, `funk`, `noir` ya da `gerilim`. `yogunluk` 1-3 arasıdır.

`olaylar` iki biçimde yazılır:

```json
{"t": 2.4, "efekt": "kesik", "db": -4}
{"t": 2.55, "yazi": "fosfor"}
```

- `efekt`: `vurus`, `kesik`, `damga`, `para`, `fren`, `uyari`, `dusus`, `whoosh`, `whoosh_uzun`, `riser`.
- `yazi`: hareketli yazının türü. `t` yazının ekrandaki `bas` anıdır (sahnenin başı + `bas`); hangi efektin ne zaman çalacağını motor bilir. Yazıya farklı `sure` verdiysen aynı `sure` değerini burada da yaz.
- `whoosh` ve `riser` için `"hiza": "tepe"` eklersen sesin en güçlü yeri tam `t` anına gelir.
- Seslendirme varken 0,9 saniyeden yakın efektlerin yalnız önemlisi kalır, daktilo tuşları hiç çalmaz.

| İş | Komut |
|---|---|
| Miksi üret | `npm run ses -- <ad>` |
| Seslendirmeyle miksle | `npm run ses -- <ad> --ses seslendirme/<ad>.wav` |
| Yeni miksi bitmiş videoya koy | `npm run parca -- ses <ad>` |

Kendi müziğini kullanmak için `public/ses/muzik/<ad>.wav` koy.

## Ses ölçümü ve eşitleme

`npm run olc -- <ad>` bir videoyu, `npm run olc -- hepsi` bütün videoları ölçer. `parca -- ses` ve `parca -- tam` sonunda kendiliğinden çalışır; yalnız uyarır, render'ı durdurmaz. Ayrıntılı rapor: `cikti/denetim/<ad>/ses.md`.

| Ölçüm | Neye bakar |
|---|---|
| Videodaki ses | MP4'ün sesi mikse göre kaymış mı, eski miks mi kalmış, süresi görüntüye uyuyor mu |
| Efektlerin yeri | `ses.json` içindeki her efekt mikste yazılan anda mı |
| Görüntü ile uyum | Görüntüdeki hareketler efektlerle aynı anda mı |
| Yazı hareketi ile uyum | `Video.tsx` içindeki `HareketliYazi` anı ile `ses.json` içindeki `yazi` anı aynı mı |
| Düzey | Ses yüksekliği (-14 LUFS), gerçek tepe, tek hoparlörde kayıp |

- `HATA` düzeltilmeli; altında çözecek komut yazar. `UYARI` için dinleyip karar ver.
- "Müziğin altında kaldığı için ölçülemedi": efekt mikste güvenle seçilemedi. Hata değildir.
- "Karar verilemedi": görüntüde karşılaştırmaya yetecek belirgin hareket yok. Uyum iyi ya da kötü demek değildir.
- `npm run ses-oneri -- <ad>` efektleri yazı hareketlerine ve sahne başlarına eşitleyecek zamanları gösterir. Sonuna `--yaz` eklersen yedek alıp yalnız o sayıları `ses.json` içinde değiştirir ve sıradaki komutları yazar.
- Ölçüm sesin güzel olduğunu göstermez; son karar kulağının.

## Seslendirme

Motor ses üretmez. İstediğin araçla kaydedip iki dosya koy:

- `seslendirme/<ad>.mp3`
- `seslendirme/<ad>.zaman.json`: her sözcüğün başı (`b`) ve sonu (`s`), saniye

```json
{"kelimeler": [{"k": "Bu", "b": 0.0, "s": 0.17}, {"k": "lunaparkta", "b": 0.22, "s": 1.02}]}
```

Sonra eşitle ve miksle:

```powershell
.venv\Scripts\python -X utf8 araclar/esitle.py <ad>
npm run ses -- <ad> --ses seslendirme/<ad>.wav
```

`esitleme.json` alanları:

- `sureSn`: videonun süresi.
- `capa`: `[sahnedeki saniye, videodaki saniye]` çiftleri. `[0, 0]` ile başlar, son çift `ses.json` süresi ile `sureSn` olur. Aradaki çiftler görüntüyü konuşmaya uydurur.
- `bosluk`: `[sözcük sırası, saniye]`; o sözcükten sonra konuşmaya sessizlik ekler. Sıra 0'dan başlar.

## Altyazı

Altyazı seslendirmesi olan videoda çalışır ve başta kapalıdır.

| İş | Komut |
|---|---|
| Tarayıcıda düzenle | `npm run altyazi` |
| Aç | `.venv\Scripts\python -X utf8 araclar/altyazi.py goster <ad> evet` |
| Değişikliği bitmiş videoya işle | `npm run parca -- altyazi <ad>` |

`.srt` dosyası her durumda `cikti/` içine yazılır.

## Render ve düzeltme

| İş | Komut |
|---|---|
| Videoyu baştan üret | `npm run parca -- tam <ad>` |
| Sahneleri ve numaralarını gör | `npm run parca -- liste <ad>` |
| Yalnız 3. sahneyi yenile | `npm run parca -- sahne <ad> 3` |
| Saniye aralığını yenile | `npm run parca -- aralik <ad> 26.5-34.2` |
| Değişen yerleri kendisi bulsun | `npm run parca -- degisen <ad>` |

Parça render önceki videoyu `cikti/.yedek/` içine alır (video başına son 3 kopya). Birleştirme denetimden geçmezse eski video olduğu gibi kalır.

Görsel denetimi tek başına çalıştırmak için `npm run denetle -- <ad>`; rapor `cikti/denetim/<ad>/rapor.md` olur.

Render varsayılan olarak 4 tarayıcıyla çalışır ve yaklaşık 4 GB boş bellek ister; bellek yetmezse `VIDEO_TARAYICI` ortam değişkenini 1 ile 4 arasında daha düşük bir değere çekebilirsin. Paket `.gecici/paket/` klasöründe önbelleğe alınır; şüphe durumunda bu klasör silinebilir.

## Storyboard

```powershell
npm run storyboard -- iskelet <ad>
npm run storyboard -- cikar <ad>
```

İlki `senaryolar/<ad>.txt` metninden boş sahne dosyası, ikincisi `cikti/storyboard/<ad>.jpg` üretir. Çalışan örnek: `npm run storyboard -- cikar yazi-ornek`.

## Derinlikli kamera

```tsx
<DerinKamera kareler={[{t: 0.3, x: 470, z: 1}, {t: 2.5, x: 600, y: 880, z: 1.22}]}>
  <Katman u={3}>…uzak zemin…</Katman>
  <Katman u={0.6}>…ön plandaki nesne…</Katman>
</DerinKamera>
```

`u` uzaklıktır: 1 odak, büyüğü uzak, küçüğü yakın. Okunacak yazıyı `u = 1` katmanında ya da kameranın dışında tut.

## Nesneyle geçiş

```tsx
const G: Gecis = {tur: 'icinden', ad: 'Buyutec', x: 500, y: 1010, g: 420, aci: -8, sure: 0.8};

<Sahne bas={0} son={5 + 0.8} zemin={R.kagit}>
  <GecisCikis gecis={G} bas={5}>…eski sahne… <GecisNesnesi /></GecisCikis>
</Sahne>
<Sahne bas={5} son={9}>
  <GecisGiris gecis={G} zemin={R.murekkep}>…yeni sahne…</GecisGiris>
</Sahne>
```

- `icinden`: nesnenin içine dalar (`Buyutec`, `Telefon`, `Ekran`, `Cerceve`, `Kilit`, `Kapi`).
- `tasi`: nesneyi yeni sahnedeki yerine taşır; `varis: {x, y, g, aci}` ister.
- `supur`: nesneyle ekranı süpürür; `yon: -1` sağdan sola geçirir.
- `Kilit` deliğinden vurgu renginde zemine geçme, delik görünmez.

## Arşiv görseli

```powershell
npm run arsiv -- ara "lunapark 1905"
npm run arsiv -- al "File:Ornek.jpg" --ad lunapark --tur foto
npm run arsiv -- kunye <ad>
```

`al` önce lisansı ve boyutu gösterir; indirmek için `--onayla` ekle. Kodda adıyla kullanılır: `<ArsivFoto ad="lunapark" …/>`, `<ArsivBelge …/>`, `<DerinFoto …/>`. Künye satırını videonun açıklamasına koy.

## Kâğıt ve baskı efektleri

Arşiv fotoğrafına baskı görünümü vermek için `baski` yaz; `ArsivFoto` ve `DerinFoto` alır:

```tsx
<ArsivFoto ad="lunapark" genislik={900} baski="nokta" />
<ArsivFoto ad="lunapark" genislik={900} baski="ikiton" ton="vurgu" vurgu={R.sari} />
```

- `nokta`: gazete tramı. `cizgi`: gravür çizgisi. `ikiton`: iki renkli afiş; `ton="vurgu"` ile zemin vurgu rengi olur.
- `tram`: nokta ya da çizgi aralığı, 6 ile 40 piksel arası. Küçük fotoğrafta küçük tut, yoksa yüzler seçilmez.

Fotoğrafı, belgeyi ya da nesneyi yırtmak için `Kagit` ile sar:

```tsx
<Kagit genislik={900} yukseklik={720} yirt={ilerle(t, 2, 0.9)}>
  <ArsivFoto ad="lunapark" genislik={900} />
</Kagit>
```

- `yirt`: 0 sağlam, 0.5 boydan boya yırtık, 1 parçalar iki yana açılmış. Parçalar kendiliğinden kaybolmaz, sahneyi orada bitir.
- `yirtAci`: 0 yukarıdan aşağı, 90 yandan yırtar.
- `puruz`: elle koparılmış kenar, piksel (14 iyi durur). Kenardan bu kadar yer; yazıyı içeride tut.

`Kagit` Chrome 149 ya da üstünü ister. Render bunu kendisi açar; Studio'da görünmezse `chrome://flags/#canvas-draw-element` ayarını aç.

## Hareketli harita

Gerçek ülke sınırlarını çizer: kamera gezer, ülke boyanır, rota ilerler.

```tsx
<Sahne bas={0} son={5} zemin={R.mavi}>
  <DunyaHaritasi
    kareler={[{t: 0, yer: [20, 30], km: 24000}, {t: 2, ulke: ['Türkiye', 'Almanya']}]}
    vurgular={[{ulke: 'TUR', t: 1.5, etiket: true}]}
    rotalar={[{yerler: [[28.98, 41.01], [13.4, 52.52]], t: 2, uc: 'ucak'}]}
    noktalar={[{yer: [13.4, 52.52], ad: 'Berlin', t: 3.4, yon: 'ust'}]}
  />
</Sahne>
```

- Yerler `[boylam, enlem]` biçimindedir. Google Haritalar tersini verir (önce enlem), çevirerek yaz.
- `kareler`: kameranın o saniyede baktığı yer. `ulke` kadraja sığdırır; tek `yer` için `km` (kadrajın genişliği) gerekir. Ülke, Türkçe adıyla ya da üç harfli koduyla (`TUR`) yazılır.
- Deniz, sahnenin zeminidir. Koyu zeminde `tema="koyu"` kullan.
- `rotalar`: `uc` `ok`, `ucak` ya da `yok`; `kesikli`; `sure`; `kavis` (0 düz).
- Üstte yazı varsa `odak={[0.5, 0.62]}` haritayı aşağı alır. Yazıyı açık karanın üstüne koyma; koyu tema ya da levha kullan.
- Kutup bölgeleri büyük görünür (Mercator); ülke alanlarını karşılaştırmak için kullanma. Antarktika yoktur.
- Sınırlar Natural Earth'ün fiilî durum haritasıdır; Kırım Ukrayna içinde, KKTC ayrı gösterilir. Tartışmalı sınırları konu eden videoda haritayı kaynakla karşılaştır.

## Kanca denemesi

Aynı videonun farklı açılışlarını üretir; yalnız ilk sahne yeniden çizilir, asıl video değişmez.

1. `src/videolar/<ad>/kancalar.tsx` içine açılışları yaz. Örnek: [src/videolar/ornek/kancalar.tsx](src/videolar/ornek/kancalar.tsx).
2. Efektler de değişecekse `ses.kanca.json` ekle: `{"soru": [{"t": 0.9, "efekt": "damga"}]}`. Yazmazsan asıl videonun sesi kalır.
3. `npm run parca -- kanca <ad>` hepsini, `npm run parca -- kanca <ad> soru` yalnız birini üretir.

Videolar `cikti/kanca/<ad>--<kanca>.mp4`, yan yana karşılaştırma `cikti/kanca/<ad>.jpg` olur.

- Açılış, ilk sahnenin süresi kadardır; `sure` ile kısaltırsan kalanında asıl sahne görünür.
- Seslendirme bütün açılışlarda aynıdır. Söylenen ilk cümleyi değiştirmek için ayrı video gerekir.
- Asıl videoyu yeniden ürettiysen kancaları da yeniden üret.

## Efekt seslerini değiştirmek

Efektler hazır gelir, bu bölüm yalnız yenisini üretmek için gerekir. Ayrı ortamın kurulumu `araclar/earshot_gereksinim.txt` başında yazılıdır. Tarifi `araclar/earshot_tarif.json` içinde değiştir, sonra `npm run efekt` çalıştır.
