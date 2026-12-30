import React from 'react';
import {Yazi} from './bilesen';
import {R, useSn} from './temel';

const GIRISLER = ['carp', 'maske', 'genisle'] as const;

/** Aynı anda tek sözcük gösterir, genişliğe sığdırır, giriş hareketini sırayla değiştirir. */
export const TekKelime: React.FC<{
  kelimeler: [string, number][];
  son: number;
  renk?: string;
  vurgu?: string;
  sigdir?: number;
  style?: React.CSSProperties;
}> = ({kelimeler, son, renk = R.kagit, vurgu = R.kirmizi, sigdir = 850, style}) => {
  const t = useSn();
  if (kelimeler.length === 0 || t < kelimeler[0][1] - 1e-6 || t >= son - 1e-6) return null;

  let i = 0;
  while (i < kelimeler.length - 1 && t >= kelimeler[i + 1][1] - 1e-6) i++;
  const [ham, bas] = kelimeler[i];
  const bitis = i < kelimeler.length - 1 ? kelimeler[i + 1][1] : son;
  const sure = Math.max(0.01, Math.min(0.28, (bitis - bas) * 0.6));
  const vurgulu = ham.length >= 3 && ham.startsWith('*') && ham.endsWith('*');
  const metin = vurgulu ? ham.slice(1, -1) : ham;

  return (
    <div style={{width: sigdir, ...style}}>
      <Yazi
        key={i}
        metin={metin}
        boyut={420}
        sigdir={sigdir}
        renk={vurgulu ? vurgu : renk}
        genislik={92}
        hiza="center"
        gir={GIRISLER[i % 3]}
        bas={bas}
        sure={sure}
      />
    </div>
  );
};
