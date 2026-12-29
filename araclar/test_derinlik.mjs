import assert from 'node:assert/strict';
import test from 'node:test';
import {kameraHali, katmanDonusumu, mesafe, sakin} from '../src/kit/derinlik-hesap.ts';

const [EN, BOY] = [1080, 1920];
const duz = (x) => x;
/** Katmandaki noktanın ekrandaki yeri (dönüşsüz). */
const ekran = (k, u, px, py) => {
  const d = katmanDonusumu(k, u, EN, BOY);
  return [EN / 2 + (px - d.x) * d.olcek, BOY / 2 + (py - d.y) * d.olcek];
};
const yakin = (a, b) => assert.ok(Math.abs(a - b) < 1e-6, `${a} != ${b}`);

test('kamera dururken her katman birebir ekran koordinatındadır', () => {
  for (const u of [0.5, 1, 2, 6]) {
    const [x, y] = ekran({x: 540, y: 960, z: 1, r: 0}, u, 123, 456);
    yakin(x, 123);
    yakin(y, 456);
  }
});

test('odak düzlemi eski düz kamerayla aynıdır', () => {
  const k = {x: 700, y: 500, z: 1.8, r: 0};
  const [x, y] = ekran(k, 1, 300, 400);
  yakin(x, 540 + (300 - 700) * 1.8);
  yakin(y, 960 + (400 - 500) * 1.8);
});

test('kayarken yakın katman çok, uzak katman az yer değiştirir', () => {
  const kayma = (u) => 540 - ekran({x: 640, y: 960, z: 1, r: 0}, u, 540, 960)[0];
  yakin(kayma(1), 100);
  yakin(kayma(0.5), 200);
  yakin(kayma(4), 25);
});

test('yaklaşırken yakın katman daha çok büyür, kameranın arkasına geçen çizilmez', () => {
  const o = (u, z) => katmanDonusumu({x: 540, y: 960, z, r: 0}, u, EN, BOY)?.olcek;
  assert.ok(o(0.6, 1.5) > o(1, 1.5) && o(1, 1.5) > o(3, 1.5) && o(3, 1.5) > 1);
  assert.equal(o(0.5, 2), undefined);
  yakin(mesafe(1, 0.7), 0.7);
});

test('varsayılan ivme en çok 1,5 kat hızlanır', () => {
  const hiz = Math.max(...Array.from({length: 100}, (_, i) => (sakin((i + 1) / 100) - sakin(i / 100)) * 100));
  assert.ok(hiz <= 1.5 && sakin(0) === 0 && sakin(1) === 1);
});

test('kareler arası geçiş uçlarda tam oturur, kareye özel ease kullanılır', () => {
  const kareler = [{t: 1, z: 1}, {t: 2, x: 740, z: 4}, {t: 3, x: 540, z: 4, ease: () => 1}];
  const h = (t) => kameraHali(t, kareler, duz, EN, BOY);
  assert.deepEqual(h(0), {x: 540, y: 960, z: 1, r: 0});
  yakin(h(1.5).z, 2);
  yakin(h(1.5).x, 640);
  yakin(h(2.1).x, 540);
  yakin(h(9).z, 4);
  assert.deepEqual(kameraHali(1, [], duz, EN, BOY), {x: 540, y: 960, z: 1, r: 0});
});
