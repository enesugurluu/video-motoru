import {existsSync} from 'node:fs';
import fs from 'node:fs/promises';
import net from 'node:net';
import path from 'node:path';
import {renderFrames, selectComposition} from '@remotion/renderer';

// remotion.config.ts ile aynı kural: CHROME_YOLU, kurulu Chrome, yoksa Remotion'un indirdiği tarayıcı.
const KURULU = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const CHROME = process.env.CHROME_YOLU || (existsSync(KURULU) ? KURULU : null);
const CHROME_MODE = CHROME ? 'chrome-for-testing' : 'headless-shell';
const ONEK = 'DENETIM ';

const bosPortlar = async (n) => {
  const sunucular = [];
  try {
    for (let i = 0; i < n; i++) {
      const sunucu = await new Promise((resolve, reject) => {
        const s = net.createServer();
        s.unref();
        s.on('error', reject);
        s.listen(0, '127.0.0.1', () => resolve(s));
      });
      sunucular.push(sunucu);
    }
    return sunucular.map((s) => {
      const adres = s.address();
      return typeof adres === 'object' && adres ? adres.port : 0;
    });
  } finally {
    await Promise.all(
      sunucular.map((s) => new Promise((resolve) => s.close(() => resolve()))),
    );
  }
};

const tamSayi = (deger, ad) => {
  const n = Number.parseInt(deger, 10);
  if (!Number.isFinite(n)) {
    throw new Error(`Geçersiz ${ad}: ${deger}`);
  }
  return n;
};

const main = async () => {
  const propsArg = process.argv.find((a) => a.startsWith('--props='));
  const [paketArg, id, ciktiArg, adimArg, basArg, sonArg] = process.argv.slice(2).filter((a) => a !== propsArg);
  if (!paketArg || !id || !ciktiArg || !adimArg) {
    console.error(
      'Kullanım: node araclar/gorsel_denetle.mjs <paket> <id> <cikti-klasoru> <adim> [bas] [son] [--props=dosya.json]',
    );
    process.exit(1);
  }

  const paket = path.resolve(paketArg);
  const cikti = path.resolve(ciktiArg);
  const adim = Math.max(1, tamSayi(adimArg, 'adim'));
  const bas = basArg !== undefined ? tamSayi(basArg, 'bas') : null;
  const son = sonArg !== undefined ? tamSayi(sonArg, 'son') : null;

  await fs.mkdir(cikti, {recursive: true});

  const ekProps = propsArg ? JSON.parse(await fs.readFile(propsArg.slice('--props='.length), 'utf-8')) : {};
  const inputProps = {sesli: false, ...ekProps, denetle: true};

  const [secimPort] = await bosPortlar(1);
  const bilesim = await selectComposition({
    serveUrl: paket,
    id,
    inputProps,
    browserExecutable: CHROME,
    chromeMode: CHROME_MODE,
    port: secimPort,
    logLevel: 'error',
  });

  const sonKare = Math.max(0, bilesim.durationInFrames - 1);
  const ilk = bas !== null ? Math.max(0, Math.min(sonKare, bas)) : 0;
  const bitis = son !== null ? Math.max(ilk, Math.min(sonKare, son)) : sonKare;
  const say = Math.floor((bitis - ilk) / adim) + 1;
  const tekTarayici = (process.env.VIDEO_TARAYICI ?? '').trim() === '1';
  let araliklar;
  if (say < 30 || tekTarayici) {
    araliklar = [bas !== null || son !== null ? [ilk, bitis] : null];
  } else {
    const orta = ilk + Math.ceil(say / 2) * adim;
    araliklar = [
      [ilk, orta - 1],
      [orta, bitis],
    ];
  }

  const olcumHaritasi = new Map();
  const yakalananKareler = new Set();
  const portlar = await bosPortlar(araliklar.length);

  const sonuclar = await Promise.allSettled(
    araliklar.map((frameRange, i) =>
      renderFrames({
        composition: bilesim,
        serveUrl: paket,
        inputProps,
        outputDir: null,
        imageFormat: 'jpeg',
        jpegQuality: 85,
        scale: 0.3,
        everyNthFrame: adim,
        frameRange,
        muted: true,
        concurrency: 2,
        browserExecutable: CHROME,
        chromeMode: CHROME_MODE,
        port: portlar[i],
        logLevel: 'error',
        onStart: () => {},
        onFrameUpdate: () => {},
        onBrowserLog: (log) => {
          if (typeof log?.text !== 'string' || !log.text.startsWith(ONEK)) return;
          try {
            const veri = JSON.parse(log.text.slice(ONEK.length));
            if (veri && typeof veri.kare === 'number') {
              olcumHaritasi.set(veri.kare, veri);
            }
          } catch {
            // Bozuk JSON satırı yok sayılır
          }
        },
        onFrameBuffer: async (buffer, frame) => {
          yakalananKareler.add(frame);
          const dosya = path.join(cikti, `kare-${String(frame).padStart(5, '0')}.jpg`);
          await fs.writeFile(dosya, buffer);
        },
      }),
    ),
  );

  const temizlikler = await Promise.allSettled(
    sonuclar
      .filter((s) => s.status === 'fulfilled' && typeof s.value?.cleanup === 'function')
      .map((s) => s.value.cleanup()),
  );
  const hata = sonuclar.find((s) => s.status === 'rejected') ?? temizlikler.find((s) => s.status === 'rejected');
  if (hata) {
    throw hata.reason;
  }

  const olcumler = Array.from(olcumHaritasi.values())
    .filter((o) => yakalananKareler.size === 0 || yakalananKareler.has(o.kare))
    .sort((a, b) => a.kare - b.kare);

  const rapor = {
    id,
    fps: bilesim.fps,
    kare: bilesim.durationInFrames,
    adim,
    olcumler,
  };

  await fs.writeFile(path.join(cikti, 'olcum.json'), JSON.stringify(rapor), 'utf-8');
};

main().catch((err) => {
  console.error(err instanceof Error ? err.stack || err.message : String(err));
  process.exit(1);
});
