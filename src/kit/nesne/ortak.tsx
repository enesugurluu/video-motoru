import React from 'react';
import {KESIK_ACI, R} from '../temel';

/** Kesme kâğıt tonları. Vurgunun koyu ve açık tonu vurguTon() ile alınır. */
export const TON = {
  kagitAcik: '#FAF7F0',
  kagitKoyu: '#DFD8CB',
  kagitGolge: '#C2BBAE',
  komurAcik: '#26262E',
  tenAcik: '#E4C7AD',
  tenKoyu: '#C5A285',
} as const;

const VURGU: Record<string, {acik: string; koyu: string; derin: string; ustu: string}> = {
  [R.kirmizi]: {acik: '#FF6A55', koyu: '#C82712', derin: '#7A1508', ustu: R.kagit},
  [R.sari]: {acik: '#F2FF8C', koyu: '#B9CC1F', derin: '#6B7710', ustu: R.murekkep},
  [R.mavi]: {acik: '#5273FF', koyu: '#1C39C7', derin: '#11227A', ustu: R.kagit},
  [R.nane]: {acik: '#8BF9D2', koyu: '#1FBE84', derin: '#0E6B4A', ustu: R.murekkep},
};
/** Vurgu renginin açık/koyu/derin tonu ve üstüne yazılacak yazının rengi. */
export const vurguTon = (renk: string) => VURGU[renk] ?? VURGU[R.kirmizi];

/** Bütün ortak nesnelerin aldığı özellikler. */
export type NesneOrtak = {
  /** Çizim genişliği (px); yükseklik orana göre çıkar. */
  genislik?: number;
  /** Videonun vurgu rengi (R.kirmizi | R.sari | R.mavi | R.nane). */
  vurgu?: string;
  /** Nesnenin kendi hareketi, 0..1 (açılma, damgalanma...). Durağan son hâl: 1. */
  p?: number;
  /** Sürekli hareket için saniye. */
  t?: number;
  style?: React.CSSProperties;
};

export type NesneKaydi = {
  Bilesen: React.ComponentType<any>;
  /** genişlik / yükseklik */
  oran: number;
  /** Oran özelliklere bağlıysa (arşiv görselleri) gerçek oranı verir. */
  oranBul?: (ozellik: Record<string, unknown>) => number;
  aciklama: string;
  /** Ortak özellikler dışındakiler: ad -> ne işe yarar, hangi değerleri alır. */
  ozellikler: Record<string, string>;
  /** Katalogda gösterilecek örnek özellik setleri (en az 1). */
  ornekler: Record<string, unknown>[];
};

export const KONTUR = 9;

/** Nesne tuvali: viewBox birimleriyle çizilir, genişliğe ölçeklenir. */
export const Tuval: React.FC<{g: number; vb: [number, number]; style?: React.CSSProperties; children: React.ReactNode}> = ({g, vb, style, children}) => (
  <svg width={g} height={(g * vb[1]) / vb[0]} viewBox={`0 0 ${vb[0]} ${vb[1]}`} style={{display: 'block', overflow: 'visible', ...style}}>{children}</svg>
);

/** −12° eğimli, ekranı boydan boya geçen düz kâğıt şerit. */
export const KesikBant: React.FC<{y: number; kalinlik: number; renk: string; golge?: string; kay?: number; style?: React.CSSProperties}> = ({y, kalinlik, renk, golge, kay = 0, style}) => {
  const en = 1640;
  const e = Math.abs(Math.tan((KESIK_ACI * Math.PI) / 180)) * en;
  return (
    <svg width={en} height={kalinlik + e} viewBox={`0 0 ${en} ${kalinlik + e}`} style={{position: 'absolute', left: -280 + kay, top: y - e / 2, overflow: 'visible', pointerEvents: 'none', ...style}}>
      {golge ? <polygon points={`16,${e + 18} ${en + 16},18 ${en + 16},${kalinlik + 18} 16,${e + kalinlik + 18}`} fill={golge} /> : null}
      <polygon points={`0,${e} ${en},0 ${en},${kalinlik} 0,${e + kalinlik}`} fill={renk} />
    </svg>
  );
};
