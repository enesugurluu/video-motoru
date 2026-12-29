import React from 'react';
import {vurguTon} from './nesne/ortak';
import {E, FONT, R, buyuk, ilerle, karis, olc, rast, useSn} from './temel';
import {duzMetin, harfler, parcala, sirali, type Parca} from './yazi-hesap';

export type YaziTuru = 'daktilo' | 'fosfor' | 'sansur' | 'degis' | 'fidye' | 'yanki';

type Props = {
  tur: YaziTuru;
  /** \n satır böler. fosfor ve sansur: *sözcük*. degis: [eski>yeni]. */
  metin: string;
  boyut?: number;
  /** Yazının sığacağı genişlik, piksel. */
  sigdir?: number;
  renk?: string;
  vurgu?: string;
  genislik?: number;
  satir?: number;
  /** Başlangıç, sahne saniyesi. */
  bas?: number;
  sure?: number;
  /** Verilirse saat yerine bu kullanılır (0..1). */
  p?: number;
  /** Büyük harfe çevirme. daktilo zaten çevirmez. */
  ham?: boolean;
  style?: React.CSSProperties;
};

const SURE: Record<YaziTuru, number> = {daktilo: 1.2, fosfor: 0.9, sansur: 1.6, degis: 1.3, fidye: 0.8, yanki: 0.6};
const ARALIK = -0.035;
const sinir = (x: number) => Math.min(1, Math.max(0, x));
const dilim = (p: number, a: number, b: number, ease = E.cikis) => ease(sinir((p - a) / (b - a)));

const UST = /[İÖÜĞÂÎÛ]/;
const KUYRUK = /[ÇŞçşgğjpyq]/;

/**
 * Bandın üst ve alt payı, em (satır yüksekliği `satir` olan kutuya göre).
 * İ, Ö, Ü, Ğ noktası ve Ç, Ş kuyruğu bandın dışında kalırsa zemin renginde kaybolur ya da sansürden sızar.
 */
const bantPay = (metin: string, satir: number) => {
  const fark = (satir - 1.08) / 2;
  return {top: `${fark + (UST.test(metin) ? -0.15 : 0.06)}em`, bottom: `${fark + (KUYRUK.test(metin) ? -0.1 : 0.08)}em`};
};

/** Alttan maskeyle yükselen parça. */
const Yuksel: React.FC<{q: number; children: React.ReactNode}> = ({q, children}) => (
  <span style={{display: 'inline-block', clipPath: q >= 1 ? undefined : 'inset(-14% -5% -6% -5%)'}}>
    <span style={{display: 'inline-block', transform: q >= 1 ? undefined : `translateY(${(1 - q) * 118}%)`}}>{children}</span>
  </span>
);

const Daktilo: React.FC<{satirlar: string[]; p: number; t: number; vurgu: string; sabit: boolean}> = ({satirlar, p, t, vurgu, sabit}) => {
  const toplam = satirlar.reduce((a, s) => a + harfler(s).length, 0);
  const yazilan = Math.floor(p * toplam + 1e-6);
  const imlecAcik = p < 1 || sabit || Math.floor(t * 2.5) % 2 === 0;
  let once = 0;
  return (
    <>
      {satirlar.map((s, i) => {
        const h = harfler(s);
        const n = Math.min(h.length, Math.max(0, yazilan - once));
        const buSatir = yazilan >= once && (yazilan < once + h.length || i === satirlar.length - 1);
        once += h.length;
        return (
          <div key={i}>
            {h.slice(0, n).join('')}
            {buSatir ? <span style={{display: 'inline-block', width: '0.55em', height: '0.95em', marginLeft: '0.08em', marginRight: '-0.63em', verticalAlign: '-0.14em', backgroundColor: vurgu, opacity: imlecAcik ? 1 : 0}} /> : null}
            {/* Yer tutar: satır yüksekliği yazarken değişmesin. */}
            {n === 0 ? '\u200b' : null}
          </div>
        );
      })}
    </>
  );
};

const Isaretli: React.FC<{metin: string; q: number; vurgu: string; satir: number}> = ({metin, q, vurgu, satir}) => {
  // Bant yazıdan 0.1em solda başlar, 0.08em sağda biter: renk sınırı bandın ucuyla aynı yerde ilerler.
  const kay = q * 0.18 - 0.1;
  return (
  <span style={{position: 'relative', display: 'inline-block'}}>
    <span style={{position: 'absolute', left: '-0.1em', right: '-0.08em', ...bantPay(metin, satir), visibility: q > 0 ? undefined : 'hidden', backgroundColor: vurgu, clipPath: `polygon(0 7%,${q * 100}% 0,${q * (100 - 1.5 * q ** 6)}% 94%,0.8% 100%)`}} />
    <span data-denetim={q > 0.5 ? 'muaf' : undefined} style={{position: 'relative', clipPath: `inset(-20% -10% -20% calc(${q >= 1 ? 120 : q * 100}% + ${q > 0 ? kay : -0.1}em))`}}>{metin}</span>
    <span data-denetim={q > 0.5 ? undefined : 'muaf'} style={{position: 'absolute', left: 0, top: 0, color: vurguTon(vurgu).ustu, clipPath: `inset(-20% calc(${q >= 1 ? -10 : (1 - q) * 100}% - ${kay}em) -20% -10%)`}}>{metin}</span>
  </span>
  );
};

/** Bant yazının rengindedir: her zeminde görünür. */
const Sansurlu: React.FC<{metin: string; p: number; renk: string; satir: number}> = ({metin, p, renk, satir}) => {
  const kapan = dilim(p, 0, 0.22);
  const ac = dilim(p, 0.68, 1, E.ikisi);
  return (
    <span style={{position: 'relative', display: 'inline-block'}}>
      <span style={{clipPath: ac >= 1 ? undefined : `inset(-10% ${(1 - ac) * 104 - 4}% -10% -10%)`}}>{metin}</span>
      {ac < 1 ? <span style={{position: 'absolute', left: '-0.06em', right: '-0.04em', ...bantPay(metin, satir), backgroundColor: renk, clipPath: `inset(0 ${(1 - kapan) * 100}% 0 ${ac * 100}%)`}} /> : null}
    </span>
  );
};

const Degisen: React.FC<{eski: string; yeni: string; p: number; vurgu: string}> = ({eski, yeni, p, vurgu}) => {
  const ciz = dilim(p, 0.3, 0.5);
  const dus = dilim(p, 0.58, 0.8, E.giris);
  const gel = dilim(p, 0.68, 0.95, E.geri);
  return (
    <span style={{display: 'inline-grid', justifyItems: 'start'}}>
      <span style={{gridArea: '1 / 1', position: 'relative', visibility: dus >= 1 ? 'hidden' : undefined, opacity: 1 - dus, transformOrigin: '0 100%', transform: `translateY(${dus * 90}%) rotate(${dus * 9}deg)`}}>
        {eski}
        <span style={{position: 'absolute', left: '-0.08em', right: '-0.08em', top: '46%', height: '0.13em', backgroundColor: vurgu, transform: 'rotate(-3deg)', clipPath: `inset(0 ${(1 - ciz) * 100}% 0 0)`}} />
      </span>
      <span style={{gridArea: '1 / 1', visibility: p < 0.68 ? 'hidden' : undefined, color: vurgu, transformOrigin: '20% 60%', transform: gel === 1 ? undefined : `scale(${karis(1.9, 1, gel)}) rotate(${(1 - gel) * -5}deg)`, opacity: sinir((p - 0.68) / 0.06)}}>{yeni}</span>
    </span>
  );
};

const KESIM = [
  'polygon(3% 5%,97% 0,100% 94%,0 100%)', 'polygon(0 0,96% 6%,100% 100%,5% 95%)',
  'polygon(4% 0,100% 3%,95% 100%,0 96%)', 'polygon(0 6%,100% 0,97% 96%,3% 100%)',
];
/** Parça genişliği, em. */
const fidyeEn = (h: string) => (h === ' ' ? 0.34 : olc(h, 92, 900, 0) / 100 + 0.24);
const Fidye: React.FC<{satir: string; sira: number; toplam: number; p: number; vurgu: string}> = ({satir, sira, toplam, p, vurgu}) => {
  const v = vurguTon(vurgu);
  const TAKIM = [
    {zemin: R.kagit, yazi: R.murekkep, font: FONT.ana}, {zemin: R.murekkep, yazi: R.kagit, font: FONT.ana},
    {zemin: vurgu, yazi: v.ustu, font: FONT.ana}, {zemin: '#DFD8CB', yazi: R.murekkep, font: FONT.serif},
  ];
  return (
    <>
      {harfler(satir).map((h, j) => {
        if (h === ' ') return <span key={j} style={{display: 'inline-block', width: '0.34em'}} />;
        const s = sira + j;
        // Yan yana iki parça aynı takımdan olmasın diye sıra atlayarak ilerler.
        const k = TAKIM[(s * 2 + Math.floor(rast(s + 5) * 2)) % 4];
        const q = E.geri(sirali(p, s, toplam, 0.7));
        // Noktalı ve kuyruklu harfler parçanın içinde kalsın.
        const [ek, kucult] = h === 'ğ' ? [-0.04, 0.78] : UST.test(h) ? [0.07, 0.86] : KUYRUK.test(h) || h === 'Q' ? [-0.07, 0.86] : [0, 1];
        const kesim = KESIM[Math.floor(rast(s + 31) * 4)];
        return (
          <span key={j} style={{position: 'relative', display: 'inline-block', width: `${fidyeEn(h)}em`, height: '1.16em', marginRight: '0.02em', textAlign: 'center', lineHeight: '1.16em', opacity: sirali(p, s, toplam, 0.7) > 0 ? 1 : 0, transform: `translateY(${(rast(s + 17) - 0.5) * 0.14}em) rotate(${(rast(s + 3) - 0.5) * 13}deg) scale(${karis(1.7, 1, q)})`}}>
            <span style={{position: 'absolute', inset: '-0.035em', backgroundColor: k.zemin === R.murekkep ? R.kagit : R.murekkep, clipPath: kesim}} />
            <span style={{position: 'absolute', inset: 0, backgroundColor: k.zemin, clipPath: kesim}} />
            <span style={{position: 'relative', top: `${ek}em`, color: k.yazi, fontFamily: k.font, fontWeight: k.font === FONT.serif ? 400 : 900, fontStyle: k.font === FONT.serif ? 'italic' : undefined, fontSize: `${(k.font === FONT.serif ? 1.06 : 0.94) * kucult}em`, letterSpacing: 0}}>{h}</span>
          </span>
        );
      })}
    </>
  );
};

const Yanki: React.FC<{metin: string; p: number; renk: string}> = ({metin, p, renk}) => {
  // Noktalı ve kuyruklu harflerde kopyalar birbirine girmesin.
  const adim = 0.8 + (UST.test(metin) ? 0.15 : 0) + (KUYRUK.test(metin) ? 0.18 : 0);
  return (
  <span style={{position: 'relative', display: 'inline-block'}}>
    {[3, 2, 1].flatMap((i) => [-1, 1].map((yon) => {
      const q = dilim(p, 0.25 + i * 0.06, 0.8 + i * 0.06);
      return <span key={`${i}${yon}`} data-denetim="muaf" style={{position: 'absolute', left: 0, top: 0, color: 'transparent', WebkitTextStroke: `4px ${renk}`, opacity: q > 0 ? 0.85 - i * 0.2 : 0, transform: `translateY(${yon * i * q * adim}em)`}}>{metin}</span>;
    }))}
    <span style={{position: 'relative', display: 'inline-block', transform: `scale(${karis(1.2, 1, dilim(p, 0, 0.35))})`, opacity: sinir(p / 0.12)}}>{metin}</span>
  </span>
  );
};

/** Anlama göre hareket eden yazı. Hangi türün ne zaman kullanılacağı: KULLANIM.md */
export const HareketliYazi: React.FC<Props> = ({tur, metin, boyut = 150, sigdir = 850, renk = R.kagit, vurgu = R.kirmizi, genislik = 92, satir: satirVer, bas = 0, sure = SURE[tur], p: sabit, ham, style}) => {
  const t = useSn();
  const p = sabit ?? ilerle(t, bas, sure, E.dogrusal);
  const gizli = sabit === undefined && t < bas - 1e-6;
  const mono = tur === 'daktilo';
  const satirlar = (ham || mono ? metin : buyuk(metin)).split('\n');
  // Bant, üst satırdaki Ç ve Ş kuyruğuna değmesin.
  const satir = satirVer ?? (tur !== 'fosfor' && tur !== 'sansur' ? 1.08 : satirlar.some((s) => KUYRUK.test(s)) ? 1.3 : 1.2);
  const en = (s: string) => olc(s, genislik, 900, ARALIK) / 100;
  const satirEn = (s: string) => {
    if (mono) return (harfler(s).length + 1) * 0.6;
    if (tur === 'fidye') return harfler(s).reduce((a, h) => a + fidyeEn(h) + 0.02, 0);
    return en(duzMetin(s, en));
  };
  // Bütün satırlar aynı boyda: hareket okunurken satırlar arasında boy oyunu dikkat dağıtır.
  const fs = Math.min(boyut, sigdir / Math.max(0.01, ...satirlar.map(satirEn)));
  const toplam = satirlar.reduce((a, s) => a + harfler(s).length, 0);
  let sira = 0;
  const parca = (x: Parca, j: number, gir: number) => {
    if (tur === 'fosfor' && x.isaret) return <Yuksel key={j} q={gir}><Isaretli metin={x.metin} q={dilim(p, 0.45, 1, E.ikisi)} vurgu={vurgu} satir={satir} /></Yuksel>;
    if (tur === 'sansur' && x.isaret) return <Sansurlu key={j} metin={x.metin} p={p} renk={renk} satir={satir} />;
    if (tur === 'degis' && x.yeni !== undefined) return <Yuksel key={j} q={gir}><Degisen eski={x.metin} yeni={x.yeni} p={p} vurgu={vurgu} /></Yuksel>;
    return <Yuksel key={j} q={gir}>{x.metin}</Yuksel>;
  };
  return (
    <div style={{visibility: gizli ? 'hidden' : undefined, color: renk, fontFamily: mono ? FONT.mono : FONT.ana, fontWeight: mono ? 500 : 900, fontStretch: mono ? undefined : `${genislik}%`, letterSpacing: mono ? 0 : `${ARALIK}em`, wordSpacing: mono ? undefined : '0.16em', whiteSpace: 'pre', fontSize: fs, lineHeight: tur === 'fidye' ? 1.34 : mono ? 1.35 : satir, ...style}}>
      {mono ? <Daktilo satirlar={satirlar} p={p} t={t} vurgu={vurgu} sabit={sabit !== undefined} /> : satirlar.map((s, i) => {
        const once = sira;
        sira += harfler(s).length;
        const gir = dilim(p, i * 0.05, 0.28 + i * 0.05);
        return (
          <div key={i}>
            {tur === 'fidye' ? <Fidye satir={s} sira={once} toplam={toplam} p={p} vurgu={vurgu} />
              : tur === 'yanki' ? <Yanki metin={s} p={p} renk={renk} />
                : parcala(s).map((x, j) => parca(x, j, gir))}
          </div>
        );
      })}
    </div>
  );
};
