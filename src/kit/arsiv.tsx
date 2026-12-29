import React, {useId} from 'react';
import {Img, staticFile} from 'remotion';
import KAYIT from '../../public/arsiv/arsiv.json';
import {baskiEfektleri, type BaskiTuru} from './baski';
import {TON, vurguTon, type NesneKaydi, type NesneOrtak} from './nesne/ortak';
import {E, FONT, KESIK_ACI, R, ilerle, karis, rast} from './temel';

/** araclar/arsiv.py'nin yazdığı kayıt. Görsel yalnız buradan, adıyla kullanılır. */
export type ArsivKaydi = {
  dosya: string; tur: 'foto' | 'belge'; en: number; boy: number;
  baslik: string; yazar: string; tarih: string; lisans: string; lisansUrl: string;
  kaynak: string; atif: boolean; kunye: string; sha256: string;
};
const kayitlar = KAYIT as Record<string, ArsivKaydi>;
const kayitBul = (ad: string): ArsivKaydi => {
  const k = kayitlar[ad];
  if (!k) throw new Error(`Arşivde "${ad}" yok. Önce: araclar/arsiv.py al ya da ekle`);
  return k;
};

/** Görselin gösterilecek bölümü, 0..1: [x, y, en, boy]. */
export type Odak = [number, number, number, number];
const TAM: Odak = [0, 0, 1, 1];
export const oranBul = (ad: string, o: Odak) => {
  const k = kayitBul(ad);
  return (k.en * o[2]) / (k.boy * o[3]);
};

/** Gri görseli odağa kırpar; çarpma karışımıyla açık yerleri kâğıt, koyu yerleri mürekkep yapar. baski verilmezse görsel olduğu gibi kalır. */
export const Baski: React.FC<{ad: string; odak: Odak; g: number; h: number; zemin: string; yakin?: number; baski?: BaskiTuru; tram?: number}> = ({ad, odak: [x, y, w, b], g, h, zemin, yakin = 1, baski, tram}) => (
  <div style={{position: 'absolute', inset: 0, backgroundColor: zemin, isolation: 'isolate', overflow: 'hidden'}}>
    <div style={{position: 'absolute', inset: 0, transform: `scale(${yakin})`, mixBlendMode: 'multiply'}}>
      <Img src={staticFile(kayitBul(ad).dosya)} {...(baski ? {width: Math.round(g / w), height: Math.round(h / b), effects: baskiEfektleri(baski, tram)} : {})} style={{position: 'absolute', width: g / w, height: h / b, left: (-x * g) / w, top: (-y * h) / b, maxWidth: 'none'}} />
    </div>
  </div>
);

/** Fotoğrafın açık yerlerinin rengi. İki tonlu baskıda vurgu tam renktir. */
export const fotoZemin = (ton: 'kagit' | 'vurgu', vurgu: string, baski?: BaskiTuru) => (ton !== 'vurgu' ? TON.kagitAcik : baski === 'ikiton' ? vurgu : vurguTon(vurgu).acik);

/** Makasla kesilmiş, hafif düzensiz dörtgen (yüzde). Aynı ad hep aynı kesiği verir. */
const makas = (ad: string) => {
  const s = [...ad].reduce((a, c) => a * 31 + c.charCodeAt(0), 7) % 9973;
  const r = (i: number) => rast(s + i) * 1.6;
  return `polygon(${r(1)}% ${r(2)}%, ${50 + r(3)}% ${r(4) * 0.4}%, ${100 - r(5)}% ${r(6)}%, ${100 - r(7) * 0.4}% ${50 + r(8)}%, ${100 - r(9)}% ${100 - r(10)}%, ${48 + r(11)}% ${100 - r(12) * 0.4}%, ${r(13)}% ${100 - r(14)}%, ${r(15) * 0.4}% ${52 + r(16)}%)`;
};

/** Atıf isteyen ya da temsilî görselin altındaki küçük satır. Kaynağın tamı açıklamaya `arsiv.py kunye` ile girer. */
export const Kunye: React.FC<{ad: string; g: number; temsili?: boolean; renk?: string; zorla?: boolean; bantli?: boolean}> = ({ad, g, temsili, renk = R.kagit, zorla, bantli}) => {
  const k = kayitBul(ad);
  const metin = [temsili ? 'Temsilî' : '', k.atif || zorla ? `${k.yazar}, ${/public domain/i.test(k.lisans) ? 'kamu malı' : k.lisans}` : ''].filter(Boolean).join(' · ');
  if (!metin) return null;
  // Bilerek küçük: denetçinin punto uyarısından muaf. Sağ alttaki bandın altına girmez.
  return <div data-denetim="muaf" style={{position: 'absolute', left: 4, top: 'calc(100% + 26px)', width: bantli ? g - 130 : g, fontFamily: FONT.mono, fontWeight: 500, fontSize: 26, lineHeight: 1.25, color: renk}}>{metin}</div>;
};

const Bant: React.FC<{x: string; y: string; aci: number}> = ({x, y, aci}) => (
  <div style={{position: 'absolute', left: x, top: y, width: 150, height: 46, marginLeft: -75, marginTop: -23, backgroundColor: TON.kagitKoyu, opacity: 0.86, transform: `rotate(${aci}deg)`, clipPath: 'polygon(0 0,4% 50%,0 100%,100% 100%,96% 50%,100% 0)'}} />
);

type ArsivOrtak = NesneOrtak & {
  /** arsiv.json içindeki ad */
  ad: string;
  odak?: Odak;
  /** Görsel olayın kendisine ait değilse true: ekranda "Temsilî" yazar. */
  temsili?: boolean;
  kunyeRenk?: string;
  /** Lisans istemese de künyeyi göster. */
  kunye?: boolean;
};

/** Fotoğrafın kâğıt kenarı, piksel. */
export const FOTO_PAY = 16;

/** Kesilip yapıştırılmış arşiv fotoğrafı. p: iki yarının birleşmesi, t: çok yavaş yaklaşma. */
export const ArsivFoto: React.FC<ArsivOrtak & {
  /** Fotoğraftan nesneyi ayıran makas yolu: [x, y] 0..1 noktaları. Verilirse arkaya vurgu levhası gelir. */
  kesim?: [number, number][];
  /** Açık yerlerin rengi. */
  ton?: 'kagit' | 'vurgu';
  bant?: boolean;
  /** Baskı görünümü: gazete noktası, gravür çizgisi ya da iki tonlu afiş. */
  baski?: BaskiTuru;
  /** Nokta ya da çizgi aralığı, piksel (6..40). */
  tram?: number;
}> = ({ad, genislik = 700, vurgu = R.kirmizi, p = 1, t = 0, style, odak = TAM, kesim, ton = 'kagit', bant = true, baski, tram, temsili, kunyeRenk, kunye}) => {
  const g = genislik;
  const h = g / oranBul(ad, odak);
  const zemin = fotoZemin(ton, vurgu, baski);
  const yakin = 1 + Math.min(0.08, t * 0.012);
  const kesikYol = kesim ? `polygon(${kesim.map(([x, y]) => `${x * 100}% ${y * 100}%`).join(',')})` : makas(ad);
  const pay = kesim ? 0 : FOTO_PAY;
  const q = Math.min(1, Math.max(0, p));
  const kay = (1 - q) * g * 0.9;
  const dy = Math.tan((KESIK_ACI * Math.PI) / 180) * kay;

  const govde = (
    <>
      {kesim ? (
        // Kesilmiş nesne: kontur, aynı biçimin sekiz yöne kaydırılmış kâğıt kopyası
        <>
          <div style={{position: 'absolute', left: '8%', top: '22%', width: '84%', height: '70%', backgroundColor: vurgu, clipPath: 'polygon(0 14%,100% 0,100% 86%,0 100%)'}} />
          {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => <div key={i} style={{position: 'absolute', inset: 0, backgroundColor: TON.kagitAcik, clipPath: kesikYol, transform: `translate(${Math.cos((i * Math.PI) / 4) * 10}px,${Math.sin((i * Math.PI) / 4) * 10}px)`}} />)}
        </>
      ) : (
        <>
          <div style={{position: 'absolute', inset: 0, backgroundColor: R.murekkep, clipPath: kesikYol, transform: 'translate(16px,18px)'}} />
          <div style={{position: 'absolute', inset: 0, backgroundColor: TON.kagitAcik, clipPath: kesikYol}} />
        </>
      )}
      <div style={{position: 'absolute', inset: pay, clipPath: kesim ? kesikYol : undefined, overflow: 'hidden'}}>
        <Baski ad={ad} odak={odak} g={g - 2 * pay} h={h - 2 * pay} zemin={zemin} yakin={yakin} baski={baski} tram={tram} />
      </div>
    </>
  );
  return (
    <div style={{position: 'relative', width: g, height: h, ...style}}>
      {q >= 0.999 ? govde : (
        <>
          <div style={{position: 'absolute', inset: 0, opacity: Math.min(1, q * 5), clipPath: 'polygon(-60% -60%,160% -60%,160% 40%,-60% 86%)', transform: `translate(${kay}px,${dy}px)`}}>{govde}</div>
          <div style={{position: 'absolute', inset: 0, opacity: Math.min(1, q * 5), clipPath: 'polygon(-60% 86%,160% 40%,160% 160%,-60% 160%)', transform: `translate(${-kay}px,${-dy}px)`}}>{govde}</div>
        </>
      )}
      {bant && !kesim && q >= 0.999 ? <><Bant x="7%" y="2%" aci={-38} /><Bant x="93%" y="98%" aci={-38} /></> : null}
      {q >= 0.999 ? <Kunye ad={ad} g={g} bantli={bant && !kesim} temsili={temsili} renk={kunyeRenk} zorla={kunye} /> : null}
    </div>
  );
};

/** Belgede işaretlenecek yer; x, y, w, h gösterilen bölümün 0..1 oranı. */
export type Isaret = {x: number; y: number; w: number; h: number; tur?: 'fosfor' | 'cerceve' | 'alti' | 'karart'};

/** Taranmış gerçek belge. p: işaretler sırayla çizilir (0..1); p'yi `E.dogrusal` ile sabit hızda ver, yoksa yaklaşma göz açıp kapayana dek biter. Giriş hareketi sahnede Kesik ile verilir. */
export const ArsivBelge: React.FC<ArsivOrtak & {
  isaretler?: Isaret[];
  /** Verilirse belge bu bölgeye doğru yaklaşır (p ile): [x, y, en, boy] 0..1. */
  yaklas?: Odak;
}> = ({ad, genislik = 760, vurgu = R.sari, p = 1, style, odak = TAM, isaretler = [], yaklas, temsili, kunyeRenk, kunye}) => {
  const id = useId();
  const g = genislik;
  const h = g / oranBul(ad, odak);
  // Yaklaşma ilk %45'te biter, işaretler ondan sonra gelir: önce göz oraya varsın.
  const yk = yaklas ? ilerle(p, 0, 0.45, E.ikisi) : 0;
  const [yx, yy, yw, yb] = yaklas ?? TAM;
  const z = karis(1, Math.min(1 / yw, 1 / yb), yk);
  const sol = Math.min(0, Math.max(g - g * z, g / 2 - (yx + yw / 2) * g * z));
  const ust = Math.min(0, Math.max(h - h * z, h / 2 - (yy + yb / 2) * h * z));
  const bas = yaklas ? 0.45 : 0;
  const adim = (1 - bas) / Math.max(1, isaretler.length);
  return (
    <div style={{position: 'relative', width: g, height: h, ...style}}>
      <div style={{position: 'absolute', inset: 0, backgroundColor: R.murekkep, clipPath: makas(ad), transform: 'translate(18px,20px)'}} />
      <div style={{position: 'absolute', inset: 0, clipPath: makas(ad), overflow: 'hidden'}}>
        <div style={{position: 'absolute', left: 0, top: 0, width: g, height: h, transformOrigin: '0 0', transform: `translate(${karis(0, sol, yk)}px,${karis(0, ust, yk)}px) scale(${z})`}}>
          <Baski ad={ad} odak={odak} g={g} h={h} zemin={TON.kagitAcik} />
          <svg width={g} height={h} viewBox={`0 0 ${g} ${h}`} style={{position: 'absolute', inset: 0, mixBlendMode: 'multiply'}}>
            {isaretler.map((s, i) => {
              if (s.tur && s.tur !== 'fosfor') return null;
              const q = ilerle(p, bas + i * adim, adim * 0.9);
              const [x, y, w, b] = [s.x * g, s.y * h, s.w * g, s.h * h];
              return (
                <g key={i} clipPath={`url(#${id}-${i})`}>
                  <clipPath id={`${id}-${i}`}><rect x={x - 12} y={y - 12} width={(w + 24) * q} height={b + 24} /></clipPath>
                  <polygon points={`${x - 8},${y + 3} ${x + w + 6},${y - 4} ${x + w + 9},${y + b - 2} ${x - 5},${y + b + 5}`} fill={vurgu} />
                </g>
              );
            })}
          </svg>
          <svg width={g} height={h} viewBox={`0 0 ${g} ${h}`} style={{position: 'absolute', inset: 0}}>
            {isaretler.map((s, i) => {
              if (!s.tur || s.tur === 'fosfor') return null;
              const q = ilerle(p, bas + i * adim, adim * 0.9);
              const [x, y, w, b] = [s.x * g, s.y * h, s.w * g, s.h * h];
              if (s.tur === 'karart') return <rect key={i} x={x} y={y} width={w * q} height={b} fill={R.murekkep} />;
              const yol = s.tur === 'alti'
                ? `M ${x} ${y + b + 6 / z} L ${x + w} ${y + b + 2 / z}`
                : `M ${x - 8 / z} ${y - 6 / z} L ${x + w + 8 / z} ${y - 10 / z} L ${x + w + 11 / z} ${y + b + 8 / z} L ${x - 10 / z} ${y + b + 10 / z} Z`;
              return <path key={i} d={yol} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - q} fill="none" stroke={vurgu} strokeWidth={9 / z} strokeLinejoin="miter" visibility={q > 0 ? 'visible' : 'hidden'} />;
            })}
          </svg>
        </div>
      </div>
      <Kunye ad={ad} g={g} temsili={temsili} renk={kunyeRenk} zorla={kunye} />
    </div>
  );
};

const ilk = (tur: 'foto' | 'belge') => Object.keys(kayitlar).find((a) => kayitlar[a].tur === tur);
const oran = (o: Record<string, unknown>) => oranBul(o.ad as string, (o.odak as Odak | undefined) ?? TAM);
const ORTAK_OZELLIK = {
  ad: 'arsiv.json içindeki ad', odak: 'gösterilecek bölüm [x, y, en, boy] 0..1',
  temsili: 'görsel olaya ait değilse true', kunyeRenk: 'künye rengi', kunye: 'künyeyi hep göster',
};
/** Storyboard ve katalog kaydı. Arşiv boşken katalogda görünmezler. */
export const ARSIV: Record<string, NesneKaydi> = {
  ArsivFoto: {
    Bilesen: ArsivFoto, oran: 0.8, oranBul: oran, aciklama: 'Kesilip yapıştırılmış gerçek arşiv fotoğrafı',
    ozellikler: {...ORTAK_OZELLIK, kesim: 'nesneyi ayıran makas yolu [[x, y], ...] 0..1', ton: "'kagit' | 'vurgu'", bant: 'köşe bantları', baski: "'nokta' | 'cizgi' | 'ikiton'", tram: 'nokta ya da çizgi aralığı, piksel 6..40'},
    ornekler: ilk('foto') ? [{ad: ilk('foto')}, {ad: ilk('foto'), ton: 'vurgu', bant: false}, {ad: ilk('foto'), baski: 'nokta'}, {ad: ilk('foto'), baski: 'ikiton', ton: 'vurgu'}] : [],
  },
  ArsivBelge: {
    Bilesen: ArsivBelge, oran: 0.8, oranBul: oran, aciklama: 'Üstü işaretlenebilen gerçek belge',
    ozellikler: {...ORTAK_OZELLIK, isaretler: "[{x, y, w, h, tur: 'fosfor' | 'cerceve' | 'alti' | 'karart'}] 0..1", yaklas: 'yaklaşılacak bölge [x, y, en, boy] 0..1'},
    ornekler: ilk('belge') ? [{ad: ilk('belge')}] : [],
  },
};
