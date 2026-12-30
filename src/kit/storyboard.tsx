import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {FontKapisi} from './bilesen';
import {Denetim} from './denetim';
import {ARSIV} from './arsiv';
import {HARITA} from './harita';
import {DerinFoto, DerinKamera, Katman, type DerinKare} from './derinlik';
import {GecisCikis, GecisGiris, GecisNesnesi, type Gecis} from './gecis';
import {HareketliYazi, type YaziTuru} from './hareketli-yazi';
import {KesikBant, NESNELER as KIT, vurguTon} from './nesne';
import {FONT, R, buyuk, olc} from './temel';

/** Çizilmiş nesneler, gerçek arşiv görselleri ve harita. */
const NESNELER = {...KIT, ...ARSIV, ...HARITA};

type RenkAdi = 'kagit' | 'murekkep' | 'komur' | 'gri' | 'vurgu' | 'vurguKoyu' | 'vurguDerin' | 'vurguUstu';
type VurguAdi = 'kirmizi' | 'sari' | 'mavi' | 'nane';

/** senaryolar/<id>.sahne.json içindeki bir sahne. Koordinatlar 1080x1920 tuval pikseli. */
export type SahneTaslagi = {
  /** Bu sahnede konuşulan sözler, senaryodaki sırayla. */
  soz: string;
  zemin: RenkAdi;
  bantlar?: {y: number; kalinlik: number; renk: RenkAdi; u?: number}[];
  /** x, y: sol üst köşe. g: genişlik. */
  nesneler?: {ad: string; x: number; y: number; g: number; aci?: number; ayna?: boolean; u?: number; ozellik?: Record<string, unknown>}[];
  /** en: yazının sığacağı genişlik. kutu: arkasına düz levha. sabit: kameradan etkilenmez.
   * gir: hareketli yazı türü (KULLANIM.md); girAn: hareketin çizilecek anı, 0..1. */
  yazilar?: {metin: string; x: number; y: number; boyut: number; renk?: RenkAdi; en?: number; genislik?: number; tur?: 'ana' | 'serif' | 'mono'; kutu?: RenkAdi; aci?: number; u?: number; sabit?: boolean; gir?: YaziTuru; girAn?: number}[];
  /** Derinlikli kameranın başı ve sonu. u alanları (uzaklık) yalnız bununla anlamlıdır. */
  kamera?: Omit<DerinKare, 't' | 'ease'>[];
  /** storyboard.py doldurur: kameranın hangi hâli çizilecek. */
  kameraAn?: number;
  /** Sonraki sahneye nesneyle geçiş (KULLANIM.md). Nesne bu sahnede kendiliğinden çizilir. */
  gecis?: Gecis;
  /** storyboard.py doldurur: önceki sahneden gelen geçiş ve geçiş karesi. */
  gelen?: Gecis;
  gecisAn?: number;
  sonraki?: SahneTaslagi;
  /** Sahnede ne hareket edecek ve sonraki sahneye nasıl geçilecek (kareye basılmaz, tabloda yazar). */
  hareket?: string;
};
export type StoryboardVeri = {id: string; vurgu: VurguAdi; sahneler: SahneTaslagi[]};

type Taslak = NonNullable<SahneTaslagi['yazilar']>[number];
const TaslakYazi: React.FC<{y: Taslak; RENK: Record<RenkAdi, string>}> = ({y, RENK}) => {
  if (y.gir) return <HareketliYazi tur={y.gir} metin={y.metin} boyut={y.boyut} sigdir={y.en ?? 850} renk={RENK[y.renk ?? 'kagit']} vurgu={RENK.vurgu} genislik={y.genislik} p={y.girAn ?? 1} style={{position: 'absolute', left: y.x, top: y.y, transform: y.aci ? `rotate(${y.aci}deg)` : undefined, transformOrigin: '0 50%'}} />;
  const tur = y.tur ?? 'ana';
  const ana = tur === 'ana';
  const gen = y.genislik ?? 92;
  const satirlar = (ana ? buyuk(y.metin) : y.metin).split('\n');
  const enGenis = ana ? Math.max(...satirlar.map((m) => olc(m, gen, 900, -0.035))) / 100 : 0;
  const bosluk = y.kutu ? 28 : 0;
  const punto = ana ? Math.min(y.boyut, ((y.en ?? 850) - 2 * bosluk) / enGenis) : y.boyut;
  return (
    <div style={{position: 'absolute', left: y.x, top: y.y, padding: y.kutu ? '10px 28px 14px' : 0, backgroundColor: y.kutu ? RENK[y.kutu] : undefined, color: RENK[y.renk ?? 'kagit'], fontFamily: FONT[tur], fontWeight: ana ? 900 : tur === 'mono' ? 500 : 400, fontStyle: tur === 'serif' ? 'italic' : undefined, fontStretch: ana ? `${gen}%` : undefined, letterSpacing: ana ? '-0.035em' : undefined, wordSpacing: ana ? '0.16em' : undefined, fontSize: punto, lineHeight: 1.05, whiteSpace: 'pre', transform: y.aci ? `rotate(${y.aci}deg)` : undefined, transformOrigin: '0 50%'}}>
      {satirlar.map((m, j) => <div key={j}>{m}</div>)}
    </div>
  );
};

const Kare: React.FC<{s: SahneTaslagi; vurguAdi: VurguAdi; ic?: boolean}> = ({s, vurguAdi, ic}) => {
  const vurgu = R[vurguAdi];
  const v = vurguTon(vurgu);
  const RENK: Record<RenkAdi, string> = {kagit: R.kagit, murekkep: R.murekkep, komur: R.komur, gri: R.gri, vurgu, vurguKoyu: v.koyu, vurguDerin: v.derin, vurguUstu: v.ustu};
  const derin = s.kamera !== undefined;
  const kat = (i: number, u: number | undefined, ic: React.ReactNode) => derin ? <Katman key={i} u={u}>{ic}</Katman> : <React.Fragment key={i}>{ic}</React.Fragment>;
  const yazilar = (s.yazilar ?? []).map((y, i) => ({y, i}));
  const icerik = (
    <>
      {s.bantlar?.map((b, i) => kat(i, b.u, <KesikBant y={b.y} kalinlik={b.kalinlik} renk={RENK[b.renk]} />))}
      {s.nesneler?.map((n, i) => {
        if (n.ad === 'DerinFoto') return <DerinFoto key={i} vurgu={vurgu} {...(n.ozellik as Pick<React.ComponentProps<typeof DerinFoto>, 'ad' | 'figurler'>)} x={n.x} y={n.y} genislik={n.g} aci={n.aci} u={n.u} />;
        const k = NESNELER[n.ad];
        return kat(i, n.u,
          <div style={{position: 'absolute', left: n.x, top: n.y, width: n.g, height: n.g / (k.oranBul?.(n.ozellik ?? {}) ?? k.oran), transform: `rotate(${n.aci ?? 0}deg) scaleX(${n.ayna ? -1 : 1})`}}>
            <k.Bilesen genislik={n.g} vurgu={vurgu} {...n.ozellik} />
          </div>,
        );
      })}
      {yazilar.filter(({y}) => !(derin && y.sabit)).map(({y, i}) => kat(i, y.u, <TaslakYazi y={y} RENK={RENK} />))}
    </>
  );
  const govde = (
    <>
      {derin ? <DerinKamera kareler={[{t: 0, ...s.kamera?.[s.kameraAn ?? 0]}]}>{icerik}</DerinKamera> : icerik}
      {derin ? yazilar.filter(({y}) => y.sabit).map(({y, i}) => <TaslakYazi key={i} y={y} RENK={RENK} />) : null}
      {s.gecis ? <GecisNesnesi /> : null}
    </>
  );
  // Taşınan nesne yeni sahnede kalır.
  const gelmis = s.gelen?.tur === 'tasi' ? <GecisGiris gecis={{vurgu, ...s.gelen}} p={1} zemin={RENK[s.zemin]}>{govde}</GecisGiris> : govde;
  const icinde = s.gecis ? <GecisCikis gecis={{vurgu, ...s.gecis}} p={s.gecisAn ?? 0}>{gelmis}</GecisCikis> : gelmis;
  return (
    <AbsoluteFill style={{backgroundColor: ic ? undefined : RENK[s.zemin], overflow: 'hidden'}}>
      {icinde}
      {s.gecis && s.sonraki ? <GecisGiris gecis={{vurgu, ...s.gecis}} p={s.gecisAn} zemin={RENK[s.sonraki.zemin]}><Kare s={s.sonraki} vurguAdi={vurguAdi} ic /></GecisGiris> : null}
    </AbsoluteFill>
  );
};

/** Her kare bir sahnenin durağan hâlidir (kare 0 = 1. sahne). */
export const Storyboard: React.FC<{veri: StoryboardVeri; denetle?: boolean}> = ({veri, denetle}) => {
  const s = veri.sahneler[Math.min(useCurrentFrame(), veri.sahneler.length - 1)];
  return <><FontKapisi><Kare s={s} vurguAdi={veri.vurgu} /></FontKapisi><Denetim acik={denetle === true} /></>;
};

export const BOS_STORYBOARD: StoryboardVeri = {id: 'ornek', vurgu: 'kirmizi', sahneler: [{soz: '', zemin: 'kagit'}]};

const KATALOG_ADLARI = Object.keys(NESNELER).filter((a) => NESNELER[a].ornekler.length > 0);
const VURGULAR = [R.kirmizi, R.mavi, R.sari, R.nane];
/** Kare başına bir nesne: üstte örnekleri, altta mürekkep zeminde küçük hâli, yarım ve sıfır hareketi. */
export const Katalog: React.FC = () => {
  const adlar = KATALOG_ADLARI;
  const ad = adlar[Math.min(useCurrentFrame(), adlar.length - 1)];
  const {Bilesen, oran: sabit, oranBul, ornekler} = NESNELER[ad];
  const oran = oranBul?.(ornekler[0]) ?? sabit;
  const sutun = ornekler.length <= 1 ? 1 : ornekler.length <= 4 ? 2 : 3;
  const satir = Math.ceil(ornekler.length / sutun);
  const g = Math.min(960 / sutun - 40, (640 / satir - 30) * oran);
  const kg = Math.min(220, 290 * oran);
  return (
    <FontKapisi>
      <AbsoluteFill style={{backgroundColor: R.kagit}}>
        <div style={{position: 'absolute', left: 30, top: 14, fontFamily: FONT.ana, fontWeight: 900, fontSize: 48, color: R.murekkep}}>{ad}</div>
        <div style={{position: 'absolute', left: 40, top: 86, width: 1000, height: 660, display: 'grid', gridTemplateColumns: `repeat(${sutun}, 1fr)`, placeItems: 'center'}}>
          {ornekler.map((o, i) => <Bilesen key={i} genislik={g} vurgu={VURGULAR[i % 4]} t={1.3} {...o} />)}
        </div>
        <div style={{position: 'absolute', left: 0, top: 760, width: 1080, height: 320, backgroundColor: R.murekkep, display: 'flex', alignItems: 'center', justifyContent: 'space-evenly'}}>
          {[0, 0.5, 1].map((p, i) => <Bilesen key={i} genislik={kg} vurgu={VURGULAR[(i + 1) % 4]} t={p} {...ornekler[0]} p={p} />)}
        </div>
      </AbsoluteFill>
    </FontKapisi>
  );
};
export const KATALOG_SAYISI = () => KATALOG_ADLARI.length;
