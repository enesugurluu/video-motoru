import React from 'react';
import {Audio, Composition, staticFile} from 'remotion';
import {Altyazi, type AltyaziVeri} from './kit/altyazi';
import {Denetim} from './kit/denetim';
import {BOS_STORYBOARD, KATALOG_SAYISI, Katalog, Storyboard} from './kit/storyboard';
import {Zaman, type Esitleme} from './kit/zaman';
type Modul = {Video?: React.FC; Gorseller?: React.FC};
declare const require: {context: (dizin: string, alt: boolean, desen: RegExp) => {keys: () => string[]; (yol: string): unknown}};
// src/videolar/<id>/ klasörü eklenince video kendiliğinden görünür. marka/ isteğe bağlıdır (logo, banner).
const kod = require.context('.', true, /^\.\/(videolar\/[^/]+\/Video|marka\/Gorsel)\.tsx$/);
const veri = require.context('./videolar', true, /^\.\/[^/]+\/(esitleme|altyazi)\.json$/);
const oku = <T,>(yol: string): T | null => (veri.keys().includes(yol) ? (veri(yol) as T) : null);

const VIDEOLAR = kod.keys().flatMap((yol) => {
  const id = yol.match(/videolar\/([^/]+)\//)?.[1];
  const es = id ? oku<Esitleme>(`./${id}/esitleme.json`) : null;
  const Video = (kod(yol) as Modul).Video;
  return id && es && Video ? [{id, es, Video, al: oku<AltyaziVeri>(`./${id}/altyazi.json`)}] : [];
});
const GORSELLER = kod.keys().flatMap((yol) => (kod(yol) as Modul).Gorseller ?? []);
const FPS = 30;

export const RemotionRoot: React.FC = () => (
  <>
    {GORSELLER.map((Gorseller, i) => <Gorseller key={i} />)}
    <Composition id="katalog" component={Katalog} width={1080} height={1080} fps={1} durationInFrames={KATALOG_SAYISI()} />
    <Composition id="storyboard" component={Storyboard} width={1080} height={1920} fps={1} durationInFrames={1} defaultProps={{veri: BOS_STORYBOARD}} calculateMetadata={({props}) => ({durationInFrames: props.veri.sahneler.length})} />
    {VIDEOLAR.map(({id, Video, es, al}) => {
      const Tam: React.FC<{sesli: boolean; denetle?: boolean}> = ({sesli, denetle}) => (
        <>
          <Zaman capa={es.capa}><Video /></Zaman>
          {al ? <Altyazi veri={al} /> : null}
          {sesli ? <Audio src={staticFile(`ses/miks/${id}.wav`)} /> : null}
          <Denetim acik={denetle === true} />
        </>
      );
      return <Composition key={id} id={id} component={Tam} width={1080} height={1920} fps={FPS} durationInFrames={Math.round(es.sureSn * FPS)} defaultProps={{sesli: true}} />;
    })}
  </>
);
