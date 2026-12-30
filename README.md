# Video motoru

Dikey kısa videoları (Reels, Shorts, TikTok; 1080×1920, 30 fps) koddan üreten motor. Görüntüyü [Remotion](https://www.remotion.dev) çizer; ses, altyazı ve denetim araçları Python'dadır. Kod, komutlar ve belgeler Türkçedir; Ç, Ş, Ğ, Ö, Ü, İ harfleri bütün yazı hareketlerinde denenmiştir.

![Örnek videodan kareler](docs/ornek.jpg)

## Neler var

- **Hazır nesneler:** kâğıt kesme kolaj tarzında insan, eşya ve bina çizimleri.
- **Yazı hareketleri:** daktilo, fosforlu kalem, sansür bandı, sözcük değiştirme, fidye mektubu, yankı.
- **Kamera ve geçiş:** derinlikli kamera; büyüteç, kapı ya da anahtar deliğinden geçiş.
- **Ses:** kodla üretilen müzik, hazır efektler, seslendirme altında kendiliğinden kısılan miks (−14 LUFS). Yazı hareketinin sesi doğru ana kendisi oturur.
- **Müziği dinleme:** kendi müziğinin vuruşlarını ve konuşmada öne çıkan sözcükleri [librosa](https://librosa.org) ile bulur, anları vuruşa oturtmayı önerir.
- **Altyazı:** söylenen sözcüğü vurgular; metni tarayıcıda düzenlenir.
- **Parça render:** hatalı sahneyi yeniden çizer ve bitmiş videoya yerleştirir; gerisi yeniden çizilmez.
- **Denetim:** taşan, okunmayan ya da kapanan yazıyı render öncesinde bulur.
- **Storyboard:** kod yazmadan önce sahneleri durağan kare olarak gösterir.
- **Arşiv görseli:** Wikimedia Commons'tan lisansını denetleyerek görsel alır, künyesini yazar.
- **Kâğıt ve baskı:** fotoğrafa gazete noktası, gravür çizgisi ya da iki renkli afiş görünümü verir; kâğıdı yırtar.
- **Hareketli harita:** gerçek ülke sınırlarında gezer, ülke boyar, rota çizer. İnternet gerekmez.
- **Bitmiş videoyu düzenleme:** GIF, kapak karesi, küçük kopya, kesme ve dikey kırpma; [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) ile. Motorun ürettiği dosyaların üstüne yazmaz.
- **Kanca denemesi:** aynı videonun farklı açılışlarını, videoyu baştan çizmeden üretir.

## Gerekenler

- Windows 10 ya da 11, 64 bit. Ses ve parça render araçları şu an yalnız Windows'ta çalışır.
- [Node.js](https://nodejs.org) 22.18 ya da üstü
- [Python](https://www.python.org/downloads/) 3.12 ya da üstü
- Google Chrome. Yoksa Remotion ilk render'da kendi tarayıcısını indirir. Chrome başka yerdeyse `CHROME_YOLU` ortam değişkenine `chrome.exe` yolunu yaz.

Video üretmek için FFmpeg kurman gerekmez, Remotion ile gelir. Yalnız bitmiş videoyu düzenleyen `npm run ffmpeg` tam FFmpeg ister: `winget install --id Gyan.FFmpeg.Essentials -e`

## Kurulum

PowerShell'de ([Git](https://git-scm.com) kurulu değilse GitHub sayfasındaki **Code → Download ZIP** ile indir ve ilk komutu atla):

```powershell
git clone https://github.com/enesugurluu/video-motoru.git
cd video-motoru
npm install
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r araclar/gereksinim.txt
npm test
```

`npm test` hatasız biterse kurulum tamamdır.

## İlk video

Depoda `ornek` adında 14 saniyelik bir video var:

```powershell
npm run ses -- ornek
npm run parca -- tam ornek
```

İlk komut sesi, ikincisi videoyu üretir. Sonuç `cikti/ornek.mp4` dosyasıdır. Render bilgisayara göre birkaç dakika sürebilir.

Videoyu değiştirirken canlı görmek için:

```powershell
npm run studyo
```

## Kendi videon

1. Örnekten yeni bir video aç: `npm run icerik -- yeni <ad>`. Klasörü `src/videolar/<ad>` olur.
2. Sahneleri `Video.tsx`, süreyi `esitleme.json`, müzik ve efektleri `ses.json` içinde değiştir.
3. Yukarıdaki iki komutu kendi adınla çalıştır. Video listeye kendiliğinden eklenir.

Seslendirme, altyazı, storyboard ve bütün araçlar: [KULLANIM.md](KULLANIM.md).

Kendi videoların, seslerin ve çıktıların `.gitignore` sayesinde depoya girmez. Bunları motordan ayrı bir klasörde tutmak istersen:

```powershell
npm run icerik -- bagla D:\Videolarim
```

Bütün komutlar aynı kalır; dosyalar o klasörde durur.

## Lisans

Motorun kodu [MIT](LICENSE) lisanslıdır. Üçüncü taraf ses ve kodların lisansları [UCUNCU_TARAF.md](UCUNCU_TARAF.md) dosyasındadır. Remotion bireyler ve küçük ekipler için ücretsizdir, daha büyük şirketler için ücretli lisans ister: [koşullar](https://www.remotion.dev/license).
