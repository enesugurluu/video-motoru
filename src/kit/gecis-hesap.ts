/** Nesneyle geçişin hesabı. Remotion'dan bağımsızdır: araclar/test_gecis.mjs doğrudan dener. */

export type Nokta = [number, number];
/** sekil: açıklığın çevresi. cekirdek: sekil dışbükey değilse, içinde kalan dışbükey bölüm. Hepsi nesne kutusunun 0..1 oranı. */
export type Aciklik = {sekil: Nokta[]; cekirdek?: Nokta[]};

const kutu = (a: number, b: number, c: number, d: number, [w, h]: Nokta): Nokta[] => [[a / w, b / h], [c / w, b / h], [c / w, d / h], [a / w, d / h]];
const daire = (cx: number, cy: number, r: number, [w, h]: Nokta, bas = 0, son = 360, n = 48): Nokta[] =>
  Array.from({length: n}, (_, i) => {
    const a = ((bas + ((son - bas) * i) / (son - bas === 360 ? n : n - 1)) * Math.PI) / 180;
    return [(cx + r * Math.cos(a)) / w, (cy + r * Math.sin(a)) / h];
  });
const KILIT: Nokta = [280, 340];

/** İçinden geçilebilen nesneler. k: nesnenin açılma hareketi (yalnız kapıda). Ölçüler src/kit/nesne çizimlerinden; kenarda ince çizgi kalmasın diye çevre konturun altına girer. */
export const ACIKLIK: Record<string, (ozellik: Record<string, unknown>, k: number) => Aciklik> = {
  Buyutec: () => ({sekil: daire(134, 134, 71.5, [340, 340])}),
  Telefon: () => ({sekil: kutu(37, 45, 191, 349, [240, 420])}),
  Ekran: () => ({sekil: kutu(41, 39, 383, 231, [440, 360])}),
  Cerceve: () => ({sekil: kutu(99, 135, 341, 305, [440, 400])}),
  Kilit: () => ({
    sekil: [...daire(135, 230, 20, KILIT, 124, 416), [152 / 280, 282 / 340], [118 / 280, 282 / 340]],
    cekirdek: daire(135, 230, 19, KILIT),
  }),
  Kapi: (o, k) => o.tur === 'hastane'
    ? {sekil: kutu(164 - 70 * k, 41, 164 + 70 * k, 383, [340, 420])}
    : {sekil: kutu(Math.min(265, 59 + 216 * (1 - 0.66 * k)), 47, 265, 385, [340, 420])},
};
/** Önce açılması gereken nesneler: geçişin ilk bölümünde kanat açılır, sonra dalınır. */
export const ACILAN = new Set(['Kapi']);

export const orta = (n: Nokta[]): Nokta => {
  const x = n.map((a) => a[0]);
  const y = n.map((a) => a[1]);
  return [(Math.min(...x) + Math.max(...x)) / 2, (Math.min(...y) + Math.max(...y)) / 2];
};

/** Dışbükey çevre (piksel) bütün ekranı kaplayana dek gereken büyütme. */
export const kaplamaOlcegi = (cevre: Nokta[], en: number, boy: number): number => {
  const [cx, cy] = orta(cevre);
  let z = 0;
  cevre.forEach(([x1, y1], i) => {
    const [x2, y2] = cevre[(i + 1) % cevre.length];
    const uz = Math.hypot(x2 - x1, y2 - y1);
    if (uz < 1e-9) return;
    const [nx, ny] = [(y2 - y1) / uz, -(x2 - x1) / uz];
    const d = Math.abs((x1 - cx) * nx + (y1 - cy) * ny);
    z = Math.max(z, (Math.abs(nx) * en / 2 + Math.abs(ny) * boy / 2) / Math.max(d, 1e-6));
  });
  return z * 1.02;
};

/** Dalışın bir anı: açıklığın ortası (merkez) ekranda konum'a gelir, eski sahne olcek kadar büyür, r derece döner. */
export type Dalis = {merkez: Nokta; konum: Nokta; olcek: number; son: number; r: number};

/** Nesnenin açılması ve dalış aynı p'yi paylaşır: [açılma 0..1, dalış 0..1]. */
export const evreler = (ad: string, p: number): [number, number] => {
  const s = (x: number) => Math.min(1, Math.max(0, x));
  return ACILAN.has(ad) ? [s(p / 0.3), s((p - 0.2) / 0.8)] : [1, s(p)];
};

const dondur = ([x, y]: Nokta, [cx, cy]: Nokta, aci: number): Nokta => {
  const a = (aci * Math.PI) / 180;
  return [cx + (x - cx) * Math.cos(a) - (y - cy) * Math.sin(a), cy + (x - cx) * Math.sin(a) + (y - cy) * Math.cos(a)];
};

/** q: yumuşatılmış dalış 0..1. y: nesnenin yeri, h: yüksekliği, aci: derece (kutunun ortası etrafında). */
export const dalis = (q: number, a: Aciklik, y: {x: number; y: number; g: number; h: number; aci: number}, en: number, boy: number): Dalis => {
  const px = (n: Nokta[]): Nokta[] => n.map(([u, v]) => [u * y.g, v * y.h]);
  const ic = px(a.cekirdek ?? a.sekil);
  const [mx, my] = orta(ic);
  const merkez = dondur([y.x + mx, y.y + my], [y.x + y.g / 2, y.y + y.h / 2], y.aci);
  const son = Math.max(1.0001, kaplamaOlcegi(ic, en, boy));
  const olcek = son ** q;
  // Açıklık erkenden ortaya gelir; göz dalış boyunca aynı yere bakar.
  const k = (1 - 1 / olcek) / (1 - 1 / son);
  return {merkez, konum: [merkez[0] + (en / 2 - merkez[0]) * k, merkez[1] + (boy / 2 - merkez[1]) * k], olcek, son, r: -y.aci * q};
};

/** Açıklığın ekrandaki çevresi. */
export const ekranCevresi = (d: Dalis, a: Aciklik, y: {g: number; h: number; aci: number}): Nokta[] => {
  const [ox, oy] = orta((a.cekirdek ?? a.sekil).map(([u, v]) => [u * y.g, v * y.h]));
  return a.sekil.map(([u, v]) => dondur([d.konum[0] + (u * y.g - ox) * d.olcek, d.konum[1] + (v * y.h - oy) * d.olcek], d.konum, y.aci + d.r));
};

/** Kapısı olmayan açıklıkta yeni sahne birden belirmez: geçişin ilk beşte birinde ortadan büyür. */
export const goz = (ad: string, p: number): number => (ACILAN.has(ad) ? 1 : Math.min(1, Math.max(0, p / 0.2)));

/** −12° eğimli, (cx, cy) ortalı şerit; yarim: yarı kalınlık. */
export const seritCevresi = (cx: number, cy: number, yarim: number, egim: number): Nokta[] => {
  const uz = 3000;
  const dy = Math.tan((egim * Math.PI) / 180) * uz;
  return [[cx - uz, cy - dy - yarim], [cx + uz, cy + dy - yarim], [cx + uz, cy + dy + yarim], [cx - uz, cy - dy + yarim]];
};
