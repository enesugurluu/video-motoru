import assert from 'node:assert/strict';
import test from 'node:test';
import {ACIKLIK, dalis, ekranCevresi, evreler, goz, kaplamaOlcegi, orta, seritCevresi} from '../src/kit/gecis-hesap.ts';

const [EN, BOY] = [1080, 1920];
const KOSELER = [[0, 0], [EN, 0], [EN, BOY], [0, BOY]];
const icinde = ([px, py], c) => {
  let ic = false;
  for (let i = 0, j = c.length - 1; i < c.length; j = i++) {
    const [[xi, yi], [xj, yj]] = [c[i], c[j]];
    if (yi > py !== yj > py && px < ((xj - xi) * (py - yi)) / (yj - yi) + xi) ic = !ic;
  }
  return ic;
};
const ORAN = {Buyutec: 1, Telefon: 240 / 420, Ekran: 440 / 360, Cerceve: 1.1, Kilit: 280 / 340, Kapi: 340 / 420};
const yakin = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) < e, `${a} != ${b}`);

test('dalış bitince her açıklık bütün ekranı kaplar', () => {
  for (const [ad, f] of Object.entries(ACIKLIK)) {
    for (const o of ad === 'Kapi' ? [{}, {tur: 'hastane'}] : [{}]) {
      const y = {x: 120, y: 1000, g: 420, h: 420 / ORAN[ad], aci: 17};
      const a = f(o, 1);
      const c = ekranCevresi(dalis(1, a, y, EN, BOY), a, y);
      for (const k of KOSELER) assert.ok(icinde(k, c), `${ad} köşeyi kaplamıyor: ${k}`);
    }
  }
});

test('dalış başlarken nesne yerindedir, eski sahne oynamaz', () => {
  const y = {x: 100, y: 500, g: 400, h: 400, aci: 20};
  const d = dalis(0, ACIKLIK.Buyutec({}, 1), y, EN, BOY);
  assert.deepEqual([d.olcek, Math.abs(d.r)], [1, 0]);
  assert.deepEqual(d.konum, d.merkez);
});

test('dalış sonunda açıklık ortada ve düzdür', () => {
  const d = dalis(1, ACIKLIK.Telefon({}, 1), {x: 600, y: 300, g: 300, h: 525, aci: -9}, EN, BOY);
  yakin(d.konum[0], 540);
  yakin(d.konum[1], 960);
  yakin(d.r, 9);
  yakin(d.olcek, d.son);
});

test('ölçek: kare açıklık ekranın uzun kenarına göre büyür', () => {
  yakin(kaplamaOlcegi([[0, 0], [100, 0], [100, 100], [0, 100]], EN, BOY), 19.2 * 1.02);
});

test('kapı kapalıyken açıklık yoktur, sonra genişler', () => {
  const en = (k, o) => { const x = ACIKLIK.Kapi(o, k).sekil.map((n) => n[0]); return Math.max(...x) - Math.min(...x); };
  for (const o of [{}, {tur: 'hastane'}]) assert.ok(en(0, o) < 1e-9 && en(0.5, o) > 0 && en(1, o) > en(0.5, o));
  assert.deepEqual(evreler('Kapi', 0.1).map((x) => x > 0), [true, false]);
  assert.deepEqual(evreler('Buyutec', 0.1), [1, 0.1]);
  assert.deepEqual(evreler('Kapi', 1), [1, 1]);
  assert.deepEqual([goz('Buyutec', 0), goz('Buyutec', 0.2), goz('Kapi', 0)], [0, 1, 1]);
});

test('şerit ortası verilen noktadır', () => {
  const [x, y] = orta(seritCevresi(300, 700, 50, -12));
  yakin(x, 300);
  yakin(y, 700);
});
