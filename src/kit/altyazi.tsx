import React from 'react';
import {FontKapisi} from './bilesen';
import {E, FONT, R, ilerle, karis, olc, useSn} from './temel';

/** araclar/altyazi.py üretir; metni düzeltmek için altyazi/<id>.txt dosyasını değiştirin. */
export type AltyaziVeri = {
  /** false: altyazı videoda görünmez (altyazi/<id>.txt içindeki @goster). */
  goster?: boolean;
  renk: string;
  seritler: {b: number; s: number; y: number; gir: boolean; k: {m: string; b: number}[]}[];
};

const PUNTO = 68;
const ARA = 34;
const BOYU = 118;
/** −12° marka kesiğinin şeritteki yarım kayması. */
const EGIK = 25;
const ORTA = 512;
const EN_COK = 872;
type Renk = 'kirmizi' | 'sari' | 'mavi' | 'nane';
const AKTIF: Record<Renk, string> = {kirmizi: R.kagit, mavi: R.kagit, sari: R.murekkep, nane: R.murekkep};

const Serit: React.FC<{v: AltyaziVeri['seritler'][number]; renk: Renk; t: number}> = ({v, renk, t}) => {
  const en = v.k.map((w) => (olc(w.m, 92, 800, -0.01) * PUNTO) / 100);
  const toplam = en.reduce((a, x) => a + x, 0) + ARA * (en.length - 1);
  const xs = en.map((_, i) => ORTA - toplam / 2 + en.slice(0, i).reduce((a, x) => a + x + ARA, 0));
  let ak = 0;
  while (ak < v.k.length - 1 && t >= v.k[ak + 1].b) ak++;
  // Vurgu bloğu bir önceki sözcükten kayarak gelir.
  const p = ak ? ilerle(t, v.k[ak].b, 0.16) : 1;
  const onceki = Math.max(0, ak - 1);
  const sol = karis(xs[onceki], xs[ak], p) - 14;
  const sag = karis(xs[onceki] + en[onceki], xs[ak] + en[ak], p) + 14;
  const L = ORTA - toplam / 2 - 44;
  const S = ORTA + toplam / 2 + 44;
  const olcek = Math.min(1, EN_COK / (S - L + 2 * EGIK));
  const g = v.gir ? ilerle(t, v.b - 0.04, 0.24) : 1;
  const kesik = karis(L - EGIK - 10, S + EGIK + 60, g);
  const blok = [[sol + 15, 14], [sag + 15, 14], [sag - 6, BOYU - 14], [sol - 6, BOYU - 14]];
  const yazilar = (stil: (i: number) => React.CSSProperties) => v.k.map((w, i) => (
    <div key={i} style={{position: 'absolute', left: xs[i], top: BOYU / 2 - PUNTO * 0.54, fontFamily: FONT.ana, fontWeight: 800, fontStretch: '92%', fontSize: PUNTO, lineHeight: 1.08, letterSpacing: '-0.01em', whiteSpace: 'pre', ...stil(i)}}>{w.m}</div>
  ));
  return (
    <div style={{position: 'absolute', left: 0, top: v.y, width: 1080, height: BOYU, transformOrigin: `${ORTA}px 50%`, transform: olcek < 1 ? `scale(${olcek})` : undefined}}>
      <div style={{position: 'absolute', inset: 0, clipPath: g < 1 ? `polygon(-200px -20px,${kesik + EGIK}px -20px,${kesik - EGIK}px 140px,-200px 140px)` : undefined}}>
        <svg style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}} width={1080} height={BOYU}>
          <polygon points={`${L + EGIK},0 ${S + EGIK},0 ${S - EGIK},${BOYU} ${L - EGIK},${BOYU}`} fill={R.murekkep} stroke={R.kagit} strokeWidth={5} />
        </svg>
        {yazilar((i) => ({color: R.kagit, opacity: i > ak ? 0.62 : 1}))}
        {/* Bloğun altında kalan harfler aktif renkte: kayarken de okunur. */}
        <div style={{position: 'absolute', inset: 0, clipPath: `polygon(${blok.map(([x, y]) => `${x}px ${y}px`).join(',')})`}}>
          <div style={{position: 'absolute', inset: 0, backgroundColor: R[renk]}} />
          {yazilar(() => ({color: AKTIF[renk]}))}
        </div>
      </div>
    </div>
  );
};

/** Konuşulan sözcüğü vurgulayan "Kesik şerit". Videonun gerçek saniyesiyle çalışır; Zaman katmanının dışında durmalı. */
export const Altyazi: React.FC<{veri: AltyaziVeri}> = ({veri}) => {
  const t = useSn() + 1e-6;
  const v = veri.goster === false ? undefined : veri.seritler.find((s) => t >= s.b && t < s.s);
  return <FontKapisi>{v ? <Serit v={v} renk={veri.renk as Renk} t={t} /> : null}</FontKapisi>;
};
