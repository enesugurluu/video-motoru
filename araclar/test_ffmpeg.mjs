import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {mkdirSync, mkdtempSync, rmSync, symlinkSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';
import {ciktilar, KOK, tamFfmpeg, yasak} from './ffmpeg.mjs';

const sahteProje = (t) => {
  const kok = mkdtempSync(join(tmpdir(), 'ffmpeg-test-'));
  t.after(() => rmSync(kok, {recursive: true, force: true}));
  mkdirSync(join(kok, 'src', 'videolar', 'deneme'), {recursive: true});
  mkdirSync(join(kok, 'icerik', 'cikti'), {recursive: true});
  symlinkSync(join(kok, 'icerik', 'cikti'), join(kok, 'cikti'), 'junction');
  return kok;
};

test('çıktı yolları bütün yazımlarla bulunur', () => {
  assert.deepEqual(ciktilar(['edit', 'a.mp4', '-o', 'b.mp4']), ['b.mp4']);
  assert.deepEqual(ciktilar(['edit', 'a.mp4', '-ob.mp4', '--output=c.gif', '--output', 'd.png']), ['b.mp4', 'c.gif', 'd.png']);
  assert.deepEqual(ciktilar(['edit', 'a.mp4', '--captions-to', 'x.srt', '--captions-to', 'track']), ['x.srt']);
  assert.deepEqual(ciktilar(['check', 'a.mp4']), []);
});

test('motorun ürettiği videonun üstüne yazılamaz', (t) => {
  const kok = sahteProje(t);
  assert.match(yasak('cikti/deneme.mp4', kok), /motor üretir/);
  assert.match(yasak('./cikti/../cikti/DENEME.MP4', kok) ?? '', /motor üretir/);
  // Dizin bağlantısının öbür ucundan verilen yol da aynı dosyadır
  assert.match(yasak(join(kok, 'icerik', 'cikti', 'deneme.mp4'), kok), /motor üretir/);
  assert.match(yasak('cikti/.iz/deneme.zip', kok), /kaynağıdır/);
  assert.match(yasak('src/kit/x.png', kok), /kaynağıdır/);
  assert.match(yasak('seslendirme/deneme.wav', kok), /kaynağıdır/);
});

test('ayrı ada ve ayrı klasöre yazılabilir', (t) => {
  const kok = sahteProje(t);
  for (const y of ['cikti/duzenle/deneme.mp4', 'cikti/deneme.gif', 'cikti/deneme-kisa.mp4', 'cikti/baska.mp4', '.gecici/a.mp4'])
    assert.equal(yasak(y, kok), null, y);
});

test('FFmpeg olmayan yerde null döner', () => {
  assert.equal(tamFfmpeg({PATH: tmpdir(), LOCALAPPDATA: join(tmpdir(), 'yok')}), null);
});

test('Remotion ile gelen kısıtlı FFmpeg tam sayılmaz', () => {
  const kisitli = join(KOK, 'node_modules', '@remotion', 'compositor-win32-x64-msvc');
  assert.equal(tamFfmpeg({PATH: '', FFMPEG_KLASORU: kisitli}), null);
});

const kos = (args, ortam = {}) =>
  spawnSync(process.execPath, [join(KOK, 'araclar', 'ffmpeg.mjs'), ...args], {encoding: 'utf8', env: {...process.env, ...ortam}});

test('genel kurulum ve motor dosyası komut satırında durdurulur', () => {
  const kurulum = kos(['setup']);
  assert.equal(kurulum.status, 1);
  assert.match(kurulum.stderr, /genel ajan klasörlerine/);
  const kaynak = kos(['edit', 'x.mp4', '-o', 'src/x.mp4', '--overwrite']);
  assert.equal(kaynak.status, 1);
  assert.match(kaynak.stderr, /cikti\/duzenle\/x\.mp4/);
});
