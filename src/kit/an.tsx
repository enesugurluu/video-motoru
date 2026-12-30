import React, {createContext, useContext, useId, useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {anHali, birlestir, gecerliAnlar, sahneD, sahneninAnlari, type An, type AnHali, type AnV} from './an-hesap';
import {HizCizgileri, Sacilim} from './etki';
import {BOY, EN, KESIK_ACI, R, rast} from './temel';
import {useVideoZamani} from './zaman';

export type AnVeri = {anlar: An[]; kanca: An[] | null};
export const AnBaglami = createContext<AnVeri>({anlar: [], kanca: null});

const birim = (t: number) => t;
const yazilanUyarilar = new Set<string>();
const uyarilariYaz = (uyarilar: string[]) => {
  for (const u of uyarilar) {
    if (!yazilanUyarilar.has(u)) {
      yazilanUyarilar.add(u);
      console.warn(u);
    }
  }
};

const renkDegeri = (ad?: string): string => (ad && ad in R ? R[ad as keyof typeof R] : R.kirmizi);
const ayniRenk = (a?: string, b?: string) => Boolean(a && b && a.trim().toLowerCase() === b.trim().toLowerCase());
const karsitRenk = (renk: string, zemin?: string): string =>
  !ayniRenk(zemin, renk) ? renk : ayniRenk(zemin, R.murekkep) ? R.kagit : R.murekkep;
const parlamaRengi = (renk: string, zemin?: string): string =>
  !ayniRenk(zemin, R.kagit) ? R.kagit : ayniRenk(renk, R.kagit) ? R.murekkep : renk;

// -12° kesim doğrusu (ekran ortasından geçer, 200 px dışarı taşar).
const RAD = (KESIK_ACI * Math.PI) / 180;
const EGIM = Math.tan(RAD);
const Y_SOL = BOY / 2 + (-200 - EN / 2) * EGIM;
const Y_SAG = BOY / 2 + (EN + 200 - EN / 2) * EGIM;
const UST_KESIM = `polygon(-200px -200px, ${EN + 200}px -200px, ${EN + 200}px ${Y_SAG.toFixed(1)}px, -200px ${Y_SOL.toFixed(1)}px)`;
const ALT_KESIM = `polygon(-200px ${Y_SOL.toFixed(1)}px, ${EN + 200}px ${Y_SAG.toFixed(1)}px, ${EN + 200}px ${BOY + 200}px, -200px ${BOY + 200}px)`;
// Üst yarı doğruya dik yukarı + doğru boyunca sağa kayar.
const YARIK_UX = Math.sin(RAD) + Math.cos(RAD);
const YARIK_UY = -Math.cos(RAD) + Math.sin(RAD);

// Vizör: dört köşede L biçimi (kenardan 90 px içeride, kollar 130, kalınlık 14).
const VIZOR_KOSELER = [
  '90,90 220,90 220,104 104,104 104,220 90,220',
  `${EN - 90},90 ${EN - 90},220 ${EN - 104},220 ${EN - 104},104 ${EN - 220},104 ${EN - 220},90`,
  `${EN - 90},${BOY - 90} ${EN - 220},${BOY - 90} ${EN - 220},${BOY - 104} ${EN - 104},${BOY - 104} ${EN - 104},${BOY - 220} ${EN - 90},${BOY - 220}`,
  `90,${BOY - 90} 90,${BOY - 220} 104,${BOY - 220} 104,${BOY - 104} 220,${BOY - 104} 220,${BOY - 90}`,
];

/** Sahne içeriğini sarar; ses.json anlarına göre hareket ve katmanları çizer. An yoksa ek öğe üretmez. */
export const AnSarmal: React.FC<{
  bas: number;
  son: number;
  zemin?: string;
  children: React.ReactNode;
}> = ({bas, son, zemin, children}) => {
  const {anlar: hamAnlar, kanca: hamKanca} = useContext(AnBaglami);
  const {sn, cevir} = useVideoZamani(bas);
  const suzgecId = `an-bul-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`;
  const bv = cevir(bas);
  const sv = cevir(son);

  const gecerliAna = useMemo(() => {
    const r = gecerliAnlar(hamAnlar, cevir);
    uyarilariYaz(r.uyarilar);
    return r.anlar;
  }, [hamAnlar, cevir]);

  const gecerliKanca = useMemo(() => {
    if (hamKanca === null) return null;
    const r = gecerliAnlar(hamKanca, birim);
    uyarilariYaz(r.uyarilar);
    return r.anlar;
  }, [hamKanca]);

  const sahneAnlari = useMemo(
    () => sahneninAnlari(gecerliAna, gecerliKanca, bv, sv),
    [gecerliAna, gecerliKanca, bv, sv],
  );

  if (sahneAnlari.length === 0) return <>{children}</>;

  const etkin: {an: AnV; hal: AnHali}[] = [];
  for (const a of sahneAnlari) {
    const hal = anHali(sahneD(sn, a.tv, bv, sv), a);
    if (hal) etkin.push({an: a, hal});
  }
  const bir = birlestir(etkin);

  const savurmaVar = etkin.some((e) => e.an.an === 'savurma');
  const arkaRenk =
    bir.yarik > 0
      ? karsitRenk(renkDegeri(bir.yarikRenk ?? undefined), zemin)
      : savurmaVar
        ? R.murekkep
        : null;

  const donusumVar = bir.olcek !== 1 || bir.x !== 0 || bir.y !== 0 || bir.r !== 0;
  const icerikStili: React.CSSProperties = {
    transformOrigin: '50% 50%',
    transform: donusumVar
      ? `translate(${bir.x.toFixed(2)}px, ${bir.y.toFixed(2)}px) rotate(${bir.r.toFixed(3)}deg) scale(${bir.olcek.toFixed(5)})`
      : undefined,
    filter: bir.bulanik > 0.5 ? `url(#${suzgecId})` : undefined,
  };

  const yarim = bir.yarik / 2;
  const ux = yarim * YARIK_UX;
  const uy = yarim * YARIK_UY;
  const ustYariStili: React.CSSProperties | undefined =
    bir.yarik > 0 ? {clipPath: UST_KESIM, transform: `translate(${ux.toFixed(2)}px, ${uy.toFixed(2)}px)`} : undefined;
  const altYariStili: React.CSSProperties | undefined =
    bir.yarik > 0 ? {clipPath: ALT_KESIM, transform: `translate(${(-ux).toFixed(2)}px, ${(-uy).toFixed(2)}px)`} : undefined;

  return (
    <AbsoluteFill>
      {arkaRenk ? <AbsoluteFill style={{backgroundColor: arkaRenk}} /> : null}
      {bir.bulanik > 0.5 ? (
        <svg width={0} height={0} style={{position: 'absolute', pointerEvents: 'none'}}>
          <defs>
            <filter id={suzgecId} x="-25%" width="150%" y="-5%" height="110%">
              <feGaussianBlur stdDeviation={`${bir.bulanik.toFixed(2)} 0`} />
            </filter>
          </defs>
        </svg>
      ) : null}
      <AbsoluteFill style={icerikStili}>
        <AbsoluteFill style={ustYariStili}>
          {zemin ? <AbsoluteFill style={{backgroundColor: zemin}} /> : null}
          {children}
        </AbsoluteFill>
        {bir.yarik > 0 ? (
          <AbsoluteFill data-denetim="muaf" style={altYariStili}>
            {zemin ? <AbsoluteFill style={{backgroundColor: zemin}} /> : null}
            {children}
          </AbsoluteFill>
        ) : null}
      </AbsoluteFill>
      {etkin.map(({an, hal}, i) =>
        hal.karartma > 0 ? (
          <AbsoluteFill
            key={`k-${an.tv}-${i}`}
            style={{
              background: `radial-gradient(ellipse at center, transparent 35%, ${R.murekkep} 100%)`,
              opacity: hal.karartma,
              pointerEvents: 'none',
            }}
          />
        ) : null,
      )}
      {etkin.map(({an, hal}, i) => {
        if (hal.akis <= 0) return null;
        const tohum = Math.round(an.tv * 1000);
        const yon = an.yon ?? 1;
        const cizgiRenk = karsitRenk(renkDegeri(an.renk), zemin);
        return (
          <svg
            key={`a-${an.tv}-${i}`}
            width={EN}
            height={BOY}
            viewBox={`0 0 ${EN} ${BOY}`}
            style={{position: 'absolute', inset: 0, opacity: hal.akis, pointerEvents: 'none'}}
          >
            {Array.from({length: 14}, (_, j) => {
              const s = tohum * 53 + j * 11;
              const y = rast(s + 1) * BOY;
              const h = 6 + rast(s + 2) * 20;
              const w = 500 + rast(s + 3) * 800;
              const x = rast(s + 4) * EN - yon * (1 - hal.akis) * 900;
              return (
                <polygon
                  key={j}
                  points={`${x.toFixed(1)},${y.toFixed(1)} ${(x + w).toFixed(1)},${y.toFixed(1)} ${(x + w).toFixed(1)},${(y + h).toFixed(1)} ${x.toFixed(1)},${(y + h).toFixed(1)}`}
                  fill={j % 2 === 0 ? cizgiRenk : R.kagit}
                />
              );
            })}
          </svg>
        );
      })}
      {etkin.map(({an, hal}, i) =>
        hal.isin >= 0 && hal.isin < 1 ? (
          <HizCizgileri
            key={`i-${an.tv}-${i}`}
            p={hal.isin}
            renk={karsitRenk(renkDegeri(an.renk), zemin)}
            tohum={Math.round(an.tv * 1000)}
          />
        ) : null,
      )}
      {etkin.map(({an, hal}, i) =>
        hal.parca >= 0 && hal.parca < 1 ? (
          <Sacilim
            key={`p-${an.tv}-${i}`}
            p={hal.parca}
            renkler={[karsitRenk(renkDegeri(an.renk), zemin), R.kagit, R.murekkep]}
            tohum={Math.round(an.tv * 1000)}
          />
        ) : null,
      )}
      {etkin.map(({an, hal}, i) =>
        hal.vizor > 0 ? (
          <svg
            key={`v-${an.tv}-${i}`}
            width={EN}
            height={BOY}
            viewBox={`0 0 ${EN} ${BOY}`}
            style={{position: 'absolute', inset: 0, opacity: hal.vizor, pointerEvents: 'none'}}
          >
            {VIZOR_KOSELER.map((pts, j) => (
              <polygon key={j} points={pts} fill={parlamaRengi(renkDegeri(an.renk), zemin)} />
            ))}
          </svg>
        ) : null,
      )}
      {etkin.map(({an, hal}, i) =>
        hal.parlama > 0 ? (
          <AbsoluteFill
            key={`f-${an.tv}-${i}`}
            style={{
              backgroundColor: parlamaRengi(renkDegeri(an.renk), zemin),
              opacity: hal.parlama,
              pointerEvents: 'none',
            }}
          />
        ) : null,
      )}
    </AbsoluteFill>
  );
};
