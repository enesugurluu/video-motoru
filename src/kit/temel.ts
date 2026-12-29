import '@fontsource-variable/archivo/standard.css';
import '@fontsource/instrument-serif/latin-400-italic.css';
import '@fontsource/instrument-serif/latin-ext-400-italic.css';
import '@fontsource/jetbrains-mono/latin-500.css';
import '@fontsource/jetbrains-mono/latin-ext-500.css';
import {useCurrentFrame, useVideoConfig} from 'remotion';

/** Marka renkleri. Her video mürekkep + kâğıt + tek vurgu rengi kullanır. */
export const R = {
  murekkep: '#0B0B0D',
  komur: '#17171B',
  kagit: '#F4EFE6',
  kirmizi: '#FF3A20',
  sari: '#E9FF43',
  mavi: '#2F55FF',
  nane: '#3DF5B0',
  gri: '#8C8A84',
} as const;

export const EN = 1080;
export const BOY = 1920;
/** Önemli yazının kalacağı kutu (platform düğmelerinden uzak). */
export const GUVENLI = {sol: 84, sag: 940, ust: 260, alt: 1290} as const;
/** Marka kesiğinin eğimi (derece). Bütün kesikler ve geçişler bunu kullanır. */
export const KESIK_ACI = -12;

export const FONT = {
  ana: '"Archivo Variable", sans-serif',
  serif: '"Instrument Serif", serif',
  mono: '"JetBrains Mono", monospace',
} as const;

/** Bulunulan Sequence içindeki süre, saniye. Bütün hareket bundan türetilir. */
export const useSn = (): number => useCurrentFrame() / useVideoConfig().fps;

const sinir = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);

export const E = {
  dogrusal: (x: number) => x,
  /** Sert başlar, uzun yumuşar: girişler için varsayılan. */
  cikis: (x: number) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x)),
  /** Yavaş başlar, hızlanarak çıkar. */
  giris: (x: number) => (x <= 0 ? 0 : Math.pow(2, 10 * (x - 1))),
  ikisi: (x: number) => (x < 0.5 ? 8 * x ** 4 : 1 - (-2 * x + 2) ** 4 / 2),
  /** Hedefi biraz aşıp oturur. */
  geri: (x: number) => 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2,
} as const;

/** t, bas..bas+sure arasındayken 0→1 ilerler; dışında sabit kalır. */
export const ilerle = (
  t: number,
  bas: number,
  sure: number,
  ease: (x: number) => number = E.cikis,
): number => ease(sinir((t - bas) / sure));

export const karis = (a: number, b: number, p: number) => a + (b - a) * p;
export const buyuk = (s: string) => s.toLocaleUpperCase('tr-TR');

/** Tohumlu, tekrarlanabilir 0..1 sayı. Math.random yerine kullan. */
export const rast = (tohum: number): number => {
  let x = Math.imul((tohum * 374761393 + 668265263) | 0, 1274126177);
  x = Math.imul(x ^ (x >>> 15), 2246822519);
  return ((x ^ (x >>> 13)) >>> 0) / 4294967296;
};

const onbellek = new Map<string, number>();
/** 100 px boyutta metin genişliği (fontlar yüklendikten sonra çağrılır). */
export const olc = (metin: string, genislik: number, agirlik: number, aralik: number): number => {
  const k = `${metin}|${genislik}|${agirlik}|${aralik}`;
  const v = onbellek.get(k);
  if (v !== undefined) return v;
  const s = document.createElement('span');
  s.style.cssText = `position:absolute;visibility:hidden;white-space:pre;font:${agirlik} 100px ${FONT.ana};font-stretch:${genislik}%;letter-spacing:${aralik}em;word-spacing:0.16em`;
  s.textContent = metin;
  document.body.appendChild(s);
  const w = s.getBoundingClientRect().width;
  s.remove();
  onbellek.set(k, w);
  return w;
};
