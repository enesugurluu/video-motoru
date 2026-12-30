/** An sisteminin görüntü hesabı. Remotion'dan bağımsızdır: araclar/test_an.mjs doğrudan dener. */

/** [sahne saniyesi, videodaki saniye] çiftleri; sahneleri konuşmaya bağlar. */
export type Capa = [number, number];

/** Uzatılan bölümün başı doğal hızda kalsın diye ara çapa ekler (araclar/esitle.py ile aynı kural). */
export const genislet = (capa: Capa[]): Capa[] => {
  const s: Capa[] = [];
  capa.forEach(([o, v], i) => {
    s.push([o, v]);
    const n = capa[i + 1];
    if (!n) return;
    const l = n[0] - o;
    if (n[1] - v > l * 1.05) {
      const h = Math.min(0.5, l * 0.6);
      s.push([o + h, v + h]);
    }
  });
  return s;
};

/** Genişletilmiş çapa listesinde sahne↔video zaman çevirisi (a: 0 sahne->video, 1 video->sahne). */
export const capaCevir = (n: Capa[], x: number, a: 0 | 1): number => {
  const b = a === 0 ? 1 : 0;
  let i = 0;
  while (i < n.length - 2 && x >= n[i + 1][a]) i++;
  const [p, q] = [n[i], n[i + 1]];
  return p[b] + ((x - p[a]) / (q[a] - p[a])) * (q[b] - p[b]);
};

export type AnTuru = 'carpma' | 'savurma' | 'ifsa' | 'deklansor' | 'yarik' | 'nabiz';
export type An = {t: number; an: AnTuru; guc?: number; yon?: 1 | -1; renk?: string};
export type AnV = An & {tv: number};
export type AnHali = {
  olcek: number;
  x: number;
  y: number;
  r: number;
  bulanik: number;
  parlama: number;
  karartma: number;
  isin: number;
  parca: number;
  akis: number;
  vizor: number;
  yarik: number;
};
export type BirlesikAn = {
  olcek: number;
  x: number;
  y: number;
  r: number;
  bulanik: number;
  yarik: number;
  yarikRenk: string | null;
};

export const PENCERE: Record<AnTuru, [number, number]> = {
  carpma: [0, 0.45],
  savurma: [-0.17, 0.25],
  ifsa: [-1.5, 0.6],
  deklansor: [0, 0.35],
  yarik: [0, 0.45],
  nabiz: [0, 1.1],
};

export const RENKLER = ['kirmizi', 'sari', 'mavi', 'nane', 'kagit', 'murekkep', 'komur', 'gri'] as const;
const RENK_SET = new Set<string>(RENKLER);
const PAY = 1e-6;
const EN = 1080;

const sinir = (x: number): number => (x < 0 ? 0 : x > 1 ? 1 : x);
const cikis = (x: number): number => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x));

const BOS: AnHali = {
  olcek: 1, x: 0, y: 0, r: 0,
  bulanik: 0, parlama: 0, karartma: 0,
  isin: -1, parca: -1, akis: -1,
  vizor: 0, yarik: 0,
};

/** carpma ve ifsa'nın vuruş bölümünün ortak hesabı (d >= 0). */
const carpmaHali = (d: number, g: number): AnHali => {
  const e12 = Math.exp(-12 * d);
  return {
    ...BOS,
    olcek: 1 + 0.10 * g * Math.exp(-9 * d),
    x: 26 * g * e12 * Math.sin(95 * d),
    y: 26 * g * e12 * Math.cos(80 * d),
    r: 1.2 * g * e12 * Math.sin(70 * d),
    parlama: 0.85 * (1 - sinir((d - 0.05) / 0.07)),
    isin: d < 0.30 ? d / 0.30 : -1,
    parca: d < 0.45 ? d / 0.45 : -1,
  };
};

/** d = video zamanı - anın video zamanı (sn). Pencere [bas, son) dışında null döner. */
export const anHali = (d: number, a: An): AnHali | null => {
  const p = PENCERE[a.an];
  if (!p || d < p[0] || d >= p[1]) return null;
  const g = a.guc ?? 1;

  if (a.an === 'carpma') return carpmaHali(d, g);

  if (a.an === 'savurma') {
    const yon = a.yon ?? 1;
    const q = d < 0 ? ((d + 0.17) / 0.17) ** 3 : (1 - d / 0.25) ** 3;
    return {
      ...BOS,
      x: (d < 0 ? -yon : yon) * q * EN,
      bulanik: 70 * g * q,
      akis: q,
    };
  }

  if (a.an === 'ifsa') {
    if (d < 0) {
      const u = (d + 1.5) / 1.5;
      return {
        ...BOS,
        olcek: 1 + 0.08 * g * u * u,
        karartma: 0.55 * u,
      };
    }
    return carpmaHali(d, Math.min(1.8, 1.4 * g));
  }

  if (a.an === 'deklansor') {
    return {
      ...BOS,
      olcek: 1 + 0.04 * g * (1 - sinir(d / 0.35)),
      parlama: 1 - sinir((d - 0.067) / (0.20 - 0.067)),
      vizor: 1 - sinir((d - 0.25) / 0.10),
    };
  }

  if (a.an === 'yarik') {
    let yarik: number;
    if (d < 0.04) yarik = 70 * g * (d / 0.04);
    else if (d <= 0.22) yarik = 70 * g;
    else yarik = 70 * g * (1 - cikis(sinir((d - 0.22) / (0.45 - 0.22))));
    return {...BOS, yarik};
  }

  // nabiz
  const v = Math.exp(-10 * d) + (d >= 0.28 ? 0.7 * Math.exp(-10 * (d - 0.28)) : 0);
  return {
    ...BOS,
    olcek: 1 + 0.035 * g * v,
    karartma: Math.min(0.5, 0.35 * v),
  };
};

/** Ham JSON'dan gelen anları süzer, video zamanına çevirir, sıralar ve 0,6 sn'den yakın olanı atar. */
export const gecerliAnlar = (anlar: An[], cevir: (t: number) => number): {anlar: AnV[]; uyarilar: string[]} => {
  const uyarilar: string[] = [];
  const adaylar: AnV[] = [];

  for (let i = 0; i < anlar.length; i++) {
    const ham = anlar[i] as unknown as Record<string, unknown>;
    if (!ham || typeof ham !== 'object') {
      uyarilar.push(`An #${i} geçersiz nesne olduğu için atlandı.`);
      continue;
    }
    const tur = ham.an;
    if (typeof tur !== 'string' || !Object.prototype.hasOwnProperty.call(PENCERE, tur)) {
      uyarilar.push(`An #${i} bilinmeyen tür (${String(tur)}) olduğu için atlandı.`);
      continue;
    }
    const t = ham.t;
    if (typeof t !== 'number' || !Number.isFinite(t) || t < -PAY) {
      uyarilar.push(`An #${i} geçersiz t (${String(t)}) olduğu için atlandı.`);
      continue;
    }
    const guc = ham.guc;
    if (guc !== undefined && (typeof guc !== 'number' || !Number.isFinite(guc) || guc < 0.3 || guc > 1.5)) {
      uyarilar.push(`An #${i} geçersiz guc (${String(guc)}) olduğu için atlandı.`);
      continue;
    }
    const yon = ham.yon;
    if (yon !== undefined) {
      if (tur !== 'savurma' || typeof yon !== 'number' || (yon !== 1 && yon !== -1)) {
        uyarilar.push(`An #${i} geçersiz yon (${String(yon)}) olduğu için atlandı.`);
        continue;
      }
    }
    const renk = ham.renk;
    if (renk !== undefined && (typeof renk !== 'string' || !RENK_SET.has(renk))) {
      uyarilar.push(`An #${i} bilinmeyen renk (${String(renk)}) olduğu için atlandı.`);
      continue;
    }
    const tv = cevir(t);
    if (typeof tv !== 'number' || !Number.isFinite(tv)) {
      uyarilar.push(`An #${i} video zamanı geçersiz olduğu için atlandı.`);
      continue;
    }
    if (tur === 'ifsa' && tv < 1.5 - PAY) {
      uyarilar.push(`An #${i} ifsa 1,5 sn'den erken (${tv.toFixed(3)} sn) olduğu için atlandı.`);
      continue;
    }

    const oge: AnV = {t, an: tur as AnTuru, tv};
    if (guc !== undefined) oge.guc = guc;
    if (yon !== undefined) oge.yon = yon as 1 | -1;
    if (renk !== undefined) oge.renk = renk;
    adaylar.push(oge);
  }

  adaylar.sort((a, b) => a.tv - b.tv);
  const sonuc: AnV[] = [];
  for (const a of adaylar) {
    const onceki = sonuc[sonuc.length - 1];
    if (onceki && a.tv - onceki.tv < 0.6 - PAY) {
      uyarilar.push(`An '${a.an}' (${a.tv.toFixed(3)} sn) bir öncekine 0,6 sn'den yakın olduğu için atlandı.`);
      continue;
    }
    sonuc.push(a);
  }
  return {anlar: sonuc, uyarilar};
};

/** [bv, sv) video zamanı aralığındaki sahneye düşen anları seçer. */
export const sahneninAnlari = (anlar: AnV[], kanca: AnV[] | null, bv: number, sv: number): AnV[] => {
  const icinde = (a: AnV) => a.tv >= bv - PAY && a.tv < sv - PAY;
  const onceden = (a: AnV) =>
    a.tv >= sv - PAY && (a.an === 'savurma' || a.an === 'ifsa') && a.tv + PENCERE[a.an][0] < sv - PAY;

  if (bv <= PAY && kanca !== null) {
    return [...kanca.filter(icinde), ...anlar.filter(onceden)];
  }
  return anlar.filter((a) => icinde(a) || onceden(a));
};

/** Sahne sınırının tam kareye yuvarlanmasından doğan işaret tersliğini engeller. */
export const sahneD = (sn: number, tv: number, bv: number, sv: number): number => {
  const d = sn - tv;
  if (tv >= sv - PAY) return Math.min(d, -0.001);
  if (tv <= bv + PAY) return Math.max(d, 0);
  return d;
};

/** Aynı anda etkin anların içerik dönüşümlerini birleştirir. */
export const birlestir = (haller: {an: AnV; hal: AnHali}[]): BirlesikAn => {
  let olcek = 1;
  let x = 0;
  let y = 0;
  let r = 0;
  let bulanik = 0;
  let yarik = 0;
  let yarikRenk: string | null = null;
  let sonYarikTv = -Infinity;

  for (const {an, hal} of haller) {
    olcek *= hal.olcek;
    x += hal.x;
    y += hal.y;
    r += hal.r;
    if (hal.bulanik > bulanik) bulanik = hal.bulanik;
    if (hal.yarik > 0 && an.tv >= sonYarikTv) {
      yarik = hal.yarik;
      yarikRenk = an.renk ?? 'kirmizi';
      sonYarikTv = an.tv;
    }
  }
  return {olcek, x, y, r, bulanik, yarik, yarikRenk};
};
