import assert from 'node:assert/strict';
import {test} from 'node:test';
import {BASKI_TURLERI, baskiAyari, kagitAyari, kagitPayi} from '../src/kit/baski-hesap.ts';

test('tram telefonda seçilecek aralıkta kalır', () => {
  for (const tur of BASKI_TURLERI) {
    assert.equal(baskiAyari(tur, 1).aralik, 6);
    assert.equal(baskiAyari(tur, 500).aralik, 40);
    assert.equal(baskiAyari(tur, 14).aralik, 14);
  }
});

test('bilinmeyen baskı adı açık hata verir', () => {
  assert.throws(() => baskiAyari('tram'), /Bilinmeyen baskı: "tram"/);
});

test('efekt verilmeyen kâğıt sağlamdır', () => {
  const a = kagitAyari({});
  assert.equal(a.yirt.progress, 0);
  assert.equal(a.puruz.amount, 0);
});

test('yırtılan parça tuval dışına taşmaz', () => {
  assert.ok(kagitPayi(900, 720, true) >= 450 + 720 * Math.sin((9 * Math.PI) / 180));
  assert.ok(kagitPayi(440, 700, true) >= 350);
  assert.equal(kagitPayi(900, 720, false), 60);
});

test('yırtılma 0..1 dışına taşmaz', () => {
  assert.equal(kagitAyari({yirt: -1}).yirt.progress, 0);
  assert.equal(kagitAyari({yirt: 3}).yirt.progress, 2);
});
