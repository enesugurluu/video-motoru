/** Hareketli haritanın hesapları. Remotion'a bağlı değildir; araclar/test_harita.mjs dener. */

/** [boylam, enlem], derece. İstanbul: [28.98, 41.01] */
export type Yer = [number, number];
export type HaritaVeri = Record<string, {ad: string; p: number[][][]}>;
/** Dünya biriminde kutu: [x0, y0, x1, y1]. Dünya 360 birim geniştir; x boylamdır, y aşağı artar. */
type Kutu = [number, number, number, number];
/** Bir kara parçası: dış sınır ve varsa içindeki delikler. */
export type Parca = {kutu: Kutu; halkalar: [number, number][][]};
export type Ulke = {kod: string; ad: string; kutu: Kutu; orta: [number, number]; parcalar: Parca[]};

export type HaritaKare = {
  /** Saniye. */
  t: number;
  /** Kadraja sığacak ülkeler: kod (TUR) ya da Türkçe ad. */
  ulke?: string | string[];
  /** Kadraja sığacak yer ya da yerler. Tek yer için km de ver. */
  yer?: Yer | Yer[];
  /** Kadrajın yatayda göstereceği genişlik, kilometre. */
  km?: number;
};
/** Kameranın baktığı nokta (dünya birimi) ve bir birimin kaç piksel olduğu. */
export type HaritaHal = {x: number; y: number; k: number};

const RAD = Math.PI / 180;
const EKVATOR_KM = 40075;
const yCevir = (enlem: number) => -Math.log(Math.tan(Math.PI / 4 + (Math.max(-84, Math.min(84, enlem)) * RAD) / 2)) / RAD;
/** Boylam ve enlemi Mercator dünya birimine çevirir. */
export const izdusum = ([boylam, enlem]: Yer): [number, number] => [boylam, yCevir(enlem)];

const birlestir = (k: Kutu[]): Kutu => [Math.min(...k.map((a) => a[0])), Math.min(...k.map((a) => a[1])), Math.max(...k.map((a) => a[2])), Math.max(...k.map((a) => a[3]))];

type Halka = {n: [number, number][]; alan: number; cx: number; cy: number; kutu: Kutu};
const halkaKur = (h: number[]): Halka => {
  const n: [number, number][] = [];
  let [alan, cx, cy, gercek] = [0, 0, 0, 0];
  for (let i = 0; i < h.length; i += 2) n.push(izdusum([h[i] / 100, h[i + 1] / 100]));
  for (let i = 0; i < n.length; i++) {
    const [a, b] = [n[i], n[(i + 1) % n.length]];
    const c = a[0] * b[1] - b[0] * a[1];
    alan += c;
    cx += (a[0] + b[0]) * c;
    cy += (a[1] + b[1]) * c;
    // Mercator kuzeyi şişirir; büyük parça gerçek alana göre seçilir.
    const [e1, e2] = [h[2 * i + 1] / 100, h[(2 * i + 3) % h.length] / 100];
    gercek += ((h[(2 * i + 2) % h.length] - h[2 * i]) / 100) * (Math.sin(e1 * RAD) + Math.sin(e2 * RAD));
  }
  const xs = n.map((a) => a[0]);
  const ys = n.map((a) => a[1]);
  return {n, alan: Math.abs(gercek), cx: cx / (3 * alan), cy: cy / (3 * alan), kutu: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]};
};

/** 180. boylamdaki kesik kıyı değildir, çizgisi çizilmez. */
export const dikisMi = (a: [number, number], b: [number, number]) => [a[0], b[0]].every((x) => Math.abs(Math.abs(x) - 180) < 0.02);

/** Birbirine aralik kadar yakın noktaları atar. Uzaktan bakılan haritada kıyının bütün ayrıntısını çizmek render'ı kat kat uzatır. */
export const seyrelt = (n: [number, number][], aralik: number): [number, number][] => {
  const c = [n[0]];
  for (let i = 1; i < n.length - 1; i++) {
    const a = c[c.length - 1];
    if (Math.hypot(n[i][0] - a[0], n[i][1] - a[1]) >= aralik || dikisMi(n[i - 1], n[i]) || dikisMi(n[i], n[i + 1])) c.push(n[i]);
  }
  return [...c, n[n.length - 1]];
};

export const haritaKur = (veri: HaritaVeri): Record<string, Ulke> =>
  Object.fromEntries(Object.entries(veri).map(([kod, {ad, p}]) => {
    const parcalar = p.map((c) => c.map(halkaKur));
    const buyuk = parcalar.map((c) => c[0]).sort((a, b) => b.alan - a.alan);
    // Uzak küçük parçalar (Alaska, Fransız Guyanası) kadrajı bozmasın.
    const ana = buyuk.filter((h) => h.alan >= buyuk[0].alan * 0.25);
    return [kod, {
      kod, ad, kutu: birlestir(ana.map((h) => h.kutu)), orta: [buyuk[0].cx, buyuk[0].cy] as [number, number],
      parcalar: parcalar.map((c) => ({kutu: c[0].kutu, halkalar: c.map((h) => h.n)})),
    }];
  }));

const kucult = (m: string) => m.toLocaleLowerCase('tr-TR').trim();
/** Ülke kodu (TUR) ya da Türkçe adı (Türkiye) ile bulur. */
export const ulkeBul = (ulkeler: Record<string, Ulke>, aranan: string): Ulke => {
  const u = Object.hasOwn(ulkeler, aranan) ? ulkeler[aranan] : Object.values(ulkeler).find((x) => kucult(x.ad) === kucult(aranan));
  if (u) return u;
  const yakin = Object.values(ulkeler).filter((x) => kucult(x.ad).startsWith(kucult(aranan).slice(0, 3))).map((x) => `${x.ad} (${x.kod})`);
  throw new Error(`Haritada "${aranan}" yok.${yakin.length ? ` Yakın adlar: ${yakin.slice(0, 5).join(', ')}` : ''}`);
};

/** x'i, hedefe en yakın dünya kopyasına taşır (Pasifik'i kısa yoldan geçmek için). */
export const yakinKopya = (x: number, hedef: number) => x + 360 * Math.round((hedef - x) / 360);

const cokYer = (y: Yer | Yer[] | undefined): Yer[] => (y === undefined ? [] : typeof y[0] === 'number' ? [y as Yer] : (y as Yer[]));

const kareHali = (ulkeler: Record<string, Ulke>, a: HaritaKare, g: number, h: number, doluluk: number): HaritaHal => {
  const kutular: Kutu[] = [
    ...(a.ulke === undefined ? [] : [a.ulke].flat()).map((u) => ulkeBul(ulkeler, u).kutu),
    ...cokYer(a.yer).map((y): Kutu => {const [x, d] = izdusum(y); return [x, d, x, d];}),
  ];
  if (!kutular.length) throw new Error(`Harita karesinde (t: ${a.t}) ulke ya da yer gerekli.`);
  // Birbirine göre kısa yoldan dizilir: Japonya ile ABD Pasifik üstünden yan yana gelir.
  const ilk = (kutular[0][0] + kutular[0][2]) / 2;
  const [x0, y0, x1, y1] = birlestir(kutular.map(([p, q, r, t]) => {const o = (p + r) / 2; const d = yakinKopya(o, ilk) - o; return [p + d, q, r + d, t];}));
  const [x, y] = [(x0 + x1) / 2, (y0 + y1) / 2];
  if (a.km === undefined && x1 - x0 < 0.01 && y1 - y0 < 0.01) throw new Error(`Harita karesinde (t: ${a.t}) tek yer için km gerekli.`);
  const enlem = 2 * Math.atan(Math.exp(-y * RAD)) - Math.PI / 2;
  const k = a.km !== undefined ? g / ((a.km / (EKVATOR_KM * Math.cos(enlem))) * 360) : Math.min((g * doluluk) / Math.max(x1 - x0, 1e-6), (h * doluluk) / Math.max(y1 - y0, 1e-6));
  return {x, y, k};
};

const sakin = (x: number) => x * x * (3 - 2 * x);

/** Kameranın t anındaki hâli. Yakınlaşma oransal ilerler, bu yüzden uzakta da yakında da aynı hızda görünür. */
export const haritaHali = (ulkeler: Record<string, Ulke>, kareler: HaritaKare[], t: number, g: number, h: number, doluluk = 0.76, ease: (x: number) => number = sakin): HaritaHal => {
  if (!kareler.length) throw new Error('Harita için en az bir kare gerekli.');
  let once = kareHali(ulkeler, kareler[0], g, h, doluluk);
  for (let i = 1; i < kareler.length && t > kareler[i - 1].t; i++) {
    const son = kareHali(ulkeler, kareler[i], g, h, doluluk);
    son.x = yakinKopya(son.x, once.x);
    if (t >= kareler[i].t) {
      once = son;
      continue;
    }
    const p = ease((t - kareler[i - 1].t) / (kareler[i].t - kareler[i - 1].t));
    const k = once.k * (son.k / once.k) ** p;
    // Kayma, görünen genişlikle orantılı ilerler; yoksa yakınken yer bir anda uçar.
    const [w0, w1] = [1 / once.k, 1 / son.k];
    const q = Math.abs(w1 / w0 - 1) < 0.02 ? p : (1 / k - w0) / (w1 - w0);
    return {x: once.x + (son.x - once.x) * q, y: once.y + (son.y - once.y) * q, k};
  }
  return once;
};

/** Rota noktaları (dünya birimi). Uzun yol büyük çember üzerinden gider; kavis kısa yolu da kıvırır. */
export const rotaNoktalari = (yerler: Yer[], kavis = 0.12, adim = 48): [number, number][] => {
  if (yerler.length < 2) throw new Error('Rota için en az iki yer gerekli.');
  const cikti: [number, number][] = [];
  const kure = ([b, e]: Yer) => [Math.cos(e * RAD) * Math.cos(b * RAD), Math.cos(e * RAD) * Math.sin(b * RAD), Math.sin(e * RAD)];
  for (let i = 1; i < yerler.length; i++) {
    const [a, b] = [kure(yerler[i - 1]), kure(yerler[i])];
    const aci = Math.acos(Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2])));
    if (aci < 1e-6) continue;
    const parca: [number, number][] = [];
    for (let j = 0; j <= adim; j++) {
      const p = j / adim;
      const [u, v] = [Math.sin((1 - p) * aci) / Math.sin(aci), Math.sin(p * aci) / Math.sin(aci)];
      const [x, y, z] = [0, 1, 2].map((n) => u * a[n] + v * b[n]);
      const w = izdusum([Math.atan2(y, x) / RAD, Math.atan2(z, Math.hypot(x, y)) / RAD]);
      const onceki = parca.at(-1) ?? cikti.at(-1);
      parca.push([onceki ? yakinKopya(w[0], onceki[0]) : w[0], w[1]]);
    }
    const [bas, son] = [parca[0], parca[adim]];
    const [dx, dy] = [son[0] - bas[0], son[1] - bas[1]];
    // Her zaman yukarı kıvrılır.
    const yon = dx >= 0 ? 1 : -1;
    parca.forEach((n, j) => {
      const e = Math.sin((j / adim) * Math.PI) * kavis * yon;
      if (j || !cikti.length) cikti.push([n[0] + dy * e, n[1] - dx * e]);
    });
  }
  return cikti;
};

/** Çizginin ilk p kadarı (0..1, uzunluğa göre) ve ucunun yönü (derece). */
export const cizgiKes = (n: [number, number][], p: number): {yol: [number, number][]; aci: number} => {
  const boy = n.slice(1).map((a, i) => Math.hypot(a[0] - n[i][0], a[1] - n[i][1]));
  let kalan = boy.reduce((a, b) => a + b, 0) * Math.max(0, Math.min(1, p));
  const yol: [number, number][] = [n[0]];
  let aci = 0;
  for (let i = 0; i < boy.length && kalan > 0; i++) {
    const [a, b] = [n[i], n[i + 1]];
    const q = boy[i] ? Math.min(1, kalan / boy[i]) : 1;
    yol.push([a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q]);
    if (boy[i]) aci = Math.atan2(b[1] - a[1], b[0] - a[0]) / RAD;
    kalan -= boy[i];
  }
  return {yol, aci};
};
