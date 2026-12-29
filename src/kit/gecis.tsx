import React, {createContext, useContext} from 'react';
import {AbsoluteFill} from 'remotion';
import {ARSIV} from './arsiv';
import {sakin} from './derinlik-hesap';
import {ACIKLIK, dalis, ekranCevresi, evreler, goz, seritCevresi, type Aciklik, type Nokta} from './gecis-hesap';
import {NESNELER as KIT} from './nesne';
import {BOY, EN, KESIK_ACI, R, karis, useSn} from './temel';

const NESNELER = {...KIT, ...ARSIV};

type Yer = {x: number; y: number; g: number; aci?: number};
/**
 * İki sahneyi bağlayan nesne. Aynı kayıt hem GecisCikis'e hem GecisGiris'e verilir.
 * icinden: nesnenin açıklığına dalınır. tasi: nesne `varis`a giderken arkasındaki sahne açılır.
 * supur: nesne ekranı geçer (x kullanılmaz).
 */
export type Gecis = Yer & {
  tur: 'icinden' | 'tasi' | 'supur';
  /** Ortak nesnenin adı (Buyutec, Kapi, ArsivBelge...). */
  ad: string;
  ozellik?: Record<string, unknown>;
  vurgu?: string;
  sure?: number;
  varis?: Yer;
  /** icinden: tabloda açıklığı olmayan nesne için dışbükey çevre, nesne kutusunun 0..1 oranı. */
  delik?: Nokta[];
  /** supur: 1 soldan sağa, -1 sağdan sola. */
  yon?: 1 | -1;
};

const Hal = createContext<{gecis: Gecis; p: number} | null>(null);
const sinir = (x: number) => Math.min(1, Math.max(0, x));
const yukseklik = (g: Gecis, en = g.g) => {
  const k = NESNELER[g.ad];
  if (!k) throw new Error(`Geçiş nesnesi yok: ${g.ad}`);
  return en / (k.oranBul?.(g.ozellik ?? {}) ?? k.oran);
};
const aciklik = (g: Gecis, k: number): Aciklik => {
  if (g.delik) return {sekil: g.delik};
  const f = ACIKLIK[g.ad];
  if (!f || g.ozellik?.tur === 'kasa') throw new Error(`${g.ad} içinden geçilemez; delik ver ya da başka nesne seç.`);
  return f(g.ozellik ?? {}, k);
};
const cokgen = (n: Nokta[]) => `polygon(${n.map(([x, y]) => `${x.toFixed(2)}px ${y.toFixed(2)}px`).join(',')})`;

const Nesne: React.FC<{gecis: Gecis; yer: Yer; ek?: Record<string, unknown>}> = ({gecis: g, yer, ek}) => {
  const {Bilesen} = NESNELER[g.ad];
  return (
    <div style={{position: 'absolute', left: yer.x, top: yer.y, width: yer.g, height: yukseklik(g, yer.g), transform: `rotate(${yer.aci ?? 0}deg)`}}>
      <Bilesen genislik={yer.g} vurgu={g.vurgu ?? R.kirmizi} {...g.ozellik} {...ek} />
    </div>
  );
};

/** Eski sahnedeki geçiş nesnesi. Yeri geçiş kaydından gelir; ozellik ile sahne içi hareketi verilir.
 * Sahne kendisi de geçişle geliyorsa GecisGiris'in içine konur; dışında kalırsa geçiş bitmeden eski sahnenin üstünde belirir. */
export const GecisNesnesi: React.FC<{ozellik?: Record<string, unknown>}> = ({ozellik}) => {
  const h = useContext(Hal);
  if (!h) throw new Error('GecisNesnesi yalnız GecisCikis içinde kullanılır.');
  const {gecis: g, p} = h;
  // Taşınan nesneyi geçiş başlayınca GecisGiris çizer; süpüren nesne eski sahnede hiç yoktur.
  if (g.tur === 'supur' || (g.tur === 'tasi' && p > 0)) return null;
  return <Nesne gecis={g} yer={g} ek={g.ad === 'Kapi' && g.tur === 'icinden' ? {...ozellik, p: sakin(evreler(g.ad, p)[0])} : ozellik} />;
};

type Ortak = {gecis: Gecis; /** Verilirse saat yerine bu kullanılır (0..1). */ p?: number; children: React.ReactNode};
const ilerleme = (t: number, bas: number, g: Gecis, p?: number) => p ?? sinir((t - bas) / (g.sure ?? 0.8));

/** Eski sahnenin içeriğini sarar. bas: geçişin başladığı sahne saniyesi. Sahne en az bas + sure kadar sürmelidir. */
export const GecisCikis: React.FC<Ortak & {bas?: number}> = ({gecis: g, bas = 0, p: sabit, children}) => {
  const p = ilerleme(useSn(), bas, g, sabit);
  if (p >= 1) return null;
  let donusum: string | undefined;
  if (g.tur === 'icinden' && p > 0) {
    const d = dalis(sakin(evreler(g.ad, p)[1]), aciklik(g, 1), {...g, h: yukseklik(g), aci: g.aci ?? 0}, EN, BOY);
    donusum = `translate(${d.konum[0]}px,${d.konum[1]}px) rotate(${d.r}deg) scale(${d.olcek}) translate(${-d.merkez[0]}px,${-d.merkez[1]}px)`;
  }
  return <Hal.Provider value={{gecis: g, p}}><AbsoluteFill style={{transformOrigin: '0 0', transform: donusum}}>{children}</AbsoluteFill></Hal.Provider>;
};

/**
 * Yeni sahnenin içeriğini sarar; sahne geçişle aynı anda başlar ve zemini saydam bırakılır, renk buraya verilir.
 * tasi'da nesneyi geçişten sonra da bu çizer. Sahnenin kendi çıkış geçişi de varsa GecisCikis dışta, GecisGiris içtedir.
 */
export const GecisGiris: React.FC<Ortak & {zemin: string; nesneOzellik?: Record<string, unknown>}> = ({gecis: g, zemin, p: sabit, nesneOzellik, children}) => {
  const p = ilerleme(useSn(), 0, g, sabit);
  const bitti = p >= 1;
  let kesim: string | undefined;
  let ic: string | undefined;
  let alt: React.ReactNode = null;
  let ust: React.ReactNode = null;
  if (g.tur === 'icinden' && !bitti) {
    const [k, q] = evreler(g.ad, p);
    const yer = {...g, h: yukseklik(g), aci: g.aci ?? 0};
    const d = dalis(sakin(q), aciklik(g, 1), yer, EN, BOY);
    // Kapı açılırken görünen bölüm daralır ama dalışın ortası oynamaz: çevre, tam açıklığın ortasına göre hesaplanır.
    const tam = aciklik(g, 1);
    const b = sakin(goz(g.ad, p));
    kesim = cokgen(ekranCevresi(d, {sekil: aciklik(g, sakin(k)).sekil, cekirdek: tam.cekirdek ?? tam.sekil}, yer).map(([x, y]) => [karis(d.konum[0], x, b), karis(d.konum[1], y, b)]));
    ic = `translate(${d.konum[0]}px,${d.konum[1]}px) rotate(${yer.aci + d.r}deg) scale(${d.olcek / d.son}) translate(${-EN / 2}px,${-BOY / 2}px)`;
  }
  if (g.tur === 'tasi') {
    const v = g.varis ?? g;
    const q = sakin(p);
    // Yer değiştirirken masadan hafifçe kalkar.
    const en = karis(g.g, v.g, q) * (1 + 0.1 * Math.sin(Math.PI * q));
    const [ox, oy] = [karis(g.x + g.g / 2, v.x + v.g / 2, q), karis(g.y + yukseklik(g) / 2, v.y + yukseklik(g, v.g) / 2, q)];
    ust = <Nesne gecis={g} yer={{x: ox - en / 2, y: oy - yukseklik(g, en) / 2, g: en, aci: karis(g.aci ?? 0, v.aci ?? 0, q)}} ek={nesneOzellik} />;
    if (!bitti) {
      const yarim = 2300 * q ** 1.6;
      kesim = cokgen(seritCevresi(ox, oy, yarim, KESIK_ACI));
      alt = <AbsoluteFill style={{backgroundColor: g.vurgu ?? R.kirmizi, clipPath: cokgen(seritCevresi(ox, oy, yarim + 30 * Math.min(1, p * 6), KESIK_ACI))}} />;
    }
  }
  if (g.tur === 'supur' && !bitti) {
    const yon = g.yon ?? 1;
    const h = yukseklik(g);
    const egim = Math.tan((-KESIK_ACI * Math.PI) / 180);
    const cy = g.y + h / 2;
    const pay = Math.max(g.g / 2, g.g * 0.3 + egim * Math.max(cy, BOY - cy)) + 60;
    const X = yon > 0 ? karis(-pay, EN + pay, sakin(p)) : karis(EN + pay, -pay, sakin(p));
    const cizgi = (dx: number): [Nokta, Nokta] => [[X + dx + cy * egim, 0], [X + dx - (BOY - cy) * egim, BOY]];
    const [a, b] = cizgi(0);
    kesim = cokgen([a, b, [-yon * 4000, BOY], [-yon * 4000, 0]]);
    const bant = (dx: number, w: number, renk: string) => <AbsoluteFill style={{backgroundColor: renk, clipPath: cokgen([...cizgi(dx - w), ...cizgi(dx + w).reverse()] as Nokta[])}} />;
    ust = <>{bant(16, g.g * 0.3, R.murekkep)}{bant(0, g.g * 0.3, g.vurgu ?? R.kirmizi)}<Nesne gecis={g} yer={{x: X - g.g / 2, y: g.y, g: g.g, aci: (g.aci ?? 0) + karis(-10, 10, p) * yon}} /></>;
  }
  return (
    <AbsoluteFill>
      {alt}
      {/* Sonraki geçiş bu sahneyi büyütüp kaydırınca kenar açığı kalmasın. */}
      {bitti ? <div style={{position: 'absolute', inset: -BOY, backgroundColor: zemin}} /> : null}
      <AbsoluteFill style={{backgroundColor: zemin, clipPath: kesim, overflow: bitti ? undefined : 'hidden'}}>
        <AbsoluteFill style={{transformOrigin: ic ? '0 0' : undefined, transform: ic}}>{children}</AbsoluteFill>
      </AbsoluteFill>
      {ust}
    </AbsoluteFill>
  );
};
