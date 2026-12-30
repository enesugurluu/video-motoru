import React, {createContext, useCallback, useContext} from 'react';
import {Freeze, useCurrentFrame, useVideoConfig} from 'remotion';
import {capaCevir, genislet, type Capa} from './an-hesap';

export {genislet, type Capa} from './an-hesap';
export type Esitleme = {sureSn: number; capa: Capa[]; bosluk?: [number, number][]};

const Baglam = createContext<{sn: number; noktalar: Capa[]} | null>(null);
const birim = (t: number) => t;

/** Çocukları eşitlenmiş zamanda oynatır. */
export const Zaman: React.FC<{capa: Capa[]; children: React.ReactNode}> = ({capa, children}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const noktalar = React.useMemo(() => genislet(capa), [capa]);
  const sn = f / fps;
  return (
    <Baglam.Provider value={{sn, noktalar}}>
      <Freeze frame={Math.max(0, capaCevir(noktalar, sn, 1) * fps)}>{children}</Freeze>
    </Baglam.Provider>
  );
};

/** bas..bas+sure (sahne saniyesi) aralığını videoda sabit hızla geçer; sabit hızlı hareketler için. */
export const useSabit = (bas: number, sure: number, yedek: number): number => {
  const b = useContext(Baglam);
  if (!b) return yedek;
  const v0 = capaCevir(b.noktalar, bas, 0);
  const v1 = capaCevir(b.noktalar, bas + sure, 0);
  return ((b.sn - v0) / (v1 - v0)) * sure;
};

/** Gerçek video saniyesi ve sahne->video zaman çeviricisi. Zaman dışında birim çeviri kullanır. */
export const useVideoZamani = (bas = 0): {sn: number; cevir: (t: number) => number} => {
  const b = useContext(Baglam);
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const noktalar = b?.noktalar ?? null;
  const cevirFn = useCallback((t: number) => (noktalar ? capaCevir(noktalar, t, 0) : t), [noktalar]);
  return {sn: b ? b.sn : bas + f / fps, cevir: noktalar ? cevirFn : birim};
};
