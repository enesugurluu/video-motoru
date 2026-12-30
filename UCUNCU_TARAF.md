# Üçüncü taraf içerik

## Earshot

`public/ses/earshot/` içindeki sesler [Earshot](https://github.com/Leonxlnx/earshot) ile, `araclar/earshot_tarif.json` tarifinden üretildi. Üretmek için kullanılan sürüm: `613c867`.

```text
MIT License

Copyright (c) 2026 Leon Lin

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## sfxwright

`araclar/sfxwright_olcum.py` dosyası [sfxwright](https://github.com/m4bwav/sfxwright) deposundan (commit `204831be338df55011039f57326e4ea495f11490`) alındı. Aynen alınan fonksiyonlar: `percentile`, `median`, `motion_events`, `matched`. Uyarlanan fonksiyonlar: `mono_loss`, `hareket_egrisi`.

```text
MIT License

Copyright (c) 2026 Mark Rogers

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## instagram-agent-skill

`araclar/ig_skill/` içindeki puanlayıcılar [instagram-agent-skill](https://github.com/Jakeschincariol/instagram-agent-skill) deposundan alındı. Lisansı (MIT): [araclar/ig_skill/LICENSE](araclar/ig_skill/LICENSE).

## Paketler

Remotion, React, ffmpeg-skill (MIT), yazı tipleri ve Python paketleri depoda bulunmaz; kurulumda kendi lisanslarıyla iner. Remotion'ın lisansı şirketler için ücretli olabilir: [remotion.dev/license](https://www.remotion.dev/license).

## Natural Earth

`src/kit/harita-veri.json`, [Natural Earth](https://www.naturalearthdata.com) 5.1.2 ülke sınırlarından (`ne_50m_admin_0_countries`) `araclar/harita_veri.py` ile üretildi. Natural Earth kamu malıdır. Değişiklikler: koordinatlar yuvarlandı, bazı adlar kısaltıldı, Antarktika çıkarıldı, Kırım Ukrayna'ya taşındı.
