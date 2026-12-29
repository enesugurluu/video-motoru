import React, {createContext, useContext} from 'react';
import {Freeze, useCurrentFrame, useVideoConfig} from 'remotion';

/** [sahne saniyesi, videodaki saniye] çiftleri; sahneleri konuşmaya bağlar. */
export type Capa = [number, number];
export type Esitleme = {sureSn: number; capa: Capa[]; bosluk?: [number, number][]};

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

const cevir = (n: Capa[], x: number, a: 0 | 1): number => {
  const b = a === 0 ? 1 : 0;
  let i = 0;
  while (i < n.length - 2 && x >= n[i + 1][a]) i++;
  const [p, q] = [n[i], n[i + 1]];
  return p[b] + ((x - p[a]) / (q[a] - p[a])) * (q[b] - p[b]);
};

const Baglam = createContext<{sn: number; noktalar: Capa[]} | null>(null);

/** Çocukları eşitlenmiş zamanda oynatır. */
export const Zaman: React.FC<{capa: Capa[]; children: React.ReactNode}> = ({capa, children}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const noktalar = React.useMemo(() => genislet(capa), [capa]);
  const sn = f / fps;
  return (
    <Baglam.Provider value={{sn, noktalar}}>
      <Freeze frame={Math.max(0, cevir(noktalar, sn, 1) * fps)}>{children}</Freeze>
    </Baglam.Provider>
  );
};

/** bas..bas+sure (sahne saniyesi) aralığını videoda sabit hızla geçer; sabit hızlı hareketler için. */
export const useSabit = (bas: number, sure: number, yedek: number): number => {
  const b = useContext(Baglam);
  if (!b) return yedek;
  const v0 = cevir(b.noktalar, bas, 0);
  const v1 = cevir(b.noktalar, bas + sure, 0);
  return ((b.sn - v0) / (v1 - v0)) * sure;
};
