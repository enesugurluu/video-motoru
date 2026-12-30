import React from 'react';
import {Yazi, type Kanca} from '../../kit/bilesen';
import {DunyaHaritasi} from '../../kit/harita';
import {HareketliYazi} from '../../kit/hareketli-yazi';
import {Makas} from '../../kit/nesne';
import {R, ilerle, useSn} from '../../kit/temel';

/** Aynı videonun denenecek açılışları. Üretmek için: npm run parca -- kanca ornek */
const YER: React.CSSProperties = {position: 'absolute', left: 84, top: 330};

const Harita: React.FC = () => (
  <>
    <DunyaHaritasi
      tema="koyu"
      vurgu={R.kirmizi}
      odak={[0.5, 0.62]}
      kareler={[{t: 0, yer: [20, 30], km: 24000}, {t: 1.5, ulke: 'TUR'}]}
      vurgular={[{ulke: 'TUR', t: 0.9, etiket: true}]}
    />
    <Yazi metin={'HARİTA DA\nKODDAN'} boyut={190} gir="yok" style={YER} />
  </>
);

const Soru: React.FC = () => {
  const p = ilerle(useSn(), 0.9, 0.5);
  return (
    <>
      <div style={{position: 'absolute', left: 220, top: 960, transform: `rotate(${-20 + 14 * p}deg)`}}><Makas genislik={640} vurgu={R.kirmizi} p={p} /></div>
      <HareketliYazi tur="fosfor" metin={'BU VİDEOYU\nKİM *KESTİ?*'} boyut={190} bas={0} style={YER} renk={R.murekkep} />
    </>
  );
};

export const KANCALAR: Record<string, Kanca> = {
  harita: {Icerik: Harita, zemin: R.murekkep},
  soru: {Icerik: Soru, zemin: R.kagit},
};
