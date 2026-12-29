/** Derinlikli kameranın hesabı. Remotion'dan bağımsızdır: araclar/test_derinlik.mjs doğrudan dener. */

/** (x, y): odak düzleminde ekran ortasına gelen nokta. z: odak düzlemindeki yakınlık. r: derece. */
export type KameraHali = {x: number; y: number; z: number; r: number};
export type DerinKare = {t: number; x?: number; y?: number; z?: number; r?: number; ease?: (x: number) => number};

/** Bu mesafeden yakındaki katman kameranın arkasında sayılır ve çizilmez. */
export const EN_YAKIN = 0.12;

/** Kameranın varsayılan ivmesi: ağır başlar, ağır durur. E.ikisi ortada fazla hızlanır, yakın katman seçilemez. */
export const sakin = (x: number): number => x * x * (3 - 2 * x);

/** Katmanın kameraya uzaklığı; dururken u'ya eşittir. Yaklaşma gerçek bir öne yürüyüştür. */
export const mesafe = (z: number, u: number): number => 1 / z + u - 1;

/**
 * u uzaklığındaki katmanın dönüşümü. Kamera dururken (ortada, z = 1) her katman birebir ekran koordinatındadır.
 * null: katman kameranın arkasında kaldı.
 */
export const katmanDonusumu = (k: KameraHali, u: number, en: number, boy: number): {olcek: number; x: number; y: number; r: number} | null => {
  const m = mesafe(k.z, u);
  if (m < EN_YAKIN) return null;
  return {olcek: u / m, x: en / 2 + (k.x - en / 2) / u, y: boy / 2 + (k.y - boy / 2) / u, r: k.r};
};

/** Kareler arasında kameranın hâli. Bir karenin ease'i, o kareye varış hareketidir. */
export const kameraHali = (t: number, kareler: DerinKare[], ease: (x: number) => number, en: number, boy: number): KameraHali => {
  const d = (k: DerinKare): KameraHali => ({x: k.x ?? en / 2, y: k.y ?? boy / 2, z: k.z ?? 1, r: k.r ?? 0});
  if (kareler.length === 0) return d({t: 0});
  let i = 0;
  while (i < kareler.length - 1 && t >= kareler[i + 1].t) i++;
  const a = kareler[i];
  const b = kareler[Math.min(i + 1, kareler.length - 1)];
  const p = b.t > a.t ? (b.ease ?? ease)(Math.min(1, Math.max(0, (t - a.t) / (b.t - a.t)))) : 0;
  const [A, B] = [d(a), d(b)];
  const ara = (m: number, n: number) => m + (n - m) * p;
  return {x: ara(A.x, B.x), y: ara(A.y, B.y), z: A.z * (B.z / A.z) ** p, r: ara(A.r, B.r)};
};
