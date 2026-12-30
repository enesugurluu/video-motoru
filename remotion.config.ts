import {existsSync} from 'node:fs';
import {Config} from '@remotion/cli/config';

Config.setVideoImageFormat('png');
Config.setCrf(16);
Config.setOverwriteOutput(true);
Config.setColorSpace('bt709');
// Ayrı tarayıcı inmesin: bilgisayardaki Chrome kullanılır. Yoksa Remotion kendi tarayıcısını indirir.
const KURULU = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const chrome = process.env.CHROME_YOLU || (existsSync(KURULU) ? KURULU : null);
if (chrome) {
  Config.setBrowserExecutable(chrome);
  Config.setChromeMode('chrome-for-testing');
}
// Kurulu Chrome'da tek tarayıcıda fazla sekme paralel hız getirmiyor, bellek yükünü artırıyor; 4 sekme ölçümde en hızlısı.
Config.setConcurrency(4);
// İçerik klasörü dizin bağlantısıyla gelir (araclar/icerik.py): dosyalar gerçek yerinden değil src/ içindeki yerinden çözülsün.
Config.overrideWebpackConfig((c) => ({...c, resolve: {...c.resolve, symlinks: false}}));
