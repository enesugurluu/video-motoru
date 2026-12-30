import React from 'react';
import {Audio, Composition, staticFile} from 'remotion';
import {KancaBaglami, type Kanca} from './kit/bilesen';
import {Altyazi, type AltyaziVeri} from './kit/altyazi';
import {Denetim} from './kit/denetim';
import {BOS_STORYBOARD, KATALOG_SAYISI, Katalog, Storyboard} from './kit/storyboard';
import {Zaman, type Esitleme} from './kit/zaman';
type Modul = {Video?: React.FC; Gorseller?: React.FC; KANCALAR?: Record<string, Kanca>};
declare const require: {context: (dizin: string, alt: boolean, desen: RegExp) => {keys: () => string[]; (yol: string): unknown}};
// src/videolar/<id>/ klasörü eklenince video kendiliğinden görünür. marka/ isteğe bağlıdır (logo, banner).
const kod = require.context('.', true, /^\.\/(videolar\/[^/]+\/Video|marka\/Gorsel)\.tsx$/);
const veri = require.context('./videolar', true, /^\.\/[^/]+\/(esitleme|altyazi)\.json$/);
// İsteğe bağlı kancalar.tsx: her kanca <id>--<kanca> adıyla ayrı bir kompozisyon olur (parca.py kanca).
const kancaKod = require.context('./videolar', true, /^\.\/[^/]+\/kancalar\.tsx$/);
const oku = <T,>(yol: string): T | null => (veri.keys().includes(yol) ? (veri(yol) as T) : null);

const VIDEOLAR = kod.keys().flatMap((yol) => {
  const id = yol.match(/videolar\/([^/]+)\//)?.[1];
  const es = id ? oku<Esitleme>(`./${id}/esitleme.json`) : null;
  const Video = (kod(yol) as Modul).Video;
  if (!id || !es || !Video) return [];
  const kancaYolu = `./${id}/kancalar.tsx`;
  const kancalar = kancaKod.keys().includes(kancaYolu) ? (kancaKod(kancaYolu) as Modul).KANCALAR ?? {} : {};
  const ortak = {ses: id, es, Video, al: oku<AltyaziVeri>(`./${id}/altyazi.json`)};
  return [{...ortak, id, kanca: null as Kanca | null}, ...Object.entries(kancalar).map(([k, kanca]) => ({...ortak, id: `${id}--${k}`, kanca}))];
});
const GORSELLER = kod.keys().flatMap((yol) => (kod(yol) as Modul).Gorseller ?? []);
const FPS = 30;

export const RemotionRoot: React.FC = () => (
  <>
    {GORSELLER.map((Gorseller, i) => <Gorseller key={i} />)}
    <Composition id="katalog" component={Katalog} width={1080} height={1080} fps={1} durationInFrames={KATALOG_SAYISI()} />
    <Composition id="storyboard" component={Storyboard} width={1080} height={1920} fps={1} durationInFrames={1} defaultProps={{veri: BOS_STORYBOARD}} calculateMetadata={({props}) => ({durationInFrames: props.veri.sahneler.length})} />
    {VIDEOLAR.map(({id, ses, Video, es, al, kanca}) => {
      const Tam: React.FC<{sesli: boolean; denetle?: boolean}> = ({sesli, denetle}) => (
        <>
          <KancaBaglami.Provider value={kanca}><Zaman capa={es.capa}><Video /></Zaman></KancaBaglami.Provider>
          {al ? <Altyazi veri={al} /> : null}
          {sesli ? <Audio src={staticFile(`ses/miks/${ses}.wav`)} /> : null}
          <Denetim acik={denetle === true} />
        </>
      );
      return <Composition key={id} id={id} component={Tam} width={1080} height={1920} fps={FPS} durationInFrames={Math.round(es.sureSn * FPS)} defaultProps={{sesli: true}} />;
    })}
  </>
);
