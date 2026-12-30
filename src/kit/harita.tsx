import React, {useLayoutEffect, useMemo, useRef} from 'react';
import veri from './harita-veri.json';
import {cizgiKes, dikisMi, haritaHali, haritaKur, izdusum, rotaNoktalari, seyrelt, ulkeBul, yakinKopya, type HaritaKare, type HaritaVeri, type Parca, type Ulke, type Yer} from './harita-hesap';
import {TON, vurguTon, type NesneKaydi} from './nesne/ortak';
import {BOY, E, EN, FONT, KESIK_ACI, R, buyuk, ilerle, useSn} from './temel';

export type {HaritaKare, Yer} from './harita-hesap';

export type HaritaVurgu = {
  /** Ülke kodu (TUR) ya da Türkçe adı. */
  ulke: string;
  /** Boyanmaya başladığı saniye. */
  t?: number;
  renk?: string;
  /** true: ülkenin adı; metin: o metin. */
  etiket?: boolean | string;
  /** Etiketin yeri; verilmezse ülkenin ortası. */
  yer?: Yer;
};
export type HaritaRota = {
  yerler: Yer[];
  t?: number;
  /** Çizilme süresi, saniye. */
  sure?: number;
  renk?: string;
  uc?: 'ok' | 'ucak' | 'yok';
  kesikli?: boolean;
  /** Yukarı kıvrılma, 0: düz. */
  kavis?: number;
};
export type HaritaNokta = {yer: Yer; ad?: string; t?: number; renk?: string; yon?: 'sag' | 'sol' | 'ust' | 'alt'};

let kurulu: Record<string, Ulke> | null = null;
const ulkeleriAl = () => (kurulu ??= haritaKur(veri as unknown as HaritaVeri));

const yollar = new WeakMap<Parca, Map<number, {dolgu: Path2D; kiyi: Path2D}>>();
/** Parçanın çizime hazır yolu; ayrinti: noktalar arası en az uzaklık, dünya birimi. */
const yolAl = (a: Parca, ayrinti: number) => {
  let m = yollar.get(a);
  if (!m) yollar.set(a, (m = new Map()));
  let y = m.get(ayrinti);
  if (!y) {
    y = {dolgu: new Path2D(), kiyi: new Path2D()};
    for (const h of a.halkalar) {
      const n = ayrinti ? seyrelt(h, ayrinti) : h;
      n.forEach(([x, z], i) => {
        y!.dolgu[i ? 'lineTo' : 'moveTo'](x, z);
        y!.kiyi[i && !dikisMi(n[i - 1], n[i]) ? 'lineTo' : 'moveTo'](x, z);
      });
      y.dolgu.closePath();
    }
    m.set(ayrinti, y);
  }
  return y;
};

const TEMA = {
  acik: {kara: TON.kagitAcik, cizgi: R.murekkep, golge: R.murekkep, plaka: R.murekkep, yazi: R.kagit},
  koyu: {kara: '#34343D', cizgi: R.murekkep, golge: '#000000', plaka: R.kagit, yazi: R.murekkep},
} as const;

const Plaka: React.FC<{x: number; y: number; p: number; yon?: HaritaNokta['yon'] | 'orta'; boyut: number; zemin: string; renk: string; children: string}> = ({x, y, p, yon = 'orta', boyut, zemin, renk, children}) => {
  if (p <= 0) return null;
  const kay = {orta: '-50%,-50%', sag: '34px,-50%', sol: 'calc(-100% - 34px),-50%', ust: '-50%,calc(-100% - 30px)', alt: '-50%,30px'}[yon];
  return (
    <div style={{position: 'absolute', left: x, top: y, transform: `translate(${kay}) scale(${0.6 + 0.4 * p})`, opacity: Math.min(1, p * 3), backgroundColor: zemin, color: renk, fontFamily: FONT.ana, fontWeight: 900, fontStretch: '92%', letterSpacing: '-0.02em', fontSize: boyut, lineHeight: 1, padding: `${boyut * 0.2}px ${boyut * 0.32}px ${boyut * 0.26}px`, whiteSpace: 'nowrap'}}>{buyuk(children)}</div>
  );
};

export type DunyaHaritasiProps = {
  /** Kameranın baktığı yerler, saniye sırasıyla. */
  kareler: HaritaKare[];
  vurgular?: HaritaVurgu[];
  rotalar?: HaritaRota[];
  noktalar?: HaritaNokta[];
  genislik?: number;
  /** genişlik / yükseklik */
  oran?: number;
  vurgu?: string;
  /** Kara rengi: koyu zeminde 'koyu', açık ya da renkli zeminde 'acik'. Deniz, sahnenin zeminidir. */
  tema?: keyof typeof TEMA;
  /** Bakılan yerin kadrajdaki konumu, 0..1. Üstte yazı varsa [0.5, 0.6]. */
  odak?: [number, number];
  /** Bakılan bölgenin kadrajı doldurma payı, 0..1. */
  doluluk?: number;
  /** Etiket yazısının boyu, piksel. */
  boyut?: number;
  /** Saniye; verilmezse sahnenin zamanı. */
  t?: number;
  ease?: (x: number) => number;
  style?: React.CSSProperties;
};

/** Gerçek ülke sınırlarıyla hareketli harita: kamera gezer, ülke boyanır, rota çizilir. Deniz saydamdır. */
export const DunyaHaritasi: React.FC<DunyaHaritasiProps> = ({kareler, vurgular = [], rotalar = [], noktalar = [], genislik: g = EN, oran = EN / BOY, vurgu = R.kirmizi, tema = 'acik', odak = [0.5, 0.5], doluluk, boyut = 46, t: verilen, ease, style}) => {
  const sahne = useSn();
  const t = verilen ?? sahne;
  const h = g / oran;
  const olcek = g / EN;
  const T = TEMA[tema];
  const ulkeler = ulkeleriAl();
  const {x: kx, y: ky, k} = haritaHali(ulkeler, kareler, t, g, h, doluluk, ease);
  const [ox, oy] = [g * odak[0], h * odak[1]];
  const ekran = ([x, y]: [number, number]): [number, number] => [ox + (x - kx) * k, oy + (y - ky) * k];
  const yerEkran = (y: Yer) => {const [a, b] = izdusum(y); return ekran([yakinKopya(a, kx), b]);};

  const boyali = vurgular.map((v) => ({...v, u: ulkeBul(ulkeler, v.ulke), p: ilerle(t, v.t ?? 0, 0.7)}));
  const rotaYollari = useMemo(() => rotalar.map((r) => rotaNoktalari(r.yerler, r.kavis)), [JSON.stringify(rotalar)]);

  // Yalnız kadraja giren kara parçaları çizilir. Dünya yana doğru yinelenir.
  const pay = 40 / k;
  const [sol, sag, ust, alt] = [kx - ox / k - pay, kx + (g - ox) / k + pay, ky - oy / k - pay, ky + (h - oy) / k + pay];
  const katlar: number[] = [];
  for (let n = Math.floor((sol + 180) / 360); n * 360 - 180 < sag; n++) katlar.push(n * 360);
  const gorunen = (kay: number, u: Ulke) => u.parcalar.filter(({kutu: [a, b, c, d]}) => a + kay < sag && c + kay > sol && b < alt && d > ust);
  // Uzaktan bakınca kalın çizgi adaları lekeye çevirir.
  const kiyi = Math.max(1.6, Math.min(5, k * 0.4)) * olcek;
  const ic = Math.max(0.8, Math.min(2.6, k * 0.22)) * olcek;
  const golge = Math.max(3, Math.min(10, k * 0.6)) * olcek;

  const ciz = (c: CanvasRenderingContext2D, px: number) => {
    const ayrinti = k <= 5 ? 0.08 : k <= 20 ? 0.02 : 0;
    /** Dünya birimiyle çizer; çizgi kalınlığı ve kay ekran pikselidir. */
    const boya = (kay: number, parcalar: Parca[], [dx, dy]: [number, number], dolgu: string | null, cizgi: string | null, kalin = 0) => {
      c.setTransform(k * px, 0, 0, k * px, (ox + (kay - kx) * k + dx) * px, (oy - ky * k + dy) * px);
      if (cizgi) [c.strokeStyle, c.lineWidth] = [cizgi, kalin / k];
      if (dolgu) c.fillStyle = dolgu;
      for (const a of parcalar) {
        const y = yolAl(a, ayrinti);
        if (cizgi) c.stroke(y.kiyi);
        if (dolgu) c.fill(y.dolgu, 'evenodd');
      }
    };
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, c.canvas.width, c.canvas.height);
    c.lineJoin = 'round';
    for (const kay of katlar) {
      // Çizgisinden küçük kalacak adacık leke olur, atlanır.
      const parcalar = Object.values(ulkeler).flatMap((u) => gorunen(kay, u)).filter(({kutu: [a, b, e, d]}) => Math.max(e - a, d - b) * k > kiyi * 3.5);
      boya(kay, parcalar, [golge, golge], T.golge, T.golge, kiyi);
      boya(kay, parcalar, [0, 0], null, T.cizgi, kiyi * 2);
      boya(kay, parcalar, [0, 0], T.kara, null);
      boya(kay, parcalar, [0, 0], null, T.cizgi, ic);
    }
    for (const v of boyali) {
      if (v.p <= 0) continue;
      for (const kay of katlar) {
        const parcalar = gorunen(kay, v.u);
        if (!parcalar.length) continue;
        const renk = v.renk ?? vurgu;
        // Boya, marka kesiğinin eğimiyle soldan sağa sürülür; ülke de kâğıttan hafifçe kalkar.
        const x0 = ekran([Math.max(sol, Math.min(...parcalar.map((a) => a.kutu[0] + kay))), 0])[0];
        const x1 = ekran([Math.min(sag, Math.max(...parcalar.map((a) => a.kutu[2] + kay))), 0])[0];
        const egik = Math.abs(Math.tan((KESIK_ACI * Math.PI) / 180)) * h;
        const x = x0 - 40 + (x1 - x0 + egik + 80) * v.p;
        const kalk = golge * 0.8 * v.p;
        c.save();
        c.setTransform(px, 0, 0, px, 0, 0);
        c.beginPath();
        [[-80, 0], [x, 0], [x - egik, h], [-80, h]].forEach(([a, b]) => c.lineTo(a, b));
        c.clip();
        boya(kay, parcalar, [0, 0], vurguTon(renk).derin, T.cizgi, kiyi);
        boya(kay, parcalar, [-kalk, -kalk], null, T.cizgi, kiyi * 2);
        boya(kay, parcalar, [-kalk, -kalk], renk, null);
        c.restore();
      }
    }
  };
  const tuval = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    // Ekran kartı aynı kareyi her seferinde bire bir aynı çizmez; parça render değişmeyen kareyi tanısın diye işlemcide çizilir.
    const c = tuval.current?.getContext('2d', {willReadFrequently: true});
    if (c) ciz(c, c.canvas.width / g);
  });
  const px = typeof window === 'undefined' ? 1 : window.devicePixelRatio;

  return (
    <div style={{position: 'relative', width: g, height: h, overflow: 'hidden', ...style}}>
      <canvas ref={tuval} width={Math.round(g * px)} height={Math.round(h * px)} style={{position: 'absolute', left: 0, top: 0, width: g, height: h}} />
      <svg width={g} height={h} style={{position: 'absolute', left: 0, top: 0}}>
        {rotalar.map((r, i) => {
          const p = ilerle(t, r.t ?? 0, r.sure ?? 1.4, E.ikisi);
          if (p <= 0) return null;
          const n = rotaYollari[i];
          const kay = yakinKopya(n[Math.floor(n.length / 2)][0], kx) - n[Math.floor(n.length / 2)][0];
          const {yol, aci} = cizgiKes(n.map(([a, b]) => ekran([a + kay, b])), p);
          const puan = yol.map((a) => a.map((z) => z.toFixed(1)).join(',')).join(' ');
          const renk = r.renk ?? vurgu;
          const uc = yol[yol.length - 1];
          const kesik = r.kesikli ? `${26 * olcek} ${20 * olcek}` : undefined;
          return (
            <g key={i} fill="none" strokeLinejoin="round">
              <polyline points={puan} stroke={T.cizgi} strokeWidth={20 * olcek} strokeDasharray={kesik} />
              <polyline points={puan} stroke={renk} strokeWidth={10 * olcek} strokeDasharray={kesik} />
              {r.uc === 'yok' ? null : (
                <g transform={`translate(${uc[0]} ${uc[1]}) rotate(${aci}) scale(${olcek * Math.min(1, p * 8)})`} fill={renk} stroke={T.cizgi} strokeWidth={6} strokeLinejoin="round">
                  {r.uc === 'ucak'
                    ? <path d="M46 0C46 -7 36 -9 26 -9L10 -9L-12 -42L-24 -42L-12 -9L-30 -9L-40 -21L-49 -21L-43 0L-49 21L-40 21L-30 9L-12 9L-24 42L-12 42L10 9L26 9C36 9 46 7 46 0Z" />
                    : <path d="M34 0L-16 -28L-6 0L-16 28Z" />}
                </g>
              )}
            </g>
          );
        })}
        {noktalar.map((n, i) => {
          const p = ilerle(t, n.t ?? 0, 0.45, E.geri);
          if (t < (n.t ?? 0)) return null;
          const [x, y] = yerEkran(n.yer);
          return <circle key={i} cx={x} cy={y} r={Math.max(0, 15 * olcek * p)} fill={n.renk ?? vurgu} stroke={T.cizgi} strokeWidth={7 * olcek} />;
        })}
      </svg>
      {boyali.map((v, i) => {
        if (!v.etiket) return null;
        const [x, y] = v.yer ? yerEkran(v.yer) : ekran([yakinKopya(v.u.orta[0], kx), v.u.orta[1]]);
        return <Plaka key={i} x={x} y={y} p={ilerle(t, (v.t ?? 0) + 0.25, 0.4)} boyut={boyut * olcek} zemin={T.plaka} renk={T.yazi}>{v.etiket === true ? v.u.ad : v.etiket}</Plaka>;
      })}
      {noktalar.map((n, i) => {
        if (!n.ad) return null;
        const [x, y] = yerEkran(n.yer);
        return <Plaka key={i} x={x} y={y} yon={n.yon ?? 'sag'} p={ilerle(t, (n.t ?? 0) + 0.12, 0.4)} boyut={boyut * olcek} zemin={T.plaka} renk={T.yazi}>{n.ad}</Plaka>;
      })}
    </div>
  );
};

/** Storyboard ve katalog kaydı. */
export const HARITA: Record<string, NesneKaydi> = {
  DunyaHaritasi: {
    Bilesen: DunyaHaritasi, oran: 1, oranBul: (o) => (o.oran as number | undefined) ?? EN / BOY, aciklama: 'Gerçek ülke sınırlarıyla hareketli harita; deniz sahnenin zeminidir',
    ozellikler: {
      kareler: "[{t, ulke: 'TUR' | ['TUR', ...], yer: [boylam, enlem], km}] kameranın gezdiği yerler", vurgular: '[{ulke, t, renk, etiket, yer}] boyanan ülkeler',
      rotalar: "[{yerler: [[boylam, enlem], ...], t, sure, uc: 'ok' | 'ucak' | 'yok', kesikli, kavis}]", noktalar: "[{yer, ad, t, yon: 'sag' | 'sol' | 'ust' | 'alt'}]",
      oran: 'genişlik / yükseklik', tema: "'acik' | 'koyu'", odak: 'bakılan yerin kadrajdaki konumu [x, y] 0..1', doluluk: 'bölgenin kadrajı doldurma payı 0..1', boyut: 'etiket yazısı, piksel', t: 'çizilecek an, saniye',
    },
    ornekler: [
      {oran: 1.4, t: 9, boyut: 70, kareler: [{t: 0, ulke: ['TUR', 'GRC', 'BGR']}], vurgular: [{ulke: 'TUR', etiket: true}]},
      {oran: 1.4, t: 9, boyut: 70, kareler: [{t: 0, ulke: ['FRA', 'DEU']}], rotalar: [{yerler: [[2.35, 48.86], [13.4, 52.52]]}], noktalar: [{yer: [2.35, 48.86], ad: 'Paris', yon: 'alt'}, {yer: [13.4, 52.52], ad: 'Berlin', yon: 'ust'}]},
    ],
  },
};
