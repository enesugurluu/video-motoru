import React from 'react';
import {AbsoluteFill} from 'remotion';
import {FontKapisi, Gren, Kamera, KesikGecis, Sahne} from '../../kit/bilesen';
import {HareketliYazi} from '../../kit/hareketli-yazi';
import {Buyutec, Dosya, Kilit, KumSaati, Megafon} from '../../kit/nesne';
import {E, R, ilerle, useSn} from '../../kit/temel';

/** Örnek video: altı yazı hareketi, birkaç ortak nesne ve ses.json içindeki karşılıkları. */
const VURUS = 0.6; // 100 BPM
const T1 = 4 * VURUS;
const T2 = 8 * VURUS;
const T3 = 12 * VURUS;
const T4 = 16 * VURUS;
const T5 = 20 * VURUS;
const SON = 24 * VURUS;

const YER: React.CSSProperties = {position: 'absolute', left: 84, top: 330};

/** Alttan gelip hafifçe salınan nesne. */
const Nesne: React.FC<{x: number; y: number; aci?: number; children: React.ReactNode}> = ({x, y, aci = 0, children}) => {
  const t = useSn();
  const q = ilerle(t, 0.1, 0.6);
  return <div style={{position: 'absolute', left: x, top: y + (1 - q) * 900, transform: `rotate(${aci + Math.sin(t * 1.6) * 1.5}deg)`}}>{children}</div>;
};

const Yakin: React.FC<{children: React.ReactNode}> = ({children}) => (
  <Kamera ease={E.dogrusal} kareler={[{t: 0, x: 540, y: 960, z: 1}, {t: T1, x: 540, y: 950, z: 1.05}]}>{children}</Kamera>
);

export const Video: React.FC = () => (
  <FontKapisi>
    <AbsoluteFill style={{backgroundColor: R.murekkep}}>
      <Sahne bas={0} son={T1} zemin={R.murekkep}>
        <Yakin>
          <Nesne x={250} y={860} aci={-6}><Dosya genislik={560} vurgu={R.kirmizi} /></Nesne>
          <HareketliYazi tur="daktilo" metin={'Video motoru\nÖrnek kayıt\nHer şey koddan'} boyut={80} bas={0.15} style={YER} />
        </Yakin>
      </Sahne>
      <Sahne bas={T1} son={T2} zemin={R.kagit}>
        <Yakin>
          <Nesne x={300} y={960} aci={8}><Buyutec genislik={480} vurgu={R.kirmizi} /></Nesne>
          <HareketliYazi tur="fosfor" metin={'YAZIYI\n*ANLAMI*\nYÖNETİR'} boyut={190} renk={R.murekkep} bas={0.15} style={YER} />
        </Yakin>
      </Sahne>
      <Sahne bas={T2} son={T3} zemin={R.murekkep}>
        <Yakin>
          <Nesne x={320} y={1040}><Kilit genislik={440} vurgu={R.kirmizi} /></Nesne>
          <HareketliYazi tur="sansur" metin={'CEVABI\n*SONRA*\nAÇAR'} boyut={190} bas={0.15} style={YER} />
        </Yakin>
      </Sahne>
      <Sahne bas={T3} son={T4} zemin={R.kagit}>
        <Yakin>
          <Nesne x={330} y={820}><KumSaati genislik={420} vurgu={R.kirmizi} /></Nesne>
          <HareketliYazi tur="degis" metin={'BİR HATA\n[HER ŞEYİ>TEK PARÇA]\nYENİLER'} boyut={170} renk={R.murekkep} bas={0.15} style={YER} />
        </Yakin>
      </Sahne>
      <Sahne bas={T4} son={T5} zemin={R.murekkep}>
        <Yakin>
          <Nesne x={240} y={960} aci={-8}><Megafon genislik={600} vurgu={R.kirmizi} /></Nesne>
          <HareketliYazi tur="fidye" metin={'KES\nYAPIŞTIR'} boyut={230} bas={0.15} style={YER} />
        </Yakin>
      </Sahne>
      <Sahne bas={T5} son={SON} zemin={R.kirmizi}>
        <HareketliYazi tur="yanki" metin="BAŞLA" boyut={250} bas={0.15} style={{...YER, top: 820}} />
      </Sahne>
      <KesikGecis an={T1} />
      <KesikGecis an={T3} />
      <KesikGecis an={T5} renkler={[R.kagit, R.murekkep]} />
      <Gren />
    </AbsoluteFill>
  </FontKapisi>
);
