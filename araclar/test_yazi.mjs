import assert from 'node:assert/strict';
import test from 'node:test';
import {duzMetin, harfler, parcala, sirali} from '../src/kit/yazi-hesap.ts';

test('işaretler parçalanır', () => {
  assert.deepEqual(parcala('BU *TEK* İMZA'), [{metin: 'BU '}, {metin: 'TEK', isaret: true}, {metin: ' İMZA'}]);
  assert.deepEqual(parcala('O [HIRSIZ>KAHRAMAN]'), [{metin: 'O '}, {metin: 'HIRSIZ', yeni: 'KAHRAMAN'}]);
  assert.deepEqual(parcala('DÜZ 2 * 3'), [{metin: 'DÜZ 2 * 3'}]);
  assert.deepEqual(parcala(''), []);
});

test('ölçümde uzun sözcük yer tutar', () => {
  assert.equal(duzMetin('O [HIRSIZ>KAHRAMAN]'), 'O KAHRAMAN');
  assert.equal(duzMetin('O [KAHRAMAN>HIRSIZ] *MI*'), 'O KAHRAMAN MI');
});

test('Türkçe harfler bölünmez', () => {
  assert.deepEqual(harfler('İĞÜŞ'), ['İ', 'Ğ', 'Ü', 'Ş']);
  assert.equal(harfler('I\u0307Ş').length, 2);
});

test('sıralı giriş 0 da başlar, 1 de biter, sırayı bozmaz', () => {
  for (const n of [1, 2, 9]) {
    for (let i = 0; i < n; i++) {
      assert.ok(sirali(0, i, n) < 1e-6);
      assert.equal(sirali(1, i, n), 1);
      if (i) assert.ok(sirali(0.5, i, n) <= sirali(0.5, i - 1, n));
    }
  }
});
