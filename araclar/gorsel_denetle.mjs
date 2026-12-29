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

const bosPort = () =>
  new Promise((resolve, reject) => {
    const sunucu = net.createServer();
    sunucu.unref();
    sunucu.on('error', reject);
    sunucu.listen(0, '127.0.0.1', () => {
      const adres = sunucu.address();
      const port = typeof adres === 'object' && adres ? adres.port : 0;
      sunucu.close(() => resolve(port));
    });
  });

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

  const bilesim = await selectComposition({
    serveUrl: paket,
    id,
    inputProps,
    browserExecutable: CHROME,
    chromeMode: CHROME_MODE,
    port: await bosPort(),
    logLevel: 'error',
  });

  let frameRange = null;
  if (bas !== null || son !== null) {
    const a = Math.max(0, Math.min(bilesim.durationInFrames - 1, bas ?? 0));
    const b = Math.max(a, Math.min(bilesim.durationInFrames - 1, son ?? bilesim.durationInFrames - 1));
    frameRange = [a, b];
  }

  const olcumHaritasi = new Map();
  const yakalananKareler = new Set();

  const sonuc = await renderFrames({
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
    concurrency: 6,
    browserExecutable: CHROME,
    chromeMode: CHROME_MODE,
    port: await bosPort(),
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
  });

  if (typeof sonuc?.cleanup === 'function') {
    await sonuc.cleanup();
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
