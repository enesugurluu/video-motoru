/** Yazı hareketlerinin metin işaretleri. Remotion'dan bağımsızdır: araclar/test_yazi.mjs doğrudan dener. */

/** isaret: *...* içindeki bölüm. yeni: [eski>yeni] içindeki yeni sözcük (metin o zaman eskidir). */
export type Parca = {metin: string; isaret?: boolean; yeni?: string};

const DESEN = /\*([^*\n]+)\*|\[([^\]>\n]+)>([^\]>\n]+)\]/g;

/** Tek satırı işaretlerine göre böler. "O bir [HIRSIZ>KAHRAMAN]" -> düz parça + değişen parça. */
export const parcala = (satir: string): Parca[] => {
  const r: Parca[] = [];
  let son = 0;
  for (const m of satir.matchAll(DESEN)) {
    if (m.index > son) r.push({metin: satir.slice(son, m.index)});
    r.push(m[1] !== undefined ? {metin: m[1], isaret: true} : {metin: m[2], yeni: m[3]});
    son = m.index + m[0].length;
  }
  if (son < satir.length) r.push({metin: satir.slice(son)});
  return r;
};

/** İşaretsiz, sığdırma ölçümünde kullanılan satır; değişen sözcükte uzun olan yer tutar. */
export const duzMetin = (satir: string, genislik: (s: string) => number = (s) => s.length): string =>
  parcala(satir).map((p) => (p.yeni !== undefined && genislik(p.yeni) > genislik(p.metin) ? p.yeni : p.metin)).join('');

/** Emoji ve birleşik harfleri bölmeden harflere ayırır. */
export const harfler = (s: string): string[] =>
  [...new Intl.Segmenter('tr', {granularity: 'grapheme'}).segment(s)].map((x) => x.segment);

/** i. parçanın kendi 0..1 ilerlemesi: n parça sırayla, ust kadar üst üste binerek girer. p = 1 iken hepsi 1'dir. */
export const sirali = (p: number, i: number, n: number, ust = 0.6): number => {
  const sure = 1 / (1 + (n - 1) * (1 - ust));
  return Math.min(1, Math.max(0, (p - i * sure * (1 - ust)) / sure + 1e-9));
};
