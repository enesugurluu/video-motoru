import React, {createContext, useContext, useEffect, useState} from 'react';
import {AbsoluteFill, Img, Sequence, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {AnSarmal} from './an';
import {BOY, E, EN, FONT, KESIK_ACI, R, buyuk, ilerle, karis, olc, rast, useSn} from './temel';

/** Fontlar gelmeden hiçbir şey çizilmez; ölçümler bu yüzden güvenilirdir. */
export const FontKapisi: React.FC<{children: React.ReactNode}> = ({children}) => {
  const [hazir, setHazir] = useState(false);
  const [kulp] = useState(() => delayRender('fontlar'));
  useEffect(() => {
    const d = 'AĞŞİıÜÖÇ₺0123';
    Promise.all([
      document.fonts.load('900 40px "Archivo Variable"', d),
      document.fonts.load('500 40px "Archivo Variable"', d),
      document.fonts.load('italic 400 40px "Instrument Serif"', d),
      document.fonts.load('500 40px "JetBrains Mono"', d),
    ]).then(() => { setHazir(true); continueRender(kulp); });
  }, [kulp]);
  return hazir ? <>{children}</> : null;
};

/** Kanca denemesi: videonun ilk sahnesinin yerine geçen açılış (src/videolar/<ad>/kancalar.tsx). */
export type Kanca = {
  Icerik: React.FC;
  zemin?: string;
  /** Saniye. Verilirse açılış bu kadar sürer, sonra asıl ilk sahne kaldığı yerden görünür. */
  sure?: number;
};
export const KancaBaglami = createContext<Kanca | null>(null);
const IlkSahne: React.FC<{kanca: Kanca; bas: number; son: number; zemin?: string; children: React.ReactNode}> = ({kanca, bas, son, zemin, children}) => {
  const acik = useSn() < (kanca.sure ?? Infinity) - 1e-6;
  const renk = acik ? kanca.zemin ?? zemin : zemin;
  return (
    <AbsoluteFill style={{backgroundColor: renk, overflow: 'hidden'}}>
      <AnSarmal bas={bas} son={son} zemin={renk}>{acik ? <kanca.Icerik /> : children}</AnSarmal>
    </AbsoluteFill>
  );
};

/** Saniye cinsinden sahne. İçeride useSn() sahnenin başından sayar. */
export const Sahne: React.FC<{bas: number; son: number; zemin?: string; children: React.ReactNode}> = ({bas, son, zemin, children}) => {
  const {fps} = useVideoConfig();
  const kanca = useContext(KancaBaglami);
  const a = Math.round(bas * fps);
  const b = Math.round(son * fps);
  // Zaman katmanı kesirli kare verebilir: bitişi Sequence yerine burada kesiyoruz ki arada boş kare kalmasın.
  if (useCurrentFrame() >= b) return null;
  return (
    <Sequence from={a} durationInFrames={b - a + 1} layout="none">
      {kanca && a === 0 ? (
        <IlkSahne kanca={kanca} bas={bas} son={son} zemin={zemin}>{children}</IlkSahne>
      ) : (
        <AbsoluteFill style={{backgroundColor: zemin, overflow: 'hidden'}}>
          <AnSarmal bas={bas} son={son} zemin={zemin}>{children}</AnSarmal>
        </AbsoluteFill>
      )}
    </Sequence>
  );
};

/** Marka imzası: içerik eğik bir çizgiden ikiye kesilir, yarılar kayarak birleşir (p 0→1). */
export const Kesik: React.FC<{p: number; mesafe?: number; children: React.ReactNode; style?: React.CSSProperties; egim?: number}> = ({p, mesafe = 420, children, style, egim = 14}) => {
  if (p >= 0.9995) return <div style={style}>{children}</div>;
  const d = (1 - p) * mesafe;
  const dy = Math.tan((KESIK_ACI * Math.PI) / 180) * d;
  const o = Math.min(1, p * 5);
  const y1 = 50 + egim;
  const y2 = 50 - egim;
  return (
    <div style={{position: 'relative', ...style}}>
      <div style={{clipPath: `polygon(-60% -80%,160% -80%,160% ${y2}%,-60% ${y1}%)`, transform: `translate(${d}px,${dy}px)`, opacity: o}}>{children}</div>
      <div style={{position: 'absolute', inset: 0, clipPath: `polygon(-60% ${y1}%,160% ${y2}%,160% 180%,-60% 180%)`, transform: `translate(${-d}px,${-dy}px)`, opacity: o}}>{children}</div>
    </div>
  );
};

type YaziProps = {
  /** \n ile satır böl. Otomatik Türkçe büyük harfe çevrilir (ham: true değilse). */
  metin: string;
  boyut?: number;
  /** Bu genişliğe (px) sığacak şekilde küçülür; doldur: true ise büyür de. */
  sigdir?: number;
  doldur?: boolean;
  renk?: string;
  genislik?: number;
  agirlik?: number;
  aralik?: number;
  satir?: number;
  hiza?: 'left' | 'center' | 'right';
  gir?: 'kesik' | 'maske' | 'genisle' | 'harf' | 'carp' | 'yok';
  /** Giriş ve çıkış anları, sahne saniyesi. */
  bas?: number;
  cik?: number;
  sure?: number;
  ham?: boolean;
  style?: React.CSSProperties;
};

/** Ana hareketli yazı. Her satır ayrı ölçülür, 0.06 sn arayla girer. */
export const Yazi: React.FC<YaziProps> = ({metin, boyut = 180, sigdir = 850, doldur, renk = R.kagit, genislik = 100, agirlik = 900, aralik = -0.035, satir = 1.05, hiza = 'left', gir = 'kesik', bas = 0, cik, sure = 0.5, ham, style}) => {
  const t = useSn();
  const cp = cik === undefined ? 0 : ilerle(t, cik, 0.22, E.giris);
  const gizli = t < bas - 1e-6 || cp >= 1;
  return (
    <div style={{visibility: gizli ? 'hidden' : undefined, textAlign: hiza, color: renk, fontFamily: FONT.ana, fontWeight: agirlik, fontStretch: `${genislik}%`, letterSpacing: `${aralik}em`, wordSpacing: '0.16em', whiteSpace: 'pre', fontVariantNumeric: 'tabular-nums', ...style}}>
      {(ham ? metin : buyuk(metin)).split('\n').map((s, i) => {
        const w = olc(s, genislik, agirlik, aralik) / 100;
        const fs = doldur ? sigdir / w : Math.min(boyut, sigdir / w);
        const p = gir === 'yok' ? 1 : ilerle(t, bas + i * 0.06, sure, gir === 'carp' ? E.geri : E.cikis);
        const kutu: React.CSSProperties = {fontSize: fs, lineHeight: satir, display: 'block'};
        const cikis: React.CSSProperties = cp > 0 ? {transform: `translateX(${(i % 2 ? 1 : -1) * cp * 500}px)`, opacity: 1 - cp} : {};
        let ic: React.ReactNode = s;
        if (gir === 'kesik') ic = <Kesik p={p} mesafe={fs * 1.6}>{s}</Kesik>;
        if (gir === 'maske') ic = <span style={{display: 'inline-block', clipPath: 'inset(-14% -5% -6% -5%)'}}><span style={{display: 'inline-block', transform: `translateY(${(1 - p) * 118}%) rotate(${(1 - p) * 5}deg)`, transformOrigin: '0 100%'}}>{s}</span></span>;
        if (gir === 'genisle') ic = <span style={{display: 'inline-block', fontStretch: `${karis(62, genislik, p)}%`, transform: `scaleY(${karis(1.5, 1, p)})`, transformOrigin: '50% 100%', opacity: Math.min(1, p * 4)}}>{s}</span>;
        if (gir === 'carp') ic = <span style={{display: 'inline-block', transform: `scale(${karis(2.6, 1, p)})`, opacity: Math.min(1, p * 3), transformOrigin: hiza === 'left' ? '0 50%' : '50% 50%'}}>{s}</span>;
        if (gir === 'harf') ic = [...s].map((h, j) => {
          const q = ilerle(t, bas + i * 0.06 + j * 0.022, sure, E.cikis);
          return <span key={j} style={{display: 'inline-block', whiteSpace: 'pre', clipPath: 'inset(-14% -4% -6% -4%)'}}><span style={{display: 'inline-block', transform: `translateY(${(1 - q) * (j % 2 ? -118 : 118)}%)`}}>{h}</span></span>;
        });
        return <div key={i} style={{...kutu, ...cikis}}>{ic}</div>;
      })}
    </div>
  );
};

/** Dönen rakamlı sayaç. deger ondalıklı olabilir; Türkçe biçimlenir (23.698.655,93). */
export const Sayac: React.FC<{deger: number; ondalik?: number; boyut: number; renk?: string; genislik?: number; on?: string; arka?: string; sigdir?: number; style?: React.CSSProperties}> = ({deger, ondalik = 0, boyut, renk = R.kagit, genislik = 88, on = '', arka = '', sigdir = 880, style}) => {
  const v = Math.max(0, deger) * 10 ** ondalik;
  const tam = Math.floor(v + 1e-6);
  const metin = new Intl.NumberFormat('tr-TR', {minimumFractionDigits: ondalik, maximumFractionDigits: ondalik}).format(tam / 10 ** ondalik);
  const w = olc(on + metin.replace(/\d/g, '0') + arka, genislik, 900, -0.03) / 100;
  const fs = Math.min(boyut, sigdir / w);
  let basamak = metin.replace(/\D/g, '').length;
  const hucre: React.CSSProperties = {display: 'inline-block', height: '1em', overflow: 'hidden', verticalAlign: 'top'};
  return (
    <div style={{fontFamily: FONT.ana, fontWeight: 900, fontStretch: `${genislik}%`, letterSpacing: '-0.03em', fontVariantNumeric: 'tabular-nums', fontSize: fs, lineHeight: 1, color: renk, whiteSpace: 'pre', ...style}}>
      {on}
      {[...metin].map((c, i) => {
        if (!/\d/.test(c)) return <span key={`a${i}`}>{c}</span>;
        basamak -= 1;
        const kat = 10 ** basamak;
        const ham = v / kat;
        const kesir = basamak === 0 ? v - tam : Math.max(0, ((ham % 1) - (1 - 1 / kat)) * kat);
        const konum = (Math.floor(ham + 1e-9) % 10) + Math.min(1, kesir);
        return (
          <span key={`d${metin.length - i}`} style={hucre}>
            <span style={{display: 'block', transform: `translateY(${-konum}em)`}}>
              {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 0].map((n, j) => <span key={j} style={{display: 'block', height: '1em'}}>{n}</span>)}
            </span>
          </span>
        );
      })}
      {arka}
    </div>
  );
};

/** Eğik kesikli renk levhaları ekranı süpürür. `an` anında ekran tamamen kapalıdır: sahne değişimini oraya koy. */
export const KesikGecis: React.FC<{an: number; renkler?: string[]; sure?: number; yon?: 1 | -1}> = ({an, renkler = [R.kirmizi, R.kagit], sure = 0.62, yon = 1}) => {
  const t = useSn();
  const n = renkler.length;
  if (t < an - sure / 2 - 0.1 || t > an + sure / 2 + 0.1) return null;
  const e = Math.tan((-KESIK_ACI * Math.PI) / 180) * EN;
  return (
    <AbsoluteFill style={{transform: yon < 0 ? 'scaleX(-1)' : undefined}}>
      {renkler.map((c, i) => {
        const g = ilerle(t, an - sure / 2 + i * 0.045, sure / 2 - (n - 1) * 0.045, E.ikisi);
        const s = ilerle(t, an + 0.01 + (n - 1 - i) * 0.045, sure / 2, E.ikisi);
        const ust = karis(BOY + e, -e, g);
        const alt = karis(BOY + e, -e, s);
        return <div key={i} style={{position: 'absolute', inset: 0, backgroundColor: c, clipPath: `polygon(0 ${ust}px,100% ${ust - e}px,100% ${alt - e}px,0 ${alt}px)`}} />;
      })}
    </AbsoluteFill>
  );
};

export type KameraKare = {t: number; x?: number; y?: number; z?: number; r?: number};
/** Dünya koordinatında kamera: (x,y) ekran ortasına gelir, z yakınlık, r derece. Kareler arası yumuşak geçer. */
export const Kamera: React.FC<{kareler: KameraKare[]; ease?: (x: number) => number; vuruslar?: number[]; guc?: number; children: React.ReactNode}> = ({kareler, ease = E.ikisi, vuruslar = [], guc = 14, children}) => {
  const t = useSn();
  const d = (k: KameraKare) => ({x: k.x ?? EN / 2, y: k.y ?? BOY / 2, z: k.z ?? 1, r: k.r ?? 0});
  let i = 0;
  while (i < kareler.length - 1 && t >= kareler[i + 1].t) i++;
  const a = kareler[i];
  const b = kareler[Math.min(i + 1, kareler.length - 1)];
  const p = b.t > a.t ? ease(Math.min(1, Math.max(0, (t - a.t) / (b.t - a.t)))) : 0;
  const A = d(a);
  const B = d(b);
  const s = sarsinti(t, vuruslar, guc);
  const z = A.z * (B.z / A.z) ** p;
  return (
    <AbsoluteFill style={{transformOrigin: '0 0', transform: `translate(${EN / 2 + s.x}px,${BOY / 2 + s.y}px) rotate(${karis(A.r, B.r, p) + s.r}deg) scale(${z}) translate(${-karis(A.x, B.x, p)}px,${-karis(A.y, B.y, p)}px)`}}>{children}</AbsoluteFill>
  );
};

/** Vuruş anlarında sönümlenen sarsıntı. */
export const sarsinti = (t: number, vuruslar: number[], guc = 14) => {
  let x = 0, y = 0, r = 0;
  for (const v of vuruslar) {
    const d = t - v;
    if (d < 0 || d > 0.4) continue;
    const g = guc * Math.exp(-d * 13);
    x += g * Math.sin(d * 95 + v * 7);
    y += g * Math.cos(d * 80 + v * 3);
    r += g * 0.03 * Math.sin(d * 70);
  }
  return {x, y, r};
};

/** Çok hafif film greni; tek hazır PNG kaydırılır (ucuz). En üste koy. */
export const Gren: React.FC<{guc?: number}> = ({guc = 0.09}) => {
  const k = Math.floor(useCurrentFrame() / 2);
  return (
    <AbsoluteFill style={{overflow: 'hidden', opacity: guc, mixBlendMode: 'overlay', pointerEvents: 'none'}}>
      <div style={{position: 'absolute', inset: -512, backgroundImage: `url(${staticFile('doku/gren.png')})`, transform: `translate(${Math.floor(rast(k) * 512)}px,${Math.floor(rast(k + 99) * 512)}px)`}} />
    </AbsoluteFill>
  );
};

/** Küçük bilgi etiketi (mono). */
export const Etiket: React.FC<{children: string; renk?: string; bas?: number; style?: React.CSSProperties}> = ({children, renk = R.gri, bas = 0, style}) => {
  const p = ilerle(useSn(), bas, 0.4);
  return <div style={{fontFamily: FONT.mono, fontWeight: 500, fontSize: 28, letterSpacing: '0.02em', color: renk, whiteSpace: 'pre', clipPath: `inset(-10% ${(1 - p) * 100}% -10% 0)`, ...style}}>{children}</div>;
};

/** İnce, zarif vurgu cümlesi (italik serif). Ana yazıyla karşıtlık için. */
export const Serif: React.FC<{children: string; boyut?: number; renk?: string; bas?: number; cik?: number; style?: React.CSSProperties}> = ({children, boyut = 84, renk = R.kagit, bas = 0, cik, style}) => {
  const t = useSn();
  const gizli = t < bas - 1e-6;
  const c = cik === undefined ? 0 : ilerle(t, cik, 0.2, E.giris);
  return (
    <div style={{visibility: gizli ? 'hidden' : undefined, fontFamily: FONT.serif, fontStyle: 'italic', fontSize: boyut, lineHeight: 1.08, letterSpacing: '-0.01em', color: renk, whiteSpace: 'pre-line', opacity: 1 - c, ...style}}>
      {children.split(/( |\n)/).map((k, i) => {
        if (k === '\n' || k === ' ' || k === '') return k;
        const p = ilerle(t, bas + (i / 2) * 0.055, 0.5);
        return <span key={i} style={{display: 'inline-block', whiteSpace: 'pre', transform: `translateY(${(1 - p) * 34}px)`, opacity: p}}>{k}</span>;
      })}
    </div>
  );
};

export {Img};
