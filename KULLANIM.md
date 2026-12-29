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
| `cikti/` | Bitmiş videolar ve raporlar |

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

## Efekt seslerini değiştirmek

Efektler hazır gelir, bu bölüm yalnız yenisini üretmek için gerekir. Ayrı ortamın kurulumu `araclar/earshot_gereksinim.txt` başında yazılıdır. Tarifi `araclar/earshot_tarif.json` içinde değiştir, sonra `npm run efekt` çalıştır.
