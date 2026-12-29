import React, {createContext, useContext} from 'react';
import {AbsoluteFill, useVideoConfig} from 'remotion';
import {ArsivFoto, Baski, FOTO_PAY, fotoZemin, oranBul, type Odak} from './arsiv';
import type {BaskiTuru} from './baski';
import {sarsinti} from './bilesen';
import {EN_YAKIN, kameraHali, katmanDonusumu, mesafe, sakin, type DerinKare, type KameraHali} from './derinlik-hesap';
import {TON} from './nesne/ortak';
import {BOY, EN, R, useSn} from './temel';

export {sakin, type DerinKare} from './derinlik-hesap';

const Hal = createContext<KameraHali | null>(null);

/**
 * Derinlikli kamera. İçine yalnız Katman ve DerinFoto konur; her katman uzaklığına göre ayrı hareket eder.
 * Kameradan etkilenmeyecek yazı bileşenin dışında durur.
 * nefes: kamera dururken kaç piksel süzülsün (0: tam durur).
 */
export const DerinKamera: React.FC<{kareler: DerinKare[]; ease?: (x: number) => number; vuruslar?: number[]; guc?: number; nefes?: number; children: React.ReactNode}> = ({kareler, ease = sakin, vuruslar = [], guc = 14, nefes = 0, children}) => {
  const t = useSn();
  const h = kameraHali(t, kareler, ease, EN, BOY);
  const s = sarsinti(t, vuruslar, guc);
  const hal = {
    x: h.x + Math.sin(t * 0.9) * nefes - s.x / h.z,
    y: h.y + (Math.cos(t * 0.7) - 1) * nefes * 0.7 - s.y / h.z,
    z: h.z,
    r: h.r + s.r,
  };
  return <Hal.Provider value={hal}><AbsoluteFill style={{isolation: 'isolate'}}>{children}</AbsoluteFill></Hal.Provider>;
};

/**
 * u uzaklığındaki saydam levha: 1 odak düzlemi, büyük uzak, küçük yakın. İçerik normal ekran koordinatında yerleştirilir.
 * Yakın olan kendiliğinden öne çizilir. bulanik: piksel, yalnız bilerek.
 */
export const Katman: React.FC<{u?: number; bulanik?: number; children: React.ReactNode}> = ({u = 1, bulanik = 0, children}) => {
  const {width, height} = useVideoConfig();
  const k = useContext(Hal);
  if (!k) throw new Error('Katman yalnız DerinKamera içinde kullanılır.');
  const d = katmanDonusumu(k, u, EN, BOY);
  if (!d) return null;
  // Kameranın dibine gelen katman birden kaybolmasın.
  const saydam = u < 1 ? Math.min(1, (mesafe(k.z, u) - EN_YAKIN) / 0.1) : 1;
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width, height, zIndex: Math.round(10000 / u), opacity: saydam, filter: bulanik ? `blur(${bulanik}px)` : undefined, transformOrigin: '0 0', transform: `translate(${EN / 2}px,${BOY / 2}px) rotate(${d.r}deg) scale(${d.olcek}) translate(${-d.x}px,${-d.y}px)`}}>{children}</div>
  );
};

/** Fotoğraftan ayrılacak figür. yol: gösterilen bölümde 0..1 noktalar, saat yönünde. u: fotoğraftan yakın olmalı. */
export type Figur = {yol: [number, number][]; u: number};

/**
 * Figürleri makasla kesilip öne alınmış arşiv fotoğrafı. Kesilen yerin arkası `delik` rengiyle dolar,
 * böylece kamera kayınca figürün ikinci kopyası görünmez.
 */
export const DerinFoto: React.FC<{
  ad: string; x: number; y: number; genislik: number; figurler: Figur[];
  u?: number; aci?: number; odak?: Odak; vurgu?: string; ton?: 'kagit' | 'vurgu'; delik?: string;
  /** Figürün kâğıt konturu, piksel. */
  kontur?: number;
  /** Fotoğrafın ve figürlerin baskı görünümü; ArsivFoto ile aynı. */
  baski?: BaskiTuru; tram?: number;
  bant?: boolean; temsili?: boolean; kunye?: boolean; kunyeRenk?: string;
}> = ({ad, x, y, genislik: g, figurler, u = 1, aci = 0, odak = [0, 0, 1, 1], vurgu = R.kirmizi, ton = 'kagit', delik = vurgu, kontur = 7, baski, tram, ...foto}) => {
  const h = g / oranBul(ad, odak);
  const [ig, ih] = [g - 2 * FOTO_PAY, h - 2 * FOTO_PAY];
  const kutu: React.CSSProperties = {position: 'absolute', left: x, top: y, width: g, height: h, transform: `rotate(${aci}deg)`};
  const ic: React.CSSProperties = {position: 'absolute', left: FOTO_PAY, top: FOTO_PAY, width: ig, height: ih};
  const yol = (f: Figur) => f.yol.map(([a, b]) => `${a * ig},${b * ih}`).join(' ');
  return (
    <>
      <Katman u={u}>
        <div style={kutu}>
          <ArsivFoto ad={ad} genislik={g} odak={odak} vurgu={vurgu} ton={ton} baski={baski} tram={tram} {...foto} />
          <svg width={ig} height={ih} style={{...ic, overflow: 'visible'}}>{figurler.map((f, i) => <polygon key={i} points={yol(f)} fill={delik} />)}</svg>
        </div>
      </Katman>
      {figurler.map((f, i) => (
        <Katman key={i} u={f.u}>
          <div style={kutu}>
            <svg width={ig} height={ih} style={{...ic, overflow: 'visible'}}>
              <polygon points={yol(f)} fill={TON.kagitAcik} stroke={TON.kagitAcik} strokeWidth={kontur * 2} strokeLinejoin="round" />
            </svg>
            <div style={{...ic, clipPath: `polygon(${f.yol.map(([a, b]) => `${a * 100}% ${b * 100}%`).join(',')})`}}>
              <Baski ad={ad} odak={odak} g={ig} h={ih} zemin={fotoZemin(ton, vurgu, baski)} baski={baski} tram={tram} />
            </div>
          </div>
        </Katman>
      ))}
    </>
  );
};
