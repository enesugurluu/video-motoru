import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {cizgiKes, haritaHali, haritaKur, izdusum, rotaNoktalari, seyrelt, ulkeBul, yakinKopya} from '../src/kit/harita-hesap.ts';

const veri = JSON.parse(readFileSync(new URL('../src/kit/harita-veri.json', import.meta.url), 'utf8'));
const u = haritaKur(veri);
const [G, H] = [1080, 1920];
const yakin = (a, b, pay = 1e-6) => assert.ok(Math.abs(a - b) <= pay, `${a} != ${b}`);
const icinde = ([x, y], h) => {
  let ic = false;
  for (let i = 0; i < h.length; i += 2) {
    const j = (i + h.length - 2) % h.length;
    if ((h[i + 1] > y) !== (h[j + 1] > y) && x < ((h[j] - h[i]) * (y - h[i + 1])) / (h[j + 1] - h[i + 1]) + h[i]) ic = !ic;
  }
  return ic;
};
const kimde = (b, e) => Object.keys(veri).filter((k) => veri[k].p.some((c) => icinde([b * 100, e * 100], c[0])));

test('şehirler doğru ülkede', () => {
  for (const [kod, b, e] of [['TUR', 32.86, 39.93], ['DEU', 13.4, 52.52], ['USA', -98, 39], ['JPN', 138.5, 36.2], ['UKR', 34.3, 45.3], ['CYN', 33.6, 35.25], ['BRA', -47.9, -15.8]]) assert.deepEqual(kimde(b, e), [kod]);
});

test('her ülkenin sonlu kutusu, ortası ve benzersiz adı var', () => {
  for (const x of Object.values(u)) assert.ok([...x.kutu, ...x.orta].every(Number.isFinite), x.kod);
  assert.equal(new Set(Object.values(u).map((x) => x.ad)).size, Object.keys(u).length);
});

test('ülke koduyla ve Türkçe adıyla bulunur, yanlış ad açıklanır', () => {
  assert.equal(ulkeBul(u, 'TUR').ad, 'Türkiye');
  assert.equal(ulkeBul(u, 'ispanya').kod, 'ESP');
  assert.throws(() => ulkeBul(u, 'Almanca'), /"Almanca" yok.*Almanya \(DEU\)/);
});

test('uzak parçalar kadrajı bozmaz', () => {
  const [x0, , x1] = u.USA.kutu;
  assert.ok(x0 > -130 && x1 < -60);
  assert.ok(u.FRA.kutu[0] > -10);
});

test('ülke kadraja sığar', () => {
  const {x, y, k} = haritaHali(u, [{t: 0, ulke: ['TUR', 'GRC']}], 0, G, H);
  for (const kod of ['TUR', 'GRC']) {
    const [a, b, c, d] = u[kod].kutu;
    assert.ok(G / 2 + (a - x) * k >= 0 && G / 2 + (c - x) * k <= G);
    assert.ok(H / 2 + (b - y) * k >= 0 && H / 2 + (d - y) * k <= H);
  }
});

test('km kadrajın gerçek genişliğidir', () => {
  const {k} = haritaHali(u, [{t: 0, yer: [0, 60], km: 1000}], 0, G, H);
  yakin(((G / k) * 40075 * Math.cos(Math.PI / 3)) / 360, 1000, 0.01);
});

test('kamera kare anlarında tam yerinde, arada tek yönde yakınlaşır', () => {
  const kareler = [{t: 0, yer: [10, 50], km: 8000}, {t: 2, yer: [29, 41], km: 600}];
  const son = haritaHali(u, kareler, 2, G, H);
  yakin(son.x, 29);
  yakin(son.y, izdusum([29, 41])[1]);
  let once = 0;
  for (let t = 0; t <= 2.5; t += 0.1) {
    const {k} = haritaHali(u, kareler, t, G, H);
    assert.ok(k >= once - 1e-9);
    once = k;
  }
});

test('Pasifik kısa yoldan geçilir', () => {
  const orta = haritaHali(u, [{t: 0, yer: [139, 35], km: 9000}, {t: 2, yer: [-122, 37], km: 9000}], 1, G, H);
  assert.ok(orta.x > 180 && orta.x < 200);
  const n = rotaNoktalari([[139, 35], [-122, 37]], 0);
  assert.ok(n.every((a, i) => !i || Math.abs(a[0] - n[i - 1][0]) < 10));
  yakin(n.at(-1)[0], 238, 1e-6);
  yakin(yakinKopya(-122, 180), 238);
});

test('rota uçlardan geçer, kavis yukarı kıvırır', () => {
  for (const [a, b] of [[[2, 48], [13, 52]], [[13, 52], [2, 48]]]) {
    const n = rotaNoktalari([a, b], 0.2);
    yakin(n[0][0], a[0]);
    yakin(n.at(-1)[1], izdusum(b)[1]);
    assert.ok(n[24][1] < (n[0][1] + n.at(-1)[1]) / 2);
  }
  assert.throws(() => rotaNoktalari([[1, 1]]), /en az iki yer/);
});

test('çizgi uzunluğa göre kesilir', () => {
  const n = [[0, 0], [10, 0], [10, 30]];
  assert.deepEqual(cizgiKes(n, 0.5).yol, [[0, 0], [10, 0], [10, 10]]);
  yakin(cizgiKes(n, 0.5).aci, 90);
  assert.deepEqual(cizgiKes(n, 1).yol, n);
});

test('seyreltme uçları korur, yakın noktaları atar', () => {
  const n = [[0, 0], [0.01, 0], [1, 0], [1.01, 0], [2, 0]];
  assert.deepEqual(seyrelt(n, 0.1), [[0, 0], [1, 0], [2, 0]]);
  assert.deepEqual(seyrelt([[180, 1], [180, 1.01], [170, 1]], 5), [[180, 1], [180, 1.01], [170, 1]]);
});

test('eksik kare açık hata verir', () => {
  assert.throws(() => haritaHali(u, [{t: 0}], 0, G, H), /ulke ya da yer gerekli/);
  assert.throws(() => haritaHali(u, [{t: 0, yer: [1, 1]}], 0, G, H), /km gerekli/);
});
