// Bitmiş videoyu ya da eldeki çekimi düzenler: ffmpeg-skill'i (npm) motorun kurallarıyla çalıştırır.
//   npm run ffmpeg -- edit cikti/ornek.mp4 -o cikti/duzenle/ornek.gif --first 3 --width 480
// - Tam FFmpeg'i bulur. Motorun render'ı Remotion ile gelen kısıtlı FFmpeg'i kullanmayı sürdürür.
// - Motorun ürettiği dosyaların üstüne yazdırmaz: parça render onları kare kare tanır (cikti/.iz).
// - Önbellek ve konuşma modeli .ffmpeg-skill/ içinde kalır; ajanların genel ayarlarına dokunmaz.
import {spawn, spawnSync} from 'node:child_process';
import {existsSync, readdirSync, realpathSync} from 'node:fs';
import {basename, delimiter, dirname, extname, join, relative, resolve, sep} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

export const KOK = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const REMOTION = join('node_modules', '@remotion', 'compositor-win32-x64-msvc');
// Yalnız ölçen komutlar kısıtlı FFmpeg ile de çalışır
const OLCENLER = new Set(['check', 'probe', 'doctor', 'contract', '--version', '--help']);
const EXE = process.platform === 'win32' ? '.exe' : '';

/** Var olmayan son parçaları koruyarak dizin bağlantılarını çözer (cikti -> D:\Kupur\cikti). */
const gercekYol = (yol) => {
  const tam = resolve(yol);
  if (existsSync(tam)) return realpathSync.native(tam);
  const ust = dirname(tam);
  return ust === tam ? tam : join(gercekYol(ust), basename(tam));
};
const icinde = (yol, klasor) => {
  const g = relative(klasor, yol);
  return g !== '' && g !== '..' && !g.startsWith('..' + sep) && !/^[a-z]:/i.test(g);
};

/** Komuttaki çıktı yolları: -o X, -oX, --output X, --output=X, --captions-to X. */
export const ciktilar = (argv) => {
  const s = [];
  argv.forEach((a, i) => {
    if (['-o', '--output', '--captions-to'].includes(a) && argv[i + 1]) s.push(argv[i + 1]);
    else if (/^--(output|captions-to)=/.test(a)) s.push(a.slice(a.indexOf('=') + 1));
    else if (/^-o./.test(a)) s.push(a.slice(2).replace(/^=/, ''));
  });
  return s.filter((x) => x !== 'track');
};

/** Çıktı motorun kendi dosyasıysa nedenini, değilse null döndürür. */
export const yasak = (cikti, kok = KOK) => {
  const yol = gercekYol(resolve(kok, cikti));
  for (const k of ['cikti/.iz', 'seslendirme', 'public', 'src', 'arsiv', 'altyazi'])
    if (icinde(yol, gercekYol(join(kok, k)))) return `${k}/ motorun kaynağıdır`;
  const kucuk = (x) => x.toLowerCase();
  if (kucuk(dirname(yol)) !== kucuk(gercekYol(join(kok, 'cikti'))) || !['.mp4', '.srt'].includes(kucuk(extname(yol)))) return null;
  const ad = basename(yol, extname(yol));
  return existsSync(join(kok, 'src', 'videolar', ad)) ? `cikti/${basename(yol)} dosyasını motor üretir` : null;
};

/** ffmpeg ve ffprobe'un birlikte durduğu, düzenlemeye yeten (overlay ve f32le bilen) klasör. */
export const tamFfmpeg = (ortam = process.env) => {
  const yerel = ortam.LOCALAPPDATA ? join(ortam.LOCALAPPDATA, 'Microsoft', 'WinGet') : null;
  const adaylar = [ortam.FFMPEG_KLASORU, ...(ortam.PATH ?? ortam.Path ?? '').split(delimiter), yerel && join(yerel, 'Links')];
  // Winget'in PATH değişikliğini açık duran terminaller görmez: paket klasörüne de bakılır
  const paketler = yerel && join(yerel, 'Packages');
  if (paketler && existsSync(paketler))
    for (const p of readdirSync(paketler).filter((x) => x.startsWith('Gyan.FFmpeg')))
      for (const s of readdirSync(join(paketler, p))) adaylar.push(join(paketler, p, s, 'bin'));
  return adaylar.find((k) => {
    if (!k || !existsSync(join(k, 'ffmpeg' + EXE)) || !existsSync(join(k, 'ffprobe' + EXE))) return false;
    const sor = (...a) => spawnSync(join(k, 'ffmpeg' + EXE), ['-hide_banner', ...a], {encoding: 'utf8'}).stdout ?? '';
    return /\boverlay\b/.test(sor('-filters')) && /\bf32le\b/.test(sor('-muxers'));
  }) ?? null;
};

const hata = (metin) => {
  console.error(`HATA: ${metin}`);
  return 1;
};

export const calistir = async (argv) => {
  const komut = argv[0] ?? '--help';
  if (komut === 'setup' && argv[1] !== 'speech')
    return hata("'setup' genel ajan klasörlerine yazar; motorda gerekmez. Yalnız konuşma modeli için: npm run ffmpeg -- setup speech");
  for (const c of ciktilar(argv)) {
    const neden = yasak(c);
    if (neden) return hata(`${neden}; üstüne yazılmaz. Başka yer ver, ör. -o cikti/duzenle/${basename(c)}`);
  }
  const program = join(KOK, 'node_modules', 'ffmpeg-skill', 'bin', 'ffmpeg-skill.js');
  if (!existsSync(program)) return hata("ffmpeg-skill kurulu değil. Çözüm: npm install");
  let klasor = tamFfmpeg();
  if (!klasor) {
    if (!OLCENLER.has(komut) && !argv.includes('--help'))
      return hata('Düzenleme için tam FFmpeg gerekli. Çözüm: winget install --id Gyan.FFmpeg.Essentials -e  (başka yerdeyse FFMPEG_KLASORU ortam değişkeni)');
    klasor = join(KOK, REMOTION);
  }
  const ortam = {...process.env};
  const yolAdi = Object.keys(ortam).find((k) => k.toUpperCase() === 'PATH') ?? 'PATH';
  ortam[yolAdi] = klasor + delimiter + (ortam[yolAdi] ?? '');
  ortam.FFMPEG_SKILL_CACHE ??= join(KOK, '.ffmpeg-skill', 'onbellek');
  ortam.FFMPEG_SKILL_MODELS ??= join(KOK, '.ffmpeg-skill', 'modeller');
  return new Promise((bitti) => {
    const p = spawn(process.execPath, [program, ...argv], {cwd: KOK, env: ortam, stdio: 'inherit'});
    p.on('error', (e) => bitti(hata(e.message)));
    p.on('exit', (kod) => bitti(kod ?? 1));
  });
};

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) process.exitCode = await calistir(process.argv.slice(2));
