/** Baskı ve kâğıt efektlerinin sayıları. Remotion'a bağlı değildir; araclar/test_baski.mjs dener. */

/** nokta: gazete tramı, cizgi: gravür çizgisi, ikiton: tek renk üstüne siyah afiş baskısı. */
export type BaskiTuru = 'nokta' | 'cizgi' | 'ikiton';
export const BASKI_TURLERI: BaskiTuru[] = ['nokta', 'cizgi', 'ikiton'];

const sinir = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x));

export const baskiAyari = (tur: BaskiTuru, tram = tur === 'cizgi' ? 8 : 9) => {
  if (!BASKI_TURLERI.includes(tur)) throw new Error(`Bilinmeyen baskı: "${tur}". Geçerli: ${BASKI_TURLERI.join(', ')}`);
  // 6 pikselden ince tram telefonda griye döner, 40'tan kalını görüntüyü okunmaz yapar.
  const aralik = sinir(tram, 6, 40);
  return {
    aralik,
    nokta: aralik * 1.15,
    aci: tur === 'cizgi' ? -12 : 45,
    erit: tur === 'ikiton' ? 2 : aralik * 0.3,
    esik: 0.45,
  };
};

export type KagitHali = {
  /** Yırtılma, 0..1: 0 sağlam, 0.5 boydan boya yırtık, 1 parçalar iki yana yarım boy uzaklaşmış. Parçalar kendiliğinden kaybolmaz. */
  yirt?: number;
  /** Yırtığın yönü, derece: 0 yukarıdan aşağı, 90 soldan sağa. */
  yirtAci?: number;
  /** Pürüzlü kenarın kalınlığı, piksel. 0: düz. */
  puruz?: number;
  tohum?: number;
};

/** Tuvalin içerik dışına taşacağı pay. Yırtılan parça yarım boy uzaklaşır ve döner; pay dar olursa kenarı düz kesilir. */
export const kagitPayi = (g: number, y: number, yirtilir: boolean) => (yirtilir ? Math.ceil(Math.max(g, y) * 0.7) : 60);

export const kagitAyari = ({yirt = 0, yirtAci = 0, puruz = 0, tohum = 1}: KagitHali) => {
  const y = sinir(yirt, 0, 1);
  return {
    // Yırtık ilk yarıda karşı kenara varır, ikinci yarıda parçalar ayrılır.
    yirt: {progress: y * 2, angle: yirtAci, rotation: 9, jaggedness: 16},
    puruz: {amount: puruz > 0 ? 1 : 0, border: Math.max(1, puruz), scale: 0.1, seed: tohum},
  };
};
