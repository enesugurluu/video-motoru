import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import {fileURLToPath} from 'node:url';
import {
  PENCERE,
  RENKLER,
  anHali,
  birlestir,
  capaCevir,
  gecerliAnlar,
  genislet,
  sahneD,
  sahneninAnlari,
} from '../src/kit/an-hesap.ts';

const KOK = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const [EN, BOY] = [1080, 1920];
const yakin = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) < e, `${a} != ${b}`);

/** Dönüşüm sonrası ekranın 4 köşesi hâlâ içerik dikdörtgeninin içinde mi? */
const ekraniKaplar = (h) => {
  const rad = (h.r * Math.PI) / 180;
  const c = Math.cos(rad);
  const s = Math.sin(rad);
  for (const [cx, cy] of [[-EN / 2, -BOY / 2], [EN / 2, -BOY / 2], [EN / 2, BOY / 2], [-EN / 2, BOY / 2]]) {
    const dx = cx - h.x;
    const dy = cy - h.y;
    const ux = (dx * c + dy * s) / h.olcek;
    const uy = (-dx * s + dy * c) / h.olcek;
    if (Math.abs(ux) > EN / 2 + 1e-6 || Math.abs(uy) > BOY / 2 + 1e-6) return false;
  }
  return true;
};

test('pencere dışında null, başta kapalı sonda açıktır', () => {
  for (const [tur, [bas, son]] of Object.entries(PENCERE)) {
    const a = {t: 5, an: tur};
    assert.equal(anHali(bas - 0.001, a), null, `${tur} öncesi null olmalı`);
    assert.notEqual(anHali(bas, a), null, `${tur} başında etkin olmalı`);
    assert.notEqual(anHali(son - 0.001, a), null, `${tur} sonundan hemen önce etkin olmalı`);
    assert.equal(anHali(son, a), null, `${tur} sonunda null olmalı`);
    assert.equal(anHali(son + 0.1, a), null, `${tur} sonrası null olmalı`);
  }
});

test('carpma ve ifsa boyunca sarsıntı kenarda boşluk açmaz', () => {
  for (const tur of ['carpma', 'ifsa']) {
    const [bas, son] = PENCERE[tur];
    for (const guc of [0.3, 1, 1.5]) {
      const a = {t: 5, an: tur, guc};
      for (let d = bas; d < son; d += 0.005) {
        const h = anHali(d, a);
        assert.ok(h && ekraniKaplar(h), `${tur} guc=${guc} d=${d.toFixed(3)} kenar açtı`);
      }
    }
  }
});

test('savurma iki yanda zıt yönlü ve anda en büyüktür', () => {
  const a1 = {t: 10, an: 'savurma', yon: 1};
  const a2 = {t: 10, an: 'savurma', yon: -1};
  const onc = anHali(-0.001, a1);
  const son = anHali(0, a1);
  assert.ok(onc.x < 0 && son.x > 0, 'yon=1 için önce sola sonra sağdan');
  yakin(son.x, EN);
  yakin(son.bulanik, 70);
  yakin(son.akis, 1);

  const ters = anHali(0, a2);
  yakin(ters.x, -EN);
  assert.ok(anHali(-0.001, a2).x > 0);

  // Anın iki yanında merkeze yaklaştıkça büyür
  assert.ok(Math.abs(anHali(-0.01, a1).x) > Math.abs(anHali(-0.1, a1).x));
  assert.ok(Math.abs(anHali(0.01, a1).x) > Math.abs(anHali(0.15, a1).x));

  // guc yalnız bulanik değerini çarpar
  const guclu = anHali(0, {t: 10, an: 'savurma', yon: 1, guc: 1.5});
  yakin(guclu.x, son.x);
  yakin(guclu.akis, son.akis);
  yakin(guclu.bulanik, 70 * 1.5);
});

test('sınır karesinde çıkan sahne giriş, giren sahne çıkış çizmez', () => {
  // t = 13.61 (30 fps'de 408.3 -> 408. kare = 13.60 sn): yeni sahne 408. karede başlar
  const sav = {t: 13.61, an: 'savurma', yon: 1};
  const dGiren = sahneD(408 / 30, 13.61, 13.61, 20);
  assert.ok(dGiren >= 0);
  assert.ok(anHali(dGiren, sav).x > 0);

  const dCikan = sahneD(407 / 30, 13.61, 0, 13.61);
  assert.ok(dCikan < 0);
  assert.ok(anHali(dCikan, sav).x < 0);

  // Kesirli kare / uzatılmış zamanda çıkan sahne son anı biraz geçse bile çıkış yönünde kalır
  const dCikanTasma = sahneD(13.625, 13.62, 0, 13.62);
  yakin(dCikanTasma, -0.001);
  assert.ok(anHali(dCikanTasma, {t: 13.62, an: 'savurma', yon: 1}).x < 0);

  // ifsa sınırda: çıkan sahne hazırlığı, giren sahne vuruşu çizer
  const ifsa = {t: 13.61, an: 'ifsa'};
  const hCik = anHali(sahneD(13.62, 13.61, 0, 13.61), ifsa);
  const hGir = anHali(sahneD(408 / 30, 13.61, 13.61, 20), ifsa);
  assert.ok(hCik.karartma > 0 && hCik.parlama === 0);
  assert.ok(hGir.parlama > 0 && hGir.karartma === 0);
});

test('yarik sıfırda başlar, 70*guc açılır ve sıfırda biter', () => {
  const a = {t: 4, an: 'yarik', guc: 1.2};
  yakin(anHali(0, a).yarik, 0);
  yakin(anHali(0.02, a).yarik, 35 * 1.2);
  yakin(anHali(0.04, a).yarik, 70 * 1.2);
  yakin(anHali(0.22, a).yarik, 70 * 1.2);
  assert.ok(anHali(0.30, a).yarik < 70 * 1.2 && anHali(0.30, a).yarik > 0);
  assert.ok(anHali(0.449, a).yarik < 0.2);
  assert.equal(anHali(0.45, a), null);
});

test('vuruş sonraki sahneye sızmaz, yalnız savurma ve ifsa önceki sahneye uzanır', () => {
  const {anlar} = gecerliAnlar(
    [
      {t: 4.9, an: 'carpma'},
      {t: 6.0, an: 'ifsa'},
      {t: 10.0, an: 'savurma'},
      {t: 12.0, an: 'carpma'},
    ],
    (t) => t,
  );
  // İkinci sahne [5, 10): 4.9'daki carpma sızmaz; 10.0'daki savurma hazırlığı girer
  const s2 = sahneninAnlari(anlar, null, 5, 10);
  assert.deepEqual(s2.map((a) => [a.an, a.tv]), [['ifsa', 6.0], ['savurma', 10.0]]);

  // İlk sahne [0, 5): 6.0'daki ifsa (-1.5 -> 4.5 < 5) girer
  const s1 = sahneninAnlari(anlar, null, 0, 5);
  assert.deepEqual(s1.map((a) => [a.an, a.tv]), [['carpma', 4.9], ['ifsa', 6.0]]);

  // 12.0'daki carpma [5, 10) sahnesine girmez
  assert.ok(!s2.some((a) => a.tv === 12.0));

  // ifsa vuruş kuyruğu sonraki sahneye sızmaz
  const {anlar: ifsaList} = gecerliAnlar([{t: 4.9, an: 'ifsa'}], (t) => t);
  assert.deepEqual(sahneninAnlari(ifsaList, null, 5, 10), []);
});

test('kancada doğru anlar seçilir', () => {
  const {anlar: ana} = gecerliAnlar(
    [
      {t: 0.5, an: 'carpma'},
      {t: 3.0, an: 'savurma'},
      {t: 5.0, an: 'deklansor'},
    ],
    (t) => t,
  );
  const {anlar: kanca} = gecerliAnlar([{t: 0.2, an: 'nabiz'}], (t) => t);

  // kanca = null -> asıl anlar
  assert.deepEqual(
    sahneninAnlari(ana, null, 0, 3).map((a) => a.an),
    ['carpma', 'savurma'],
  );
  // kanca = [] -> ilk sahnenin asıl anları kalkar, sonraki sahnenin savurması kalır
  assert.deepEqual(
    sahneninAnlari(ana, [], 0, 3).map((a) => a.an),
    ['savurma'],
  );
  // kanca = [nabiz] -> ilk sahne kancanın anını + 3.0 savurmasını alır
  assert.deepEqual(
    sahneninAnlari(ana, kanca, 0, 3).map((a) => a.an),
    ['nabiz', 'savurma'],
  );
  // İkinci sahne kancadan etkilenmez
  assert.deepEqual(
    sahneninAnlari(ana, kanca, 3, 8).map((a) => a.an),
    ['savurma', 'deklansor'],
  );
});

test('gecerliAnlar geçersiz satırları ve 0,6 sn altı aralığı kırpmadan atar', () => {
  const {anlar, uyarilar} = gecerliAnlar(
    [
      {t: 2.0, an: 'carpma'},
      {t: 2.4, an: 'nabiz'}, // 0.4 sn -> atılır
      {t: 2.7, an: 'deklansor'}, // 2.0'a 0.7 sn -> kalır
      {t: 1.0, an: 'ifsa'}, // < 1.5 -> atılır
      {t: 4.0, an: 'patlama'}, // bilinmeyen tür
      {t: 5.0, an: 'carpma', guc: 2.0}, // kırpılmaz, atılır
      {t: 6.0, an: 'carpma', yon: 1}, // savurma dışı yon
      {t: 7.0, an: 'carpma', renk: 'mor'}, // bilinmeyen renk
    ],
    (t) => t,
  );
  assert.deepEqual(anlar.map((a) => [a.an, a.tv]), [['carpma', 2.0], ['deklansor', 2.7]]);
  assert.equal(uyarilar.length, 6);
});

test('birlestir dönüşümleri kurala göre birleştirir', () => {
  const a1 = {t: 5, tv: 5, an: 'yarik', renk: 'sari'};
  const a2 = {t: 5.1, tv: 5.1, an: 'yarik', renk: 'mavi'};
  const h1 = {...anHali(0.1, a1), olcek: 1.1, x: 10, y: -5, r: 1, bulanik: 20};
  const h2 = {...anHali(0.1, a2), olcek: 1.2, x: -3, y: 8, r: -0.4, bulanik: 45};
  const b = birlestir([{an: a1, hal: h1}, {an: a2, hal: h2}]);
  yakin(b.olcek, 1.32);
  yakin(b.x, 7);
  yakin(b.y, 3);
  yakin(b.r, 0.6);
  yakin(b.bulanik, 45);
  yakin(b.yarik, 70);
  assert.equal(b.yarikRenk, 'mavi');
});

test('eşzamanlılık: uzatılmış çapada cevir(t) esitle.py ile uyumludur', () => {
  // esitle.genislet([[0, 0], [2, 5], [4, 7]]) -> [(0, 0), (0.5, 0.5), (2, 5), (4, 7)]
  const n1 = genislet([[0, 0], [2, 5], [4, 7]]);
  for (const [t, beklenen] of [[0, 0], [0.3, 0.3], [0.5, 0.5], [1.0, 2.0], [1.5, 3.5], [2.0, 5.0], [3.25, 6.25], [4.0, 7.0]]) {
    assert.ok(Math.abs(capaCevir(n1, t, 0) - beklenen) <= 1 / 30);
  }
  // Kısa uzatılmış bölüm: h = min(0.5, 0.5 * 0.6) = 0.3
  const n2 = genislet([[0, 0], [0.5, 1.5], [2, 3]]);
  for (const [t, beklenen] of [[0.3, 0.3], [0.4, 0.9], [1.25, 2.25]]) {
    assert.ok(Math.abs(capaCevir(n2, t, 0) - beklenen) <= 1 / 30);
  }
});

test('an türü ve renk adları an_ses.py ve temel.ts ile birebir aynıdır', () => {
  const sesMetin = fs.readFileSync(path.join(KOK, 'araclar', 'an_ses.py'), 'utf8');
  const anBlok = sesMetin.match(/AN_SESLER[\s\S]*?=\s*\{([\s\S]*?)\n\}/)?.[1];
  assert.ok(anBlok, 'an_ses.py içinde AN_SESLER bulunamadı');
  const sesTurleri = [...anBlok.matchAll(/^ {4}"([^"]+)":/gm)].map((m) => m[1]).sort();
  assert.deepEqual(Object.keys(PENCERE).sort(), sesTurleri);

  const temelMetin = fs.readFileSync(path.join(KOK, 'src', 'kit', 'temel.ts'), 'utf8');
  const rBlok = temelMetin.match(/export const R = \{([\s\S]*?)\} as const;/)?.[1];
  assert.ok(rBlok, 'temel.ts içinde R bulunamadı');
  const temelRenkler = [...rBlok.matchAll(/^\s*([a-z]+):/gm)].map((m) => m[1]).sort();
  assert.deepEqual([...RENKLER].sort(), temelRenkler);
  const pyRenkler = sesMetin.match(/^RENKLER[^=]*= \(([^)]*)\)/m)?.[1].match(/[a-z]+/g)?.sort();
  assert.deepEqual(pyRenkler, temelRenkler);
});
