import {blur} from '@remotion/effects/blur';
import {duotone} from '@remotion/effects/duotone';
import {halftone} from '@remotion/effects/halftone';
import {roughenEdges} from '@remotion/effects/roughen-edges';
import {tear} from '@remotion/effects/tear';
import React from 'react';
import {HtmlInCanvas} from 'remotion';
import {baskiAyari, kagitAyari, kagitPayi, type BaskiTuru, type KagitHali} from './baski-hesap';
import {R} from './temel';

export type {BaskiTuru} from './baski-hesap';

/** Fotoğrafın baskı görünümü. Dönen dizi <Img effects> içine verilir. tram: nokta ya da çizgi aralığı, piksel. */
export const baskiEfektleri = (tur: BaskiTuru, tram?: number) => {
  const a = baskiAyari(tur, tram);
  // Arşiv görselinin kendi ince tramı var; önce hafifçe eritilmezse iki desen birbirine girer.
  const erit = blur({radius: a.erit});
  if (tur === 'ikiton') return [erit, duotone({darkColor: R.murekkep, lightColor: '#FFFFFF', threshold: a.esik})];
  return [erit, halftone({shape: tur === 'cizgi' ? 'line' : 'circle', dotSize: a.nokta, dotSpacing: a.aralik, rotation: a.aci, dotColor: R.murekkep})];
};

/**
 * İçindeki her şeye (fotoğraf, belge, nesne) tek parça kâğıt gibi davranır: yırtılır, kenarı pürüzlenir.
 * İçerik sol üstten yerleşir; genislik ve yukseklik içeriğin kutusudur. pay: gölgenin ve kopan parçaların taşabileceği boşluk.
 * Oranları sahnede `ilerle` ile ver; 0 iken içerik olduğu gibi görünür. Pürüz kenardan `puruz` piksel yer, yazıyı o kadar içeride tut.
 */
export const Kagit: React.FC<KagitHali & {
  genislik: number;
  yukseklik: number;
  pay?: number;
  style?: React.CSSProperties;
  children: React.ReactNode;
}> = ({genislik, yukseklik, pay, style, children, ...hal}) => {
  const a = kagitAyari(hal);
  return (
    <div style={{position: 'relative', width: genislik, height: yukseklik, ...style}}>
      <HtmlInCanvas
        width={genislik}
        height={yukseklik}
        growBounds={pay ?? kagitPayi(genislik, yukseklik, hal.yirt !== undefined)}
        effects={[
          roughenEdges({...a.puruz, disabled: !a.puruz.amount}),
          tear({...a.yirt, disabled: !a.yirt.progress}),
        ]}
      >
        <div style={{position: 'relative', width: genislik, height: yukseklik}}>{children}</div>
      </HtmlInCanvas>
    </div>
  );
};
