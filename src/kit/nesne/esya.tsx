import React, {useId} from 'react';
import {E, FONT, R, ilerle, karis, rast} from '../temel';
import {KONTUR, TON, Tuval, vurguTon} from './ortak';
import type {NesneKaydi, NesneOrtak} from './ortak';

const sinir = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);

/** Kutu içine sığan SVG metin: uzunsa fontu küçültür ve taşmayı textLength ile önler. */
const SigYazi: React.FC<{
  metin: string;
  x: number;
  y: number;
  maxW: number;
  maxFont: number;
  minFont?: number;
  fill: string;
  agirlik?: number;
  hiza?: 'start' | 'middle' | 'end';
  font?: string;
}> = ({
  metin,
  x,
  y,
  maxW,
  maxFont,
  minFont = 14,
  fill,
  agirlik = 900,
  hiza = 'middle',
  font = FONT.ana,
}) => {
  if (!metin) return null;
  const tahmini = metin.length * maxFont * 0.78;
  const boyut =
    tahmini > maxW ? Math.max(minFont, Math.floor((maxW / tahmini) * maxFont)) : maxFont;
  const sigistir = metin.length * boyut * 0.76 > maxW;
  return (
    <text
      x={x}
      y={y}
      textAnchor={hiza}
      dominantBaseline="central"
      fill={fill}
      fontFamily={font}
      fontWeight={agirlik}
      fontSize={boyut}
      textLength={sigistir ? maxW : undefined}
      lengthAdjust={sigistir ? 'spacingAndGlyphs' : undefined}
    >
      {metin}
    </text>
  );
};

// ---------------------------------------------------------------------------
// 1. Banknot
// ---------------------------------------------------------------------------
export type BanknotProps = NesneOrtak & {deger: string; birim?: string};

/** Düz kesme kâğıt banknot: köşe rozetleri, eğik bantlar ve orta madalyon. */
export const Banknot: React.FC<BanknotProps> = ({
  genislik = 360,
  vurgu = R.kirmizi,
  deger,
  birim,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const etiket = birim ? `${deger} ${birim}` : deger;
  const dis = '30,14 416,14 434,32 434,216 416,234 30,234 12,216 12,32';
  return (
    <Tuval g={genislik} vb={[460, 260]} style={style}>
      <polygon points={dis} fill={R.murekkep} transform="translate(14 14)" />
      <polygon points={dis} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
      <rect x={28} y={30} width={390} height={188} fill="none" stroke={R.murekkep} strokeWidth={6} />
      {/* Sol ve sağ geometrik yan bantlar + eğik kesikler */}
      <rect x={32} y={34} width={66} height={180} fill={vt.koyu} />
      <rect x={348} y={34} width={66} height={180} fill={vt.koyu} />
      <polygon points="32,96 98,82 98,110 32,124" fill={R.kagit} />
      <polygon points="32,140 98,126 98,154 32,168" fill={vt.derin} />
      <polygon points="348,108 414,94 414,122 348,136" fill={vt.derin} />
      <polygon points="348,152 414,138 414,166 348,180" fill={R.kagit} />
      {/* Üst/alt geometrik süs şeritleri */}
      <rect x={112} y={34} width={222} height={14} fill={vt.derin} />
      <rect x={112} y={200} width={222} height={14} fill={vt.derin} />
      {/* Köşe indeks rozetleri */}
      <rect x={40} y={42} width={44} height={32} fill={R.murekkep} />
      <circle cx={62} cy={58} r={8} fill={R.kagit} />
      <rect x={362} y={174} width={44} height={32} fill={R.murekkep} />
      <circle cx={384} cy={190} r={8} fill={R.kagit} />
      {/* Orta madalyon */}
      <polygon
        points="154,60 292,60 320,124 292,188 154,188 126,124"
        fill={vt.derin}
        transform="translate(7 8)"
      />
      <polygon
        points="154,60 292,60 320,124 292,188 154,188 126,124"
        fill={R.kagit}
        stroke={R.murekkep}
        strokeWidth={7}
      />
      <SigYazi metin={etiket} x={223} y={125} maxW={144} maxFont={56} minFont={18} fill={R.murekkep} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 2. ParaDestesi
// ---------------------------------------------------------------------------
export type ParaDestesiProps = NesneOrtak & {deger?: string};

/** Bantlı para destesi. p: destenin yükselmesi (0..1). */
export const ParaDestesi: React.FC<ParaDestesiProps> = ({
  genislik = 360,
  vurgu = R.kirmizi,
  p = 1,
  deger,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const katAdet = 5;
  const adimY = karis(4, 21, k);
  const adimX = karis(1, 5, k);
  const tabanY = 128;
  const ustY = tabanY - (katAdet - 1) * adimY;
  const ustX = 36 - (katAdet - 1) * adimX;
  const bantYuk = (katAdet - 1) * adimY + 186;

  return (
    <Tuval g={genislik} vb={[460, 340]} style={style}>
      {/* Sert taban gölgesi */}
      <rect x={52} y={tabanY + 16} width={384} height={186} fill={R.murekkep} />
      {/* Alttan üste katmanlar */}
      {Array.from({length: katAdet}, (_, i) => {
        const y = tabanY - i * adimY;
        const x = 36 - i * adimX;
        const son = i === katAdet - 1;
        const dolgu = son ? R.kagit : i % 2 === 0 ? TON.kagitGolge : TON.kagitKoyu;
        return (
          <g key={i}>
            <rect
              x={x}
              y={y}
              width={384}
              height={186}
              fill={dolgu}
              stroke={R.murekkep}
              strokeWidth={KONTUR}
            />
          </g>
        );
      })}
      {/* Üst banknot detayları */}
      <rect x={ustX + 20} y={ustY + 20} width={344} height={146} fill="none" stroke={R.murekkep} strokeWidth={6} />
      <circle cx={ustX + 74} cy={ustY + 93} r={28} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
      <circle cx={ustX + 310} cy={ustY + 93} r={28} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
      {/* Orta kuşak bandı */}
      <polygon
        points={`${ustX + 144},${ustY - 4} ${ustX + 240},${ustY - 4} ${ustX + 240},${ustY + 186} ${36 + 240},${tabanY + 186} ${36 + 144},${tabanY + 186} ${ustX + 144},${ustY + 186}`}
        fill={vt.koyu}
        stroke={R.murekkep}
        strokeWidth={KONTUR}
        strokeLinejoin="miter"
      />
      <rect
        x={ustX + 144}
        y={ustY - 4}
        width={96}
        height={Math.min(194, bantYuk)}
        fill={vurgu}
        stroke={R.murekkep}
        strokeWidth={KONTUR}
      />
      {deger ? (
        <SigYazi metin={deger} x={ustX + 192} y={ustY + 93} maxW={76} maxFont={46} minFont={16} fill={vt.ustu} />
      ) : (
        <g>
          <rect x={ustX + 164} y={ustY + 78} width={56} height={10} fill={vt.ustu} />
          <rect x={ustX + 172} y={ustY + 100} width={40} height={10} fill={vt.ustu} />
        </g>
      )}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 3. MadeniPara
// ---------------------------------------------------------------------------
export type MadeniParaProps = NesneOrtak & {isaret?: string};

/** Kalın tırtıklı madeni para. p: dönerek yüzünü çevirme (0..1). */
export const MadeniPara: React.FC<MadeniParaProps> = ({
  genislik = 240,
  vurgu = R.sari,
  p = 1,
  isaret,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const rad = (1 - k) * Math.PI;
  const cos = Math.cos(rad);
  const sx = Math.max(0.08, Math.abs(cos));
  const onYuz = cos >= 0;
  const kenarKalinlik = Math.sin(rad) * 28;
  const cx = 146;
  const cy = 144;
  const r = 114;

  return (
    <Tuval g={genislik} vb={[300, 300]} style={style}>
      {/* Sert gölge */}
      <ellipse cx={cx + 12} cy={cy + 14} rx={r * sx + kenarKalinlik * 0.4} ry={r} fill={R.murekkep} />
      {/* Dönüş sırasında görünen tırtıklı kenar */}
      {kenarKalinlik > 2 && (
        <g>
          <rect
            x={cx - kenarKalinlik / 2}
            y={cy - r}
            width={kenarKalinlik + r * sx * 0.6}
            height={r * 2}
            rx={8}
            fill={vt.koyu}
            stroke={R.murekkep}
            strokeWidth={KONTUR}
          />
          {[-76, -38, 0, 38, 76].map((dy) => (
            <line
              key={dy}
              x1={cx - kenarKalinlik / 2 + 2}
              y1={cy + dy}
              x2={cx + kenarKalinlik / 2 + r * sx * 0.5}
              y2={cy + dy}
              stroke={R.murekkep}
              strokeWidth={5}
            />
          ))}
        </g>
      )}
      {/* Para yüzü */}
      <g transform={`translate(${cx} ${cy}) scale(${sx.toFixed(3)} 1)`}>
        <circle cx={0} cy={0} r={r} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
        <circle cx={0} cy={0} r={r - 18} fill={vt.acik} stroke={R.murekkep} strokeWidth={6} />
        <circle cx={0} cy={0} r={r - 28} fill={vurgu} />
        {/* Düz kâğıt parlama kaması */}
        <polygon points="-58,-80 -22,-86 -72,82 -90,62" fill={vt.acik} />
        {/* Çevre tırtık noktaları */}
        {Array.from({length: 12}, (_, i) => {
          const a = (i * 30 * Math.PI) / 180;
          return (
            <circle
              key={i}
              cx={Math.cos(a) * (r - 10)}
              cy={Math.sin(a) * (r - 10)}
              r={3.5}
              fill={R.murekkep}
            />
          );
        })}
        {onYuz ? (
          isaret ? (
            <SigYazi metin={isaret} x={0} y={2} maxW={132} maxFont={86} minFont={24} fill={vt.ustu} />
          ) : (
            <g>
              <polygon points="0,-54 16,-16 56,-12 24,14 34,54 0,32 -34,54 -24,14 -56,-12 -16,-16" fill={vt.ustu} />
            </g>
          )
        ) : (
          <g>
            <rect x={-48} y={-36} width={96} height={18} fill={vt.ustu} />
            <rect x={-64} y={-8} width={128} height={18} fill={vt.ustu} />
            <rect x={-48} y={20} width={96} height={18} fill={vt.ustu} />
          </g>
        )}
      </g>
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 4. FiyatEtiketi
// ---------------------------------------------------------------------------
export type FiyatEtiketiProps = NesneOrtak & {metin: string};

/** İpli karton fiyat etiketi. */
export const FiyatEtiketi: React.FC<FiyatEtiketiProps> = ({
  genislik = 340,
  vurgu = R.kirmizi,
  metin,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const govde = '136,34 398,34 398,216 136,216 84,125';
  return (
    <Tuval g={genislik} vb={[420, 250]} style={style}>
      {/* İp (koyu zeminde görünmesi için kâğıt ince dış hat) */}
      <path
        d="M 118 125 C 74 125 66 74 36 74 C 16 74 16 154 44 154 C 72 154 78 128 118 125"
        fill="none"
        stroke={R.kagit}
        strokeWidth={14}
        strokeLinecap="round"
      />
      <path
        d="M 118 125 C 74 125 66 74 36 74 C 16 74 16 154 44 154 C 72 154 78 128 118 125"
        fill="none"
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinecap="round"
      />
      {/* Sert gölge */}
      <polygon points={govde} fill={R.murekkep} transform="translate(12 14)" />
      {/* Karton gövde */}
      <polygon points={govde} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
      {/* Sağ vurgu şeridi ve alt ton */}
      <rect x={356} y={38} width={38} height={174} fill={vurgu} />
      <rect x={378} y={38} width={16} height={174} fill={vt.koyu} />
      <polygon points="136,184 356,184 356,212 136,212 118,184" fill={TON.kagitKoyu} />
      {/* İç çerçeve */}
      <rect x={156} y={56} width={184} height={138} fill="none" stroke={R.murekkep} strokeWidth={5} strokeDasharray="12 8" />
      {/* Delik halkası */}
      <circle cx={124} cy={125} r={19} fill={vurgu} stroke={R.murekkep} strokeWidth={6} />
      <circle cx={124} cy={125} r={8} fill={R.murekkep} />
      <SigYazi metin={metin} x={248} y={125} maxW={136} maxFont={46} minFont={16} fill={R.murekkep} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 5. Bilet
// ---------------------------------------------------------------------------
export type BiletProps = NesneOrtak & {metin?: string};

/** Çentikli bilet. p: sağ koçanın kopması (0..1). */
export const Bilet: React.FC<BiletProps> = ({
  genislik = 360,
  vurgu = R.kirmizi,
  p = 1,
  metin,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const kx = karis(0, 30, k);
  const ky = karis(0, 14, k);
  const kr = karis(0, 10, k);
  const anaYol = 'M 14 22 H 316 V 202 H 14 V 142 A 28 28 0 0 0 14 82 Z';
  const kocanYol = 'M 316 22 H 422 V 82 A 28 28 0 0 0 422 142 V 202 H 316 Z';

  return (
    <Tuval g={genislik} vb={[480, 250]} style={style}>
      {/* Ana gövde */}
      <path d={anaYol} fill={R.murekkep} transform="translate(12 14)" />
      <path d={anaYol} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
      <rect x={48} y={40} width={246} height={144} fill="none" stroke={R.murekkep} strokeWidth={5} />
      <polygon points="48,40 104,40 48,86" fill={vurgu} />
      <rect x={48} y={168} width={246} height={16} fill={TON.kagitKoyu} />
      {metin ? (
        <SigYazi metin={metin} x={174} y={110} maxW={214} maxFont={58} minFont={18} fill={R.murekkep} />
      ) : (
        <g>
          <polygon points="172,72 184,96 210,100 190,118 195,144 172,130 149,144 154,118 134,100 160,96" fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
        </g>
      )}
      {/* Kopan sağ koçan */}
      <g transform={`translate(${kx.toFixed(1)} ${ky.toFixed(1)}) rotate(${kr.toFixed(1)} 320 112)`}>
        <path d={kocanYol} fill={R.murekkep} transform="translate(10 12)" />
        <path d={kocanYol} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
        <rect x={316} y={26} width={16} height={172} fill={vt.koyu} />
        <line x1={316} y1={28} x2={316} y2={196} stroke={R.murekkep} strokeWidth={5} strokeDasharray="10 9" />
        <rect x={346} y={64} width={44} height={14} fill={vt.ustu} />
        <rect x={346} y={96} width={32} height={14} fill={vt.ustu} />
        <rect x={346} y={128} width={44} height={14} fill={vt.ustu} />
      </g>
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 6. Bina
// ---------------------------------------------------------------------------
export type BinaTuru = 'banka' | 'hastane' | 'fabrika' | 'ev' | 'okul' | 'mahkeme';
export type BinaProps = NesneOrtak & {tur: BinaTuru};

/** Tabelasız ilk bakışta tanınan 6 bina türü. */
export const Bina: React.FC<BinaProps> = ({
  genislik = 340,
  vurgu = R.kirmizi,
  tur,
  style,
}) => {
  const vt = vurguTon(vurgu);

  return (
    <Tuval g={genislik} vb={[420, 380]} style={style}>
      {/* Zemin çizgisi */}
      <rect x={20} y={346} width={380} height={14} fill={R.kagit} />
      <rect x={24} y={349} width={372} height={8} fill={R.murekkep} />

      {tur === 'banka' && (
        <g>
          {/* Sert gölge */}
          <rect x={60} y={136} width={316} height={214} fill={R.murekkep} />
          <polygon points="40,136 222,42 404,136" fill={R.murekkep} />
          {/* Ana bina arka duvarı */}
          <rect x={54} y={126} width={304} height={186} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={KONTUR} />
          {/* Karanlık giriş kapısı */}
          <path d="M 176 312 V 214 A 30 30 0 0 1 236 214 V 312 Z" fill={R.komur} stroke={R.murekkep} strokeWidth={7} />
          {/* 4 klasik sütun */}
          {[80, 146, 240, 306].map((x) => (
            <g key={x}>
              <rect x={x} y={140} width={28} height={164} fill={R.kagit} stroke={R.murekkep} strokeWidth={7} />
              <rect x={x + 16} y={144} width={9} height={156} fill={TON.kagitKoyu} />
              <rect x={x - 6} y={134} width={40} height={14} fill={R.kagit} stroke={R.murekkep} strokeWidth={6} />
              <rect x={x - 6} y={294} width={40} height={14} fill={R.kagit} stroke={R.murekkep} strokeWidth={6} />
            </g>
          ))}
          {/* Üçgen alınlık ve friz */}
          <rect x={38} y={114} width={336} height={24} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} />
          <polygon points="28,118 206,28 384,118" fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
          <polygon points="88,104 206,48 324,104" fill={vt.koyu} stroke={R.murekkep} strokeWidth={6} />
          <circle cx={206} cy={84} r={14} fill={R.kagit} stroke={R.murekkep} strokeWidth={5} />
          {/* 3 basamak */}
          <rect x={44} y={306} width={324} height={16} fill={R.kagit} stroke={R.murekkep} strokeWidth={7} />
          <rect x={32} y={320} width={348} height={16} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} />
          <rect x={22} y={334} width={368} height={16} fill={R.kagit} stroke={R.murekkep} strokeWidth={7} />
        </g>
      )}

      {tur === 'hastane' && (
        <g>
          {/* Sert gölge */}
          <rect x={58} y={118} width={324} height={232} fill={R.murekkep} />
          <rect x={144} y={40} width={152} height={92} fill={R.murekkep} />
          {/* Ana geniş bina */}
          <rect x={44} y={108} width={324} height={240} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} />
          <rect x={294} y={112} width={70} height={232} fill={TON.kagitKoyu} />
          {/* Üst haç bloğu */}
          <rect x={132} y={28} width={148} height={110} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} />
          {/* Büyük belirgin haç */}
          <rect x={190} y={44} width={32} height={78} fill={vurgu} stroke={R.murekkep} strokeWidth={6} />
          <rect x={167} y={67} width={78} height={32} fill={vurgu} stroke={R.murekkep} strokeWidth={6} />
          <rect x={193} y={47} width={26} height={72} fill={vurgu} />
          <rect x={170} y={70} width={72} height={26} fill={vurgu} />
          {/* Pencereler */}
          {[70, 118, 258, 306].map((x) =>
            [154, 214].map((y) => (
              <rect key={`${x}-${y}`} x={x} y={y} width={32} height={40} fill={R.komur} stroke={R.murekkep} strokeWidth={5} />
            )),
          )}
          {/* Çift giriş kapısı + sundurma */}
          <rect x={146} y={232} width={120} height={18} fill={vurgu} stroke={R.murekkep} strokeWidth={7} />
          <rect x={162} y={250} width={88} height={98} fill={TON.komurAcik} stroke={R.murekkep} strokeWidth={8} />
          <line x1={206} y1={250} x2={206} y2={348} stroke={R.kagit} strokeWidth={6} />
        </g>
      )}

      {tur === 'fabrika' && (
        <g>
          {/* Duman halkaları */}
          <circle cx={314} cy={52} r={22} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} />
          <circle cx={344} cy={38} r={26} fill={R.kagit} stroke={R.murekkep} strokeWidth={7} />
          <circle cx={378} cy={52} r={18} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
          {/* İki yüksek baca (koyu gövde + kâğıt dış hat) */}
          <polygon points="274,174 282,76 318,76 326,174" fill="none" stroke={R.kagit} strokeWidth={KONTUR + 6} />
          <polygon points="334,196 340,114 370,114 376,196" fill="none" stroke={R.kagit} strokeWidth={KONTUR + 6} />
          <polygon points="274,174 282,76 318,76 326,174" fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
          <rect x={280} y={96} width={40} height={18} fill={vurgu} />
          <polygon points="334,196 340,114 370,114 376,196" fill={TON.komurAcik} stroke={R.murekkep} strokeWidth={KONTUR} />
          <rect x={338} y={132} width={34} height={14} fill={vurgu} />
          {/* Sert gölge */}
          <polygon points="48,200 124,142 124,200 202,142 202,200 280,142 280,200 378,200 378,348 48,348" fill={R.murekkep} transform="translate(12 6)" />
          {/* Testere çatı + gövde */}
          <polygon
            points="38,196 114,136 114,196 192,136 192,196 270,136 270,196 372,196 372,348 38,348"
            fill={R.kagit}
            stroke={R.murekkep}
            strokeWidth={KONTUR}
            strokeLinejoin="miter"
          />
          {/* Çatı cam vurguları */}
          <polygon points="100,148 114,136 114,196 100,196" fill={vurgu} />
          <polygon points="178,148 192,136 192,196 178,196" fill={vurgu} />
          <polygon points="256,148 270,136 270,196 256,196" fill={vurgu} />
          {/* Sağ hacim gölgesi */}
          <rect x={312} y={200} width={56} height={144} fill={TON.kagitKoyu} />
          {/* Büyük yükleme kapısı + pencereler */}
          <rect x={68} y={248} width={108} height={100} fill={R.komur} stroke={R.murekkep} strokeWidth={8} />
          {[268, 290, 312, 332].map((y) => (
            <line key={y} x1={74} y1={y} x2={170} y2={y} stroke={TON.komurAcik} strokeWidth={6} />
          ))}
          <rect x={206} y={232} width={44} height={46} fill={R.komur} stroke={R.murekkep} strokeWidth={6} />
          <rect x={270} y={232} width={44} height={46} fill={R.komur} stroke={R.murekkep} strokeWidth={6} />
        </g>
      )}

      {tur === 'ev' && (
        <g>
          {/* Baca */}
          <rect x={286} y={64} width={40} height={84} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={KONTUR} />
          {/* Sert gölge */}
          <rect x={80} y={178} width={274} height={172} fill={R.murekkep} />
          <polygon points="40,186 218,56 394,186" fill={R.murekkep} />
          {/* Duvarlar */}
          <rect x={68} y={168} width={274} height={180} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} />
          <rect x={280} y={172} width={58} height={172} fill={TON.kagitKoyu} />
          {/* Kırma çatı */}
          <polygon points="28,176 205,46 382,176" fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
          <polygon points="205,46 382,176 270,176" fill={vt.koyu} />
          <polygon points="28,176 205,46 382,176" fill="none" stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
          {/* Kapı */}
          <rect x={168} y={238} width={74} height={110} fill={R.komur} stroke={R.murekkep} strokeWidth={8} />
          <circle cx={226} cy={296} r={7} fill={vurgu} />
          {/* 2 dörde bölünmüş pencere */}
          {[96, 264].map((x) => (
            <g key={x}>
              <rect x={x} y={214} width={52} height={52} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={7} />
              <line x1={x + 26} y1={214} x2={x + 26} y2={266} stroke={R.murekkep} strokeWidth={5} />
              <line x1={x} y1={240} x2={x + 52} y2={240} stroke={R.murekkep} strokeWidth={5} />
            </g>
          ))}
        </g>
      )}

      {tur === 'okul' && (
        <g>
          {/* Bayrak direği ve bayrak */}
          <line x1={206} y1={24} x2={206} y2={92} stroke={R.kagit} strokeWidth={12} />
          <line x1={206} y1={24} x2={206} y2={92} stroke={R.murekkep} strokeWidth={7} />
          <polygon points="206,26 276,42 206,60" fill={vurgu} stroke={R.murekkep} strokeWidth={7} strokeLinejoin="miter" />
          {/* Sert gölge */}
          <rect x={44} y={178} width={346} height={172} fill={R.murekkep} />
          <rect x={152} y={96} width={122} height={254} fill={R.murekkep} />
          {/* Yan kanatlar */}
          <rect x={32} y={172} width={348} height={176} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} />
          <rect x={326} y={176} width={50} height={168} fill={TON.kagitKoyu} />
          {/* Orta saat kulesi */}
          <rect x={144} y={108} width={124} height={240} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={KONTUR} />
          <polygon points="130,112 206,74 282,112" fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
          {/* Saat kadranı */}
          <circle cx={206} cy={166} r={34} fill={R.kagit} stroke={R.murekkep} strokeWidth={7} />
          <line x1={206} y1={166} x2={206} y2={144} stroke={R.murekkep} strokeWidth={6} strokeLinecap="square" />
          <line x1={206} y1={166} x2={224} y2={166} stroke={vurgu} strokeWidth={6} strokeLinecap="square" />
          {/* Kemerli giriş kapısı */}
          <path d="M 174 348 V 262 A 32 32 0 0 1 238 262 V 348 Z" fill={R.komur} stroke={R.murekkep} strokeWidth={8} />
          {/* Derslik pencereleri */}
          {[56, 100, 286, 330].map((x) =>
            [202, 268].map((y) => (
              <rect key={`${x}-${y}`} x={x} y={y} width={28} height={42} fill={R.komur} stroke={R.murekkep} strokeWidth={5} />
            )),
          )}
        </g>
      )}

      {tur === 'mahkeme' && (
        <g>
          {/* Sert gölge */}
          <rect x={54} y={156} width={326} height={194} fill={R.murekkep} />
          {/* Ana bina + sütunlu cephe */}
          <rect x={44} y={148} width={324} height={172} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} />
          <rect x={38} y={136} width={336} height={22} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={8} />
          {[76, 134, 252, 310].map((x) => (
            <rect key={x} x={x} y={158} width={26} height={158} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={7} />
          ))}
          {/* Giriş kapısı */}
          <rect x={174} y={214} width={64} height={106} fill={R.komur} stroke={R.murekkep} strokeWidth={8} />
          <line x1={206} y1={214} x2={206} y2={320} stroke={R.kagit} strokeWidth={5} />
          {/* Basamaklar */}
          <rect x={34} y={316} width={344} height={18} fill={R.kagit} stroke={R.murekkep} strokeWidth={7} />
          <rect x={22} y={332} width={368} height={18} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} />
          {/* Üst kubbe/kaide + belirgin TERAZİ simgesi */}
          <path d="M 116 138 A 90 66 0 0 1 296 138 Z" fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={KONTUR} />
          {/* Terazi direği ve kefeleri (koyu zeminde görünmesi için kâğıt çerçeve) */}
          <line x1={206} y1={22} x2={206} y2={92} stroke={R.kagit} strokeWidth={13} />
          <line x1={134} y1={44} x2={278} y2={44} stroke={R.kagit} strokeWidth={13} />
          <line x1={206} y1={22} x2={206} y2={92} stroke={R.murekkep} strokeWidth={8} />
          <line x1={134} y1={44} x2={278} y2={44} stroke={R.murekkep} strokeWidth={8} />
          <circle cx={206} cy={44} r={9} fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
          {[142, 270].map((cx) => (
            <g key={cx}>
              <line x1={cx} y1={44} x2={cx - 22} y2={88} stroke={R.murekkep} strokeWidth={5} />
              <line x1={cx} y1={44} x2={cx + 22} y2={88} stroke={R.murekkep} strokeWidth={5} />
              <path d={`M ${cx - 28} 88 H ${cx + 28} A 28 20 0 0 1 ${cx - 28} 88 Z`} fill={vurgu} stroke={R.murekkep} strokeWidth={6} />
            </g>
          ))}
        </g>
      )}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 7. SehirSilueti
// ---------------------------------------------------------------------------
export type SehirSiluetiProps = NesneOrtak;

const SEHIR_BLOK = [
  {x: 24, y: 132, w: 66, h: 138, cati: 'duz' as const},
  {x: 84, y: 80, w: 76, h: 190, cati: 'egik' as const},
  {x: 154, y: 150, w: 60, h: 120, cati: 'duz' as const},
  {x: 208, y: 50, w: 86, h: 220, cati: 'kule' as const},
  {x: 290, y: 112, w: 70, h: 158, cati: 'duz' as const},
  {x: 354, y: 64, w: 88, h: 206, cati: 'anten' as const},
  {x: 436, y: 134, w: 74, h: 136, cati: 'egik' as const},
  {x: 504, y: 88, w: 70, h: 182, cati: 'duz' as const},
  {x: 568, y: 144, w: 48, h: 126, cati: 'duz' as const},
];

const SEHIR_ARKA = [
  {x: 48, y: 100, w: 52, h: 170},
  {x: 168, y: 82, w: 62, h: 188},
  {x: 312, y: 78, w: 62, h: 192},
  {x: 474, y: 70, w: 56, h: 200},
];

/** Yatay şehir ufku; tohumlu (rast) ışıklı pencereler. */
export const SehirSilueti: React.FC<SehirSiluetiProps> = ({
  genislik = 480,
  vurgu = R.sari,
  style,
}) => {
  return (
    <Tuval g={genislik} vb={[640, 300]} style={style}>
      {/* Bütün siluetin dışına tek parça kalın kâğıt dış kontur (iç binalarda çizgi yok) */}
      <g fill={R.kagit} stroke={R.kagit} strokeWidth={24} strokeLinejoin="miter">
        {SEHIR_ARKA.map((a, i) => (
          <rect key={`ao-${i}`} x={a.x} y={a.y} width={a.w} height={a.h} />
        ))}
        {SEHIR_BLOK.map((b, i) => (
          <g key={`bo-${i}`}>
            {b.cati === 'egik' ? (
              <polygon points={`${b.x},${b.y + 22} ${b.x + b.w},${b.y} ${b.x + b.w},270 ${b.x},270`} />
            ) : (
              <rect x={b.x} y={b.y} width={b.w} height={b.h} />
            )}
            {b.cati === 'kule' && <polygon points={`${b.x + 18},${b.y} ${b.x + b.w / 2},${b.y - 26} ${b.x + b.w - 18},${b.y}`} />}
            {b.cati === 'anten' && <line x1={b.x + b.w / 2} y1={b.y - 30} x2={b.x + b.w / 2} y2={b.y} />}
          </g>
        ))}
        <rect x={16} y={266} width={608} height={18} />
      </g>
      {/* Arka sıra kule silueti */}
      <g fill={TON.komurAcik} stroke={R.murekkep} strokeWidth={6}>
        {SEHIR_ARKA.map((a, i) => (
          <rect key={i} x={a.x} y={a.y} width={a.w} height={a.h} />
        ))}
      </g>
      {/* Ön sıra binalar + tohumlu ışıklı pencereler */}
      {SEHIR_BLOK.map((b, bi) => {
        const sutun = Math.max(2, Math.floor((b.w - 18) / 20));
        const satir = Math.max(2, Math.floor((b.h - 38) / 24));
        const koyu = bi % 2 === 0 ? R.komur : TON.komurAcik;
        return (
          <g key={bi}>
            {b.cati === 'kule' && (
              <polygon
                points={`${b.x + 18},${b.y} ${b.x + b.w / 2},${b.y - 26} ${b.x + b.w - 18},${b.y}`}
                fill={R.komur}
                stroke={R.murekkep}
                strokeWidth={7}
              />
            )}
            {b.cati === 'anten' && (
              <line x1={b.x + b.w / 2} y1={b.y - 30} x2={b.x + b.w / 2} y2={b.y} stroke={R.murekkep} strokeWidth={7} />
            )}
            {b.cati === 'egik' ? (
              <polygon
                points={`${b.x},${b.y + 22} ${b.x + b.w},${b.y} ${b.x + b.w},270 ${b.x},270`}
                fill={koyu}
                stroke={R.murekkep}
                strokeWidth={7}
              />
            ) : (
              <rect x={b.x} y={b.y} width={b.w} height={b.h} fill={koyu} stroke={R.murekkep} strokeWidth={7} />
            )}
            {Array.from({length: satir}, (_, r) =>
              Array.from({length: sutun}, (_, c) => {
                const v = rast(bi * 97 + r * 31 + c * 13 + 5);
                if (v < 0.42) return null;
                const wx = b.x + 12 + c * ((b.w - 24) / sutun);
                const wy = b.y + (b.cati === 'egik' ? 30 : 18) + r * 22;
                if (wy > 248) return null;
                return (
                  <rect
                    key={`${r}-${c}`}
                    x={wx}
                    y={wy}
                    width={10}
                    height={12}
                    fill={v > 0.78 ? vurgu : R.kagit}
                  />
                );
              }),
            )}
          </g>
        );
      })}
      {/* Ufuk taban şeridi */}
      <rect x={16} y={266} width={608} height={18} fill={R.murekkep} />
      <rect x={16} y={266} width={608} height={6} fill={vurgu} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 8. Kapi
// ---------------------------------------------------------------------------
export type KapiTuru = 'ev' | 'hastane' | 'kasa';
export type KapiProps = NesneOrtak & {tur?: KapiTuru};

/** Açılan kapı (ev, hastane, kasa). p: açılma (0 kapalı, 1 açık). */
export const Kapi: React.FC<KapiProps> = ({
  genislik = 260,
  vurgu = R.kirmizi,
  p = 1,
  tur = 'ev',
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const uid = useId();
  const clipId = `kapi-${uid}`;

  if (tur === 'hastane') {
    const aralik = karis(0, 74, k);
    return (
      <Tuval g={genislik} vb={[340, 420]} style={style}>
        <defs>
          <clipPath id={clipId}>
            <rect x={44} y={36} width={240} height={352} />
          </clipPath>
        </defs>
        {/* Sert gölge */}
        <rect x={36} y={34} width={280} height={374} fill={R.murekkep} />
        {/* Kasa çerçevesi */}
        <rect x={24} y={20} width={280} height={374} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={KONTUR} />
        {/* İç karanlık geçit + zemin ışığı */}
        <rect x={44} y={36} width={240} height={352} fill={R.komur} />
        {k > 0.05 && <polygon points="106,388 222,388 256,348 72,348" fill={vurgu} opacity={0.28 * k} />}
        {/* Çift kanat */}
        <g clipPath={`url(#${clipId})`}>
          {/* Sol kanat */}
          <g transform={`translate(${(-aralik).toFixed(1)} 0)`}>
            <rect x={44} y={36} width={120} height={352} fill={R.kagit} stroke={R.murekkep} strokeWidth={8} />
            <rect x={64} y={62} width={80} height={110} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
            {/* Haçın sol yarısı */}
            <rect x={126} y={102} width={38} height={24} fill={vurgu} />
            <rect x={144} y={80} width={20} height={68} fill={vurgu} />
            <rect x={140} y={214} width={12} height={46} fill={R.murekkep} />
          </g>
          {/* Sağ kanat */}
          <g transform={`translate(${aralik.toFixed(1)} 0)`}>
            <rect x={164} y={36} width={120} height={352} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={8} />
            <rect x={184} y={62} width={80} height={110} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
            {/* Haçın sağ yarısı */}
            <rect x={164} y={102} width={38} height={24} fill={vurgu} />
            <rect x={164} y={80} width={20} height={68} fill={vurgu} />
            <rect x={176} y={214} width={12} height={46} fill={R.murekkep} />
          </g>
        </g>
        <rect x={44} y={36} width={240} height={352} fill="none" stroke={R.murekkep} strokeWidth={KONTUR} />
      </Tuval>
    );
  }

  if (tur === 'kasa') {
    const sx = karis(1, 0.46, k);
    const kenarKalin = karis(0, 24, k);
    const carkAci = k * 90;
    const cx = 158;
    const cy = 206;
    const r = 114;
    const kasaClip = `kasa-ic-${uid}`;
    const deste = (dx: number, dy: number, kat: number) => (
      <g key={`${dx}-${dy}`}>
        {Array.from({length: kat}, (_, i) => (
          <rect
            key={i}
            x={dx}
            y={dy - i * 11}
            width={76}
            height={22}
            fill={i === kat - 1 ? R.kagit : TON.kagitKoyu}
            stroke={R.murekkep}
            strokeWidth={5}
          />
        ))}
        <rect
          x={dx + 26}
          y={dy - (kat - 1) * 11 - 1}
          width={24}
          height={(kat - 1) * 11 + 24}
          fill={vurgu}
          stroke={R.murekkep}
          strokeWidth={4}
        />
      </g>
    );

    return (
      <Tuval g={genislik} vb={[340, 420]} style={style}>
        <defs>
          <clipPath id={kasaClip}>
            <circle cx={cx} cy={cy} r={r - 6} />
          </clipPath>
        </defs>
        {/* Sert gölge */}
        <rect x={38} y={38} width={274} height={364} rx={18} fill={R.murekkep} stroke={R.murekkep} strokeWidth={KONTUR} />
        {/* Koyu kasa gövdesi için kalın kâğıt dış kontur */}
        <rect x={22} y={22} width={274} height={364} rx={18} fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 18} />
        {/* Zırhlı banka kasası çerçevesi + köşe perçinleri */}
        <rect x={22} y={22} width={274} height={364} rx={18} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
        {[
          [42, 42],
          [276, 42],
          [42, 366],
          [276, 366],
        ].map(([rx, ry], i) => (
          <circle key={i} cx={rx} cy={ry} r={8} fill={R.gri} stroke={R.murekkep} strokeWidth={4} />
        ))}
        {/* Yuvarlak iç hazne ve para desteleri (p>0 açıldıkça görünür) */}
        <circle cx={cx} cy={cy} r={r} fill={R.murekkep} stroke={TON.komurAcik} strokeWidth={12} />
        {k > 0.04 && (
          <g clipPath={`url(#${kasaClip})`}>
            <rect x={cx - r} y={cy + 58} width={r * 2} height={64} fill={TON.komurAcik} />
            <line x1={cx - r} y1={cy + 58} x2={cx + r} y2={cy + 58} stroke={R.murekkep} strokeWidth={6} />
            {deste(54, cy + 40, 3)}
            {deste(122, cy + 44, 2)}
            {deste(64, cy - 2, 2)}
          </g>
        )}
        {/* Sağ menteşeden yarı açılan kalın yuvarlak çelik kapı */}
        <g transform={`translate(${cx + r} ${cy})`}>
          {/* Açıldıkça görünen kalın çelik kapı yan kenarı + kilit pimleri */}
          {kenarKalin > 2 && (
            <g>
              <ellipse
                cx={-r * sx - kenarKalin * 0.4}
                cy={0}
                rx={r * sx}
                ry={r}
                fill={TON.kagitGolge}
                stroke={R.murekkep}
                strokeWidth={KONTUR}
              />
              {[-52, 0, 52].map((py) => (
                <rect
                  key={py}
                  x={-2 * r * sx - kenarKalin * 0.9 - 14}
                  y={py - 9}
                  width={26}
                  height={18}
                  rx={4}
                  fill={R.kagit}
                  stroke={R.murekkep}
                  strokeWidth={5}
                />
              ))}
            </g>
          )}
          {/* Kapı ön yüzü */}
          <g transform={`scale(${sx.toFixed(3)} 1) translate(${-r} 0)`}>
            <circle cx={0} cy={0} r={r} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={KONTUR} />
            <circle cx={0} cy={0} r={r - 18} fill={R.gri} stroke={R.murekkep} strokeWidth={7} />
            {/* Kenardaki kalın kilit pimleri */}
            {[-48, 0, 48].map((py) => (
              <g key={py}>
                <rect x={-r + 6} y={py - 9} width={26} height={18} rx={4} fill={R.kagit} stroke={R.murekkep} strokeWidth={5} />
                <rect x={r - 32} y={py - 9} width={26} height={18} rx={4} fill={R.kagit} stroke={R.murekkep} strokeWidth={5} />
              </g>
            ))}
            {/* Büyük 6 kollu kasa çarkı */}
            <g transform={`rotate(${carkAci.toFixed(1)})`}>
              {[0, 60, 120, 180, 240, 300].map((aci) => {
                const rad = (aci * Math.PI) / 180;
                const x2 = Math.cos(rad) * 72;
                const y2 = Math.sin(rad) * 72;
                return (
                  <g key={aci}>
                    <line x1={0} y1={0} x2={x2} y2={y2} stroke={R.murekkep} strokeWidth={15} strokeLinecap="round" />
                    <line x1={0} y1={0} x2={x2} y2={y2} stroke={vurgu} strokeWidth={7} strokeLinecap="round" />
                    <circle cx={x2} cy={y2} r={8} fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
                  </g>
                );
              })}
              <circle cx={0} cy={0} r={52} fill="none" stroke={R.murekkep} strokeWidth={18} />
              <circle cx={0} cy={0} r={52} fill="none" stroke={vurgu} strokeWidth={9} />
              <circle cx={0} cy={0} r={20} fill={vurgu} stroke={R.murekkep} strokeWidth={7} />
              <circle cx={0} cy={0} r={7} fill={vt.ustu} />
            </g>
          </g>
        </g>
        {/* Ağır dış menteşe bloğu ve pimleri */}
        <rect x={268} y={100} width={24} height={212} rx={5} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} />
        <rect x={262} y={114} width={36} height={42} rx={5} fill={vurgu} stroke={R.murekkep} strokeWidth={7} />
        <rect x={262} y={256} width={36} height={42} rx={5} fill={vurgu} stroke={R.murekkep} strokeWidth={7} />
      </Tuval>
    );
  }

  // Varsayılan: 'ev' kapısı
  const sx = karis(1, 0.34, k);
  const egim = karis(0, -10, k);
  return (
    <Tuval g={genislik} vb={[340, 420]} style={style}>
      <rect x={42} y={32} width={264} height={374} fill={R.murekkep} />
      {/* Kasa çerçevesi */}
      <rect x={30} y={20} width={264} height={374} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={KONTUR} />
      {/* İç karanlık oda + ışık kaması */}
      <rect x={54} y={42} width={216} height={348} fill={R.komur} />
      {k > 0.08 && (
        <polygon points="54,390 270,390 270,336 126,336" fill={R.kagit} opacity={0.18 * k} />
      )}
      {/* Sol menteşeden açılan ev kapısı kanadı */}
      <g transform={`translate(54 42) skewY(${egim.toFixed(1)}) scale(${sx.toFixed(3)} 1)`}>
        <rect x={0} y={0} width={216} height={348} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
        <rect x={28} y={30} width={160} height={118} fill={vt.koyu} stroke={R.murekkep} strokeWidth={7} />
        <rect x={28} y={176} width={160} height={138} fill={vt.koyu} stroke={R.murekkep} strokeWidth={7} />
        <circle cx={186} cy={176} r={14} fill={R.kagit} stroke={R.murekkep} strokeWidth={6} />
      </g>
      <rect x={20} y={388} width={284} height={16} fill={R.murekkep} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 9. Telefon
// ---------------------------------------------------------------------------
export type TelefonProps = NesneOrtak & {metin?: string};

/** Akıllı telefon; metin ekranda görünür. */
export const Telefon: React.FC<TelefonProps> = ({
  genislik = 200,
  vurgu = R.mavi,
  metin,
  style,
}) => {
  const vt = vurguTon(vurgu);
  return (
    <Tuval g={genislik} vb={[240, 420]} style={style}>
      {/* Sert gölge */}
      <rect x={38} y={34} width={184} height={368} rx={26} fill={R.murekkep} stroke={R.murekkep} strokeWidth={KONTUR} />
      {/* Koyu zemin için kalın kâğıt dış kontur */}
      <rect x={22} y={18} width={184} height={368} rx={26} fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 16} />
      {/* Yan tuşlar */}
      <rect x={206} y={96} width={9} height={44} fill={R.murekkep} />
      <rect x={13} y={88} width={9} height={30} fill={R.murekkep} />
      <rect x={13} y={130} width={9} height={30} fill={R.murekkep} />
      {/* Telefon kasası */}
      <rect x={22} y={18} width={184} height={368} rx={26} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      {/* Ekran */}
      <rect x={36} y={44} width={156} height={306} rx={12} fill={R.kagit} stroke={R.murekkep} strokeWidth={6} />
      {/* Üst hoparlör çentiği */}
      <rect x={86} y={28} width={56} height={9} rx={4.5} fill={TON.komurAcik} />
      {/* Alt gösterge çubuğu */}
      <rect x={82} y={366} width={64} height={8} rx={4} fill={R.gri} />
      {/* Üst durum bandı */}
      <rect x={40} y={48} width={148} height={32} fill={vurgu} />
      <rect x={52} y={60} width={40} height={9} fill={vt.ustu} />
      <rect x={154} y={58} width={22} height={13} fill={vt.ustu} />
      {/* Ekran içeriği (iki yanda >=%12 pay) */}
      {metin ? (
        <g>
          <rect x={46} y={114} width={136} height={94} rx={10} fill={vurgu} stroke={R.murekkep} strokeWidth={6} />
          <SigYazi metin={metin} x={114} y={161} maxW={96} maxFont={28} minFont={12} fill={vt.ustu} />
          <rect x={52} y={234} width={124} height={14} fill={TON.kagitKoyu} />
          <rect x={52} y={260} width={90} height={14} fill={TON.kagitKoyu} />
        </g>
      ) : (
        <g>
          <rect x={48} y={102} width={104} height={42} rx={8} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={5} />
          <rect x={76} y={160} width={104} height={42} rx={8} fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
          <rect x={48} y={218} width={92} height={42} rx={8} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={5} />
        </g>
      )}
      {/* Alt 3 uygulama kutucuğu */}
      {[52, 98, 144].map((x) => (
        <rect key={x} x={x} y={302} width={32} height={32} rx={6} fill={R.komur} />
      ))}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 10. Ekran
// ---------------------------------------------------------------------------
export type EkranProps = NesneOrtak & {metin?: string};

/** Bilgisayar monitörü; metin ekranda görünür. */
export const Ekran: React.FC<EkranProps> = ({
  genislik = 360,
  vurgu = R.mavi,
  metin,
  style,
}) => {
  const vt = vurguTon(vurgu);
  return (
    <Tuval g={genislik} vb={[440, 360]} style={style}>
      {/* Sert gölge */}
      <g transform="translate(18 18)" fill={R.murekkep} stroke={R.murekkep} strokeWidth={KONTUR}>
        <rect x={22} y={20} width={380} height={244} rx={14} />
        <rect x={116} y={314} width={192} height={20} rx={6} />
      </g>
      {/* Koyu çerçeve ve ayak için tek parça kalın kâğıt dış kontur */}
      <g fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 20} strokeLinejoin="round">
        <rect x={22} y={20} width={380} height={244} rx={14} />
        <polygon points="182,264 242,264 260,316 164,316" />
        <rect x={116} y={314} width={192} height={20} rx={6} />
      </g>
      {/* Ayak ve taban */}
      <polygon points="182,264 242,264 260,316 164,316" fill={TON.komurAcik} stroke={R.murekkep} strokeWidth={KONTUR} />
      <rect x={116} y={314} width={192} height={20} rx={6} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      {/* Monitör gövdesi */}
      <rect x={22} y={20} width={380} height={244} rx={14} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      {/* Ekran içi */}
      <rect x={40} y={38} width={344} height={194} fill={R.kagit} stroke={R.murekkep} strokeWidth={6} />
      {/* Alt güç ışığı */}
      <circle cx={212} cy={248} r={6} fill={vurgu} />
      {/* Pencere başlık çubuğu */}
      <rect x={44} y={42} width={336} height={30} fill={vurgu} />
      <circle cx={62} cy={57} r={5.5} fill={vt.ustu} />
      <circle cx={80} cy={57} r={5.5} fill={vt.ustu} />
      <circle cx={98} cy={57} r={5.5} fill={vt.ustu} />
      {/* Cam parlaması */}
      <polygon points="314,72 356,72 312,228 270,228" fill={TON.kagitAcik} />
      {metin ? (
        <SigYazi metin={metin} x={212} y={152} maxW={256} maxFont={50} minFont={16} fill={R.murekkep} />
      ) : (
        <g>
          <rect x={62} y={92} width={138} height={112} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={5} />
          <rect x={220} y={92} width={140} height={22} fill={R.komur} />
          <rect x={220} y={130} width={110} height={18} fill={TON.kagitKoyu} />
          <rect x={220} y={162} width={126} height={18} fill={vurgu} />
        </g>
      )}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 11. Sunucu
// ---------------------------------------------------------------------------
export type SunucuProps = NesneOrtak;

/** Işıklı sunucu rafı; durum ışıkları t ile yanıp söner. */
export const Sunucu: React.FC<SunucuProps> = ({
  genislik = 230,
  vurgu = R.mavi,
  t = 0,
  style,
}) => {
  return (
    <Tuval g={genislik} vb={[280, 440]} style={style}>
      {/* Sert gölge */}
      <rect x={46} y={36} width={206} height={374} fill={R.murekkep} stroke={R.murekkep} strokeWidth={KONTUR} />
      {/* Koyu zemin için tek parça kalın kâğıt dış kontur */}
      <g fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 16} strokeLinejoin="miter">
        <rect x={28} y={18} width={206} height={374} />
        <rect x={44} y={392} width={34} height={18} />
        <rect x={184} y={392} width={34} height={18} />
      </g>
      {/* Ayaklar */}
      <rect x={44} y={392} width={34} height={18} fill={R.murekkep} />
      <rect x={184} y={392} width={34} height={18} fill={R.murekkep} />
      {/* Ana kabin */}
      <rect x={28} y={18} width={206} height={374} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      {/* Üst vurgu şeridi */}
      <rect x={34} y={24} width={194} height={16} fill={vurgu} />
      {/* 4 yatay sunucu raf ünitesi */}
      {[0, 1, 2, 3].map((i) => {
        const y = 56 + i * 80;
        return (
          <g key={i}>
            <rect x={44} y={y} width={174} height={64} fill={TON.komurAcik} stroke={R.murekkep} strokeWidth={6} />
            {/* Havalandırma yarıkları */}
            {[0, 1, 2].map((s) => (
              <rect key={s} x={56} y={y + 13 + s * 16} width={76} height={8} fill={R.murekkep} />
            ))}
            {/* t ile yanıp sönen 3 durum LED'i */}
            {[0, 1, 2].map((l) => {
              const hiz = 2.6 + rast(i * 19 + l * 7 + 3) * 4.2;
              const faz = rast(i * 11 + l * 23 + 9) * Math.PI * 2;
              const acik = Math.sin(t * hiz + faz) > -0.15;
              const renk = acik ? (l === 0 ? vurgu : R.kagit) : R.murekkep;
              return (
                <rect
                  key={l}
                  x={150 + l * 22}
                  y={y + 23}
                  width={14}
                  height={18}
                  fill={renk}
                  stroke={R.murekkep}
                  strokeWidth={3}
                />
              );
            })}
          </g>
        );
      })}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 12. EskiTelefon
// ---------------------------------------------------------------------------
export type EskiTelefonProps = NesneOrtak;

/** Çevirmeli, ahizeli klasik masa telefonu. */
export const EskiTelefon: React.FC<EskiTelefonProps> = ({
  genislik = 320,
  vurgu = R.kirmizi,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const govde = '70,154 310,154 342,304 38,304';
  const ahize =
    'M 42 134 C 24 134 18 112 28 84 C 44 42 114 28 190 28 C 266 28 336 42 352 84 C 362 112 356 134 338 134 L 278 134 C 268 134 264 114 264 102 C 240 90 140 90 116 102 C 116 114 112 134 102 134 Z';

  return (
    <Tuval g={genislik} vb={[380, 340]} style={style}>
      {/* Sert gölge */}
      <polygon points={govde} fill={R.murekkep} transform="translate(14 14)" />
      {/* Koyu ahize ve kablo için arkada tek parça kalın kâğıt dış kontur */}
      <path d={ahize} fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 18} strokeLinejoin="round" />
      <path d="M 48 134 C 14 166 22 214 52 246" fill="none" stroke={R.kagit} strokeWidth={24} strokeLinecap="round" />
      {/* Ahize yatağı çatal ayakları */}
      <rect x={118} y={108} width={26} height={54} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} />
      <rect x={236} y={108} width={26} height={54} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} />
      {/* Kıvrımlı kablo ucu */}
      <path d="M 48 134 C 14 166 22 214 52 246" fill="none" stroke={R.murekkep} strokeWidth={8} strokeLinecap="round" />
      {/* Gövde */}
      <polygon points={govde} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
      <polygon points="274,158 308,158 336,300 292,300" fill={vt.koyu} />
      {/* Ahize */}
      <path d={ahize} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round" />
      {/* Büyük çevirmeli kadran */}
      <circle cx={190} cy={234} r={62} fill={R.kagit} stroke={R.murekkep} strokeWidth={8} />
      <circle cx={190} cy={234} r={24} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
      {/* 10 parmak deliği */}
      {Array.from({length: 10}, (_, i) => {
        const a = ((-125 + i * 27) * Math.PI) / 180;
        return (
          <circle
            key={i}
            cx={190 + Math.cos(a) * 43}
            cy={234 + Math.sin(a) * 43}
            r={7.5}
            fill={R.murekkep}
          />
        );
      })}
      {/* Parmak durdurma kancası */}
      <line x1={228} y1={256} x2={258} y2={272} stroke={R.murekkep} strokeWidth={9} strokeLinecap="round" />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 13. Saat
// ---------------------------------------------------------------------------
export type SaatProps = NesneOrtak & {saat?: number; dakika?: number};

/** Analog duvar saati; t ile saniye ibresi döner. */
export const Saat: React.FC<SaatProps> = ({
  genislik = 260,
  vurgu = R.kirmizi,
  t = 0,
  saat = 10,
  dakika = 10,
  style,
}) => {
  const cx = 150;
  const cy = 150;
  const r = 122;
  const saatAci = ((saat % 12) + dakika / 60) * 30;
  const dakikaAci = dakika * 6;
  const saniyeAci = t * 6;

  return (
    <Tuval g={genislik} vb={[320, 320]} style={style}>
      {/* Sert gölge */}
      <circle cx={cx + 16} cy={cy + 16} r={r + 14} fill={R.murekkep} />
      {/* Koyu kasa kalın kâğıt dış kontur */}
      <circle cx={cx} cy={cy} r={r + 10} fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 16} />
      {/* Dış kasa + kadran */}
      <circle cx={cx} cy={cy} r={r + 10} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      <circle cx={cx} cy={cy} r={r - 5} fill={R.kagit} stroke={R.murekkep} strokeWidth={6} />
      <circle cx={cx} cy={cy} r={r - 18} fill="none" stroke={TON.kagitKoyu} strokeWidth={4} />
      {/* 12 saat işareti */}
      {Array.from({length: 12}, (_, i) => {
        const ana = i % 3 === 0;
        return (
          <rect
            key={i}
            x={cx - (ana ? 6 : 3.5)}
            y={cy - r + 16}
            width={ana ? 12 : 7}
            height={ana ? 25 : 14}
            fill={R.murekkep}
            transform={`rotate(${i * 30} ${cx} ${cy})`}
          />
        );
      })}
      {/* Akrep */}
      <rect
        x={cx - 8}
        y={cy - 68}
        width={16}
        height={78}
        fill={R.murekkep}
        transform={`rotate(${saatAci.toFixed(1)} ${cx} ${cy})`}
      />
      {/* Yelkovan */}
      <rect
        x={cx - 5.5}
        y={cy - 94}
        width={11}
        height={106}
        fill={R.murekkep}
        transform={`rotate(${dakikaAci.toFixed(1)} ${cx} ${cy})`}
      />
      {/* Saniye ibresi */}
      <g transform={`rotate(${saniyeAci.toFixed(1)} ${cx} ${cy})`}>
        <rect x={cx - 3} y={cy - 100} width={6} height={122} fill={vurgu} />
      </g>
      <circle cx={cx} cy={cy} r={12} fill={R.murekkep} />
      <circle cx={cx} cy={cy} r={5} fill={vurgu} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 14. KumSaati
// ---------------------------------------------------------------------------
export type KumSaatiProps = NesneOrtak;

/** Kum saati. p: kumun üstten alta akması (0..1). */
export const KumSaati: React.FC<KumSaatiProps> = ({
  genislik = 230,
  vurgu = R.sari,
  p = 1,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const uid = useId();
  const ustClip = `ks-ust-${uid}`;
  const altClip = `ks-alt-${uid}`;
  const ustCam = 'M 64 58 H 212 C 212 134 152 174 138 190 C 124 174 64 134 64 58 Z';
  const altCam = 'M 138 190 C 152 206 212 246 212 322 H 64 C 64 246 124 206 138 190 Z';
  const ustKumY = karis(78, 190, k);
  const altKumYuk = karis(0, 108, k);

  return (
    <Tuval g={genislik} vb={[280, 380]} style={style}>
      <defs>
        <clipPath id={ustClip}>
          <path d={ustCam} />
        </clipPath>
        <clipPath id={altClip}>
          <path d={altCam} />
        </clipPath>
      </defs>
      {/* Sert gölge */}
      <g transform="translate(16 16)" fill={R.murekkep} stroke={R.murekkep} strokeWidth={KONTUR}>
        <rect x={38} y={24} width={200} height={32} rx={6} />
        <rect x={38} y={320} width={200} height={32} rx={6} />
      </g>
      {/* Koyu tablalar için arkada kalın kâğıt dış kontur */}
      <g fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 16} strokeLinejoin="round">
        <rect x={38} y={24} width={200} height={32} rx={6} />
        <rect x={38} y={320} width={200} height={32} rx={6} />
      </g>
      {/* Yan taşıyıcı direkler */}
      <rect x={50} y={54} width={16} height={268} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} />
      <rect x={210} y={54} width={16} height={268} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} />
      {/* Cam hazneler */}
      <path d={ustCam} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round" />
      <path d={altCam} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round" />
      {/* Üst kum */}
      <g clipPath={`url(#${ustClip})`}>
        <rect x={56} y={ustKumY} width={164} height={130} fill={vurgu} />
        <rect x={144} y={ustKumY} width={76} height={130} fill={vt.koyu} />
      </g>
      {/* Akan kum çizgisi */}
      {k > 0.02 && k < 0.98 && (
        <line x1={138} y1={188} x2={138} y2={322} stroke={vurgu} strokeWidth={7} />
      )}
      {/* Alt kum yığını */}
      <g clipPath={`url(#${altClip})`}>
        <polygon
          points={`56,324 138,${(324 - altKumYuk).toFixed(1)} 220,324`}
          fill={vurgu}
        />
        <polygon
          points={`138,${(324 - altKumYuk).toFixed(1)} 220,324 138,324`}
          fill={vt.koyu}
        />
      </g>
      {/* Cam parlamaları + kontur tekrarı */}
      <path d="M 86 76 C 88 114 106 144 122 162" fill="none" stroke={R.kagit} strokeWidth={8} strokeLinecap="round" />
      <path d="M 86 304 C 88 266 106 236 122 218" fill="none" stroke={R.kagit} strokeWidth={8} strokeLinecap="round" />
      <path d={ustCam} fill="none" stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round" />
      <path d={altCam} fill="none" stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round" />
      {/* Üst ve alt koyu tablalar */}
      <rect x={38} y={24} width={200} height={32} rx={6} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      <rect x={38} y={320} width={200} height={32} rx={6} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      <rect x={48} y={36} width={180} height={8} fill={vurgu} />
      <rect x={48} y={332} width={180} height={8} fill={vurgu} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 15. Buyutec
// ---------------------------------------------------------------------------
export type BuyutecProps = NesneOrtak;

/** Kalın çerçeveli büyüteç. */
export const Buyutec: React.FC<BuyutecProps> = ({
  genislik = 260,
  vurgu = R.mavi,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const sap = '198,186 222,210 302,290 278,314 198,234 176,212';
  return (
    <Tuval g={genislik} vb={[340, 340]} style={style}>
      {/* Sert gölge */}
      <g transform="translate(16 16)" fill={R.murekkep} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round">
        <polygon points={sap} />
        <circle cx={134} cy={134} r={104} />
      </g>
      {/* Koyu parçalar için tek parça kalın kâğıt dış kontur */}
      <g fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 18} strokeLinejoin="round">
        <polygon points={sap} />
        <circle cx={134} cy={134} r={104} />
      </g>
      {/* Sap */}
      <polygon points={sap} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round" />
      <polygon points="194,196 212,214 228,198 210,180" fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
      <polygon points="242,244 280,282 264,298 226,260" fill={vurgu} />
      {/* Mercek çerçevesi ve camı */}
      <circle cx={134} cy={134} r={104} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      <circle cx={134} cy={134} r={84} fill={vurgu} stroke={R.murekkep} strokeWidth={6} />
      <circle cx={134} cy={134} r={72} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={6} />
      {/* Cam parıltıları */}
      <path d="M 88 108 A 54 54 0 0 1 152 80" fill="none" stroke={R.kagit} strokeWidth={13} strokeLinecap="round" />
      <path d="M 164 182 A 54 54 0 0 1 186 154" fill="none" stroke={vt.acik} strokeWidth={10} strokeLinecap="round" />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 16. Kilit
// ---------------------------------------------------------------------------
export type KilitProps = NesneOrtak;

/** Asma kilit. p: 0 açık, 1 kapalı. */
export const Kilit: React.FC<KilitProps> = ({
  genislik = 230,
  vurgu = R.sari,
  p = 1,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const halkaY = karis(-36, 0, k);
  const halkaYol = 'M 84 204 V 118 A 52 52 0 0 1 188 118 V 168';

  return (
    <Tuval g={genislik} vb={[280, 340]} style={style}>
      {/* Üst metal halka (açıkken yukarı kalkar, sağ kol boşta kalır) */}
      <g transform={`translate(0 ${halkaY.toFixed(1)})`}>
        <path d={halkaYol} fill="none" stroke={R.murekkep} strokeWidth={32} strokeLinecap="square" />
        <path d={halkaYol} fill="none" stroke={TON.kagitKoyu} strokeWidth={16} strokeLinecap="square" />
      </g>
      {/* Sert gölge */}
      <rect x={44} y={172} width={206} height={154} rx={20} fill={R.murekkep} />
      {/* Gövde */}
      <rect x={32} y={160} width={206} height={154} rx={20} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
      {/* Sağ hacim gölgesi */}
      <path d="M 192 164 H 218 A 16 16 0 0 1 234 180 V 294 A 16 16 0 0 1 218 310 H 192 Z" fill={vt.koyu} />
      {/* Üst metal bant */}
      <rect x={36} y={174} width={198} height={18} fill={vt.acik} />
      {/* Anahtar deliği */}
      <circle cx={135} cy={230} r={20} fill={R.murekkep} stroke={R.kagit} strokeWidth={4} />
      <polygon points="124,242 146,242 152,282 118,282" fill={R.murekkep} />
      <circle cx={135} cy={230} r={17} fill={R.murekkep} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 17. Anahtar
// ---------------------------------------------------------------------------
export type AnahtarProps = NesneOrtak;

/** Yatay klasik anahtar. */
export const Anahtar: React.FC<AnahtarProps> = ({
  genislik = 320,
  vurgu = R.sari,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const dis =
    'M 140 78 H 366 V 112 H 346 V 154 H 316 V 126 H 294 V 150 H 264 V 112 H 140 Z';
  return (
    <Tuval g={genislik} vb={[400, 200]} style={style}>
      {/* Sert gölge */}
      <g transform="translate(10 12)" fill={R.murekkep}>
        <circle cx={84} cy={95} r={66} />
        <path d={dis} />
      </g>
      {/* Gövde ve dişler */}
      <path d={dis} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
      <rect x={146} y={84} width={212} height={10} fill={vt.acik} />
      <rect x={268} y={114} width={22} height={30} fill={vt.koyu} />
      <rect x={320} y={114} width={22} height={34} fill={vt.koyu} />
      {/* Halka baş */}
      <circle cx={84} cy={95} r={66} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
      <circle cx={84} cy={95} r={26} fill={R.murekkep} />
      <circle cx={84} cy={95} r={17} fill={R.kagit} />
      {/* Boyun bileziği */}
      <rect x={152} y={70} width={18} height={50} fill={vt.koyu} stroke={R.murekkep} strokeWidth={6} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 18. Makas
// ---------------------------------------------------------------------------
export type MakasProps = NesneOrtak;

/** Kesme makası. p: ağızların kapanması (0 açık, 1 kapalı). */
export const Makas: React.FC<MakasProps> = ({
  genislik = 320,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const aci = karis(38, 8, k);
  const px = 192;
  const py = 140;

  return (
    <Tuval g={genislik} vb={[380, 280]} style={style}>
      {/* Sert gölge */}
      <g transform="translate(10 12)" fill={R.murekkep}>
        <g transform={`rotate(${(aci / 2).toFixed(1)} ${px} ${py})`}>
          <polygon points="152,140 348,122 332,154 152,154" />
        </g>
        <g transform={`rotate(${(-aci / 2).toFixed(1)} ${px} ${py})`}>
          <polygon points="152,140 348,158 332,126 152,126" />
        </g>
      </g>
      {/* Koyu makas konturları için arkada tek parça kalın kâğıt dış kontur */}
      <g stroke={R.kagit} strokeLinecap="round" strokeLinejoin="round">
        <g transform={`rotate(${(aci / 2).toFixed(1)} ${px} ${py})`}>
          <polygon points="152,140 348,122 332,154 152,154" fill={R.kagit} strokeWidth={KONTUR + 18} />
          <path d="M 164 142 L 108 112" fill="none" strokeWidth={38} />
          <ellipse cx={76} cy={94} rx={38} ry={27} fill="none" strokeWidth={42} />
        </g>
        <g transform={`rotate(${(-aci / 2).toFixed(1)} ${px} ${py})`}>
          <polygon points="152,140 348,158 332,126 152,126" fill={R.kagit} strokeWidth={KONTUR + 18} />
          <path d="M 164 138 L 108 168" fill="none" strokeWidth={38} />
          <ellipse cx={76} cy={186} rx={38} ry={27} fill="none" strokeWidth={42} />
        </g>
      </g>
      {/* Alt bıçak + üst halka */}
      <g transform={`rotate(${(aci / 2).toFixed(1)} ${px} ${py})`}>
        <polygon points="152,140 348,122 332,154 152,154" fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
        <path d="M 164 142 L 108 112" stroke={R.murekkep} strokeWidth={20} strokeLinecap="round" />
        <path d="M 164 142 L 108 112" stroke={vt.koyu} strokeWidth={8} strokeLinecap="round" />
        <ellipse cx={76} cy={94} rx={38} ry={27} fill="none" stroke={R.murekkep} strokeWidth={24} />
        <ellipse cx={76} cy={94} rx={38} ry={27} fill="none" stroke={vt.koyu} strokeWidth={11} />
      </g>
      {/* Üst bıçak + alt halka */}
      <g transform={`rotate(${(-aci / 2).toFixed(1)} ${px} ${py})`}>
        <polygon points="152,140 348,158 332,126 152,126" fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
        <path d="M 164 138 L 108 168" stroke={R.murekkep} strokeWidth={20} strokeLinecap="round" />
        <path d="M 164 138 L 108 168" stroke={vurgu} strokeWidth={8} strokeLinecap="round" />
        <ellipse cx={76} cy={186} rx={38} ry={27} fill="none" stroke={R.murekkep} strokeWidth={24} />
        <ellipse cx={76} cy={186} rx={38} ry={27} fill="none" stroke={vurgu} strokeWidth={11} />
      </g>
      {/* Orta eksen vidası */}
      <circle cx={px} cy={py} r={14} fill={R.murekkep} />
      <circle cx={px} cy={py} r={5} fill={R.kagit} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 19. Kitap
// ---------------------------------------------------------------------------
export type KitapProps = NesneOrtak & {baslik?: string};

/** Ciltli kitap. p: kapağın açılması (0 kapalı, 1 açık). */
export const Kitap: React.FC<KitapProps> = ({
  genislik = 340,
  vurgu = R.mavi,
  p = 1,
  baslik,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const cos = Math.cos(k * Math.PI);
  const kayX = karis(-76, 0, k);
  const sirtX = 200;

  return (
    <Tuval g={genislik} vb={[400, 320]} style={style}>
      <g transform={`translate(${kayX.toFixed(1)} 0)`}>
        {/* Sağ kapak + sayfa bloğu (her zaman görünür) */}
        <rect x={sirtX + 6} y={48} width={174} height={238} fill={R.murekkep} />
        <rect x={sirtX - 4} y={36} width={174} height={238} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
        {/* Katmanlı sağ sayfalar */}
        <rect x={sirtX} y={50} width={156} height={212} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
        <rect x={sirtX} y={44} width={150} height={212} fill={R.kagit} stroke={R.murekkep} strokeWidth={6} />
        {/* Sağ sayfa satırları ve başlık */}
        {baslik ? (
          <SigYazi metin={baslik} x={sirtX + 75} y={96} maxW={122} maxFont={28} minFont={14} fill={R.murekkep} />
        ) : (
          <rect x={sirtX + 24} y={80} width={98} height={14} fill={vurgu} />
        )}
        {[134, 158, 182, 206].map((y, i) => (
          <rect key={y} x={sirtX + 22} y={y} width={i === 3 ? 72 : 106} height={10} fill={TON.kagitGolge} />
        ))}
        {/* Kitap ayracı kurdelesi */}
        <polygon points="304,256 326,256 326,304 315,292 304,304" fill={vurgu} stroke={R.murekkep} strokeWidth={5} />

        {/* Açılan ön kapak (p<=0.5 sağda kapalı; p>0.5 sola açılmış) */}
        {cos >= 0 ? (
          <g transform={`translate(${sirtX} 0) scale(${Math.max(0.06, cos).toFixed(3)} 1) translate(${-sirtX} 0)`}>
            <rect x={sirtX - 4} y={36} width={174} height={238} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
            <rect x={sirtX - 4} y={36} width={28} height={238} fill={vt.koyu} stroke={R.murekkep} strokeWidth={7} />
            <rect x={sirtX + 38} y={62} width={114} height={186} fill="none" stroke={vt.ustu} strokeWidth={5} />
            {baslik ? (
              <SigYazi metin={baslik} x={sirtX + 95} y={132} maxW={96} maxFont={28} minFont={14} fill={vt.ustu} />
            ) : (
              <g>
                <rect x={sirtX + 56} y={114} width={78} height={14} fill={vt.ustu} />
                <rect x={sirtX + 68} y={140} width={54} height={10} fill={vt.ustu} />
              </g>
            )}
          </g>
        ) : (
          <g transform={`translate(${sirtX} 0) scale(${Math.max(0.06, -cos).toFixed(3)} 1) translate(${-sirtX} 0)`}>
            <rect x={sirtX - 160} y={48} width={170} height={238} fill={R.murekkep} />
            <rect x={sirtX - 170} y={36} width={174} height={238} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
            <rect x={sirtX - 156} y={50} width={156} height={212} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
            <rect x={sirtX - 150} y={44} width={150} height={212} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={6} />
            {[88, 114, 140, 166, 192].map((y, i) => (
              <rect key={y} x={sirtX - 128} y={y} width={i === 4 ? 70 : 106} height={10} fill={TON.kagitGolge} />
            ))}
          </g>
        )}
        {/* Sırt çizgisi */}
        <line x1={sirtX} y1={36} x2={sirtX} y2={274} stroke={R.murekkep} strokeWidth={8} />
      </g>
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 20. Kavanoz
// ---------------------------------------------------------------------------
export type KavanozProps = NesneOrtak & {metin?: string};

/** Laboratuvar şişesi / kavanoz. */
export const Kavanoz: React.FC<KavanozProps> = ({
  genislik = 230,
  vurgu = R.nane,
  metin,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const sise =
    'M 98 62 H 174 V 104 C 174 126 226 140 226 178 V 334 A 24 24 0 0 1 202 358 H 70 A 24 24 0 0 1 46 334 V 178 C 46 140 98 126 98 104 Z';
  return (
    <Tuval g={genislik} vb={[280, 380]} style={style}>
      {/* Sert gölge */}
      <path d={sise} fill={R.murekkep} transform="translate(12 12)" />
      {/* Mantar / kauçuk tıpa */}
      <polygon points="104,22 168,22 160,64 112,64" fill="none" stroke={R.kagit} strokeWidth={KONTUR + 4} />
      <polygon points="104,22 168,22 160,64 112,64" fill={TON.tenKoyu} stroke={R.murekkep} strokeWidth={KONTUR} />
      {/* Cam şişe gövdesi */}
      <path d={sise} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round" />
      {/* İçindeki sıvı */}
      <path
        d="M 52 216 H 220 V 334 A 18 18 0 0 1 202 352 H 70 A 18 18 0 0 1 52 334 Z"
        fill={vurgu}
      />
      <rect x={164} y={216} width={56} height={134} fill={vt.koyu} opacity={0.45} />
      <line x1={50} y1={216} x2={222} y2={216} stroke={R.murekkep} strokeWidth={6} />
      {/* Baloncuklar */}
      <circle cx={96} cy={312} r={9} fill={vt.acik} />
      <circle cx={176} cy={326} r={7} fill={vt.acik} />
      {/* Cam parlama şeridi */}
      <rect x={68} y={168} width={16} height={156} rx={6} fill={R.kagit} opacity={0.75} />
      {/* Ölçek çizgileri */}
      {[178, 200, 222, 244, 266].map((y, i) => (
        <line key={y} x1={i % 2 === 0 ? 194 : 204} y1={y} x2={220} y2={y} stroke={R.murekkep} strokeWidth={5} />
      ))}
      {/* Şişe boyun dudak halkası */}
      <rect x={86} y={56} width={100} height={18} rx={6} fill={R.kagit} stroke={R.murekkep} strokeWidth={8} />
      {/* Ön etiket (iki yanda >=%12 pay) */}
      <rect x={68} y={232} width={136} height={66} fill={R.kagit} stroke={R.murekkep} strokeWidth={7} />
      {metin ? (
        <SigYazi metin={metin} x={136} y={266} maxW={96} maxFont={26} minFont={12} fill={R.murekkep} />
      ) : (
        <g>
          <rect x={86} y={252} width={100} height={10} fill={R.murekkep} />
          <rect x={98} y={272} width={76} height={8} fill={TON.kagitGolge} />
        </g>
      )}
      <path d={sise} fill="none" stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round" />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 21. Ampul
// ---------------------------------------------------------------------------
export type AmpulProps = NesneOrtak;

/** Klasik ampul. p: yanma ve düz ışınların çıkması (0..1). */
export const Ampul: React.FC<AmpulProps> = ({
  genislik = 250,
  vurgu = R.sari,
  p = 1,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const yanik = k > 0.2;
  const cx = 158;
  const cy = 156;
  const camYol =
    'M 118 264 C 118 236 74 214 74 156 A 84 84 0 1 1 242 156 C 242 214 198 236 198 264 Z';
  const isinAcilari = [-150, -120, -90, -60, -30, 0, 180];

  return (
    <Tuval g={genislik} vb={[320, 380]} style={style}>
      {/* Düz ışık ışınları (p ile uzar) */}
      {k > 0.05 &&
        isinAcilari.map((aci) => {
          const rad = (aci * Math.PI) / 180;
          const r1 = 100;
          const r2 = r1 + karis(0, 36, k);
          const x1 = cx + Math.cos(rad) * r1;
          const y1 = cy + Math.sin(rad) * r1;
          const x2 = cx + Math.cos(rad) * r2;
          const y2 = cy + Math.sin(rad) * r2;
          return (
            <g key={aci}>
              <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={R.murekkep} strokeWidth={18} strokeLinecap="square" />
              <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={vurgu} strokeWidth={9} strokeLinecap="square" />
            </g>
          );
        })}
      {/* Sert gölge */}
      <path d={camYol} fill={R.murekkep} transform="translate(10 12)" />
      {/* Alt duy ve kontak ucu */}
      <polygon points="134,334 182,334 172,356 144,356" fill={R.komur} stroke={R.kagit} strokeWidth={4} />
      <polygon points="134,334 182,334 172,356 144,356" fill={R.komur} stroke={R.murekkep} strokeWidth={7} />
      {[264, 286, 308].map((y, i) => (
        <rect
          key={y}
          x={120 + i * 2}
          y={y}
          width={76 - i * 4}
          height={22}
          rx={6}
          fill={i % 2 === 0 ? TON.kagitKoyu : R.gri}
          stroke={R.murekkep}
          strokeWidth={7}
        />
      ))}
      {/* Cam küre */}
      <path
        d={camYol}
        fill={yanik ? vurgu : TON.kagitKoyu}
        stroke={R.murekkep}
        strokeWidth={KONTUR}
        strokeLinejoin="round"
      />
      {/* İç parlama kaması */}
      {yanik && <circle cx={cx - 14} cy={cy - 14} r={46} fill={vt.acik} />}
      <path d="M 102 146 A 56 56 0 0 1 146 98" fill="none" stroke={R.kagit} strokeWidth={12} strokeLinecap="round" />
      {/* Tel flaman */}
      <path
        d="M 138 262 V 196 L 148 178 L 158 196 L 168 178 L 178 196 V 262"
        fill="none"
        stroke={yanik ? vt.ustu : R.murekkep}
        strokeWidth={7}
        strokeLinejoin="miter"
      />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 22. Megafon
// ---------------------------------------------------------------------------
export type MegafonProps = NesneOrtak;

/** Ses dalgalı megafon. */
export const Megafon: React.FC<MegafonProps> = ({
  genislik = 330,
  vurgu = R.kirmizi,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const huni = '112,118 284,44 284,230 112,172';
  const sap = '118,174 166,184 148,262 102,254';

  return (
    <Tuval g={genislik} vb={[400, 300]} style={style}>
      {/* Sert gölge */}
      <g transform="translate(16 16)" fill={R.murekkep} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round">
        <polygon points={sap} />
        <rect x={36} y={114} width={82} height={62} rx={10} />
        <polygon points={huni} />
      </g>
      {/* Koyu parçalar için tek parça kalın kâğıt dış kontur */}
      <g fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 18} strokeLinejoin="round">
        <polygon points={sap} />
        <rect x={36} y={114} width={82} height={62} rx={10} />
        <polygon points={huni} />
        <ellipse cx={284} cy={137} rx={24} ry={93} />
      </g>
      {/* Kabza ve tetik */}
      <polygon points={sap} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round" />
      <rect x={156} y={196} width={18} height={24} rx={4} fill={vurgu} stroke={R.murekkep} strokeWidth={6} />
      {/* Arka mikrofon gövdesi */}
      <rect x={36} y={114} width={82} height={62} rx={10} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      <rect x={54} y={128} width={16} height={34} fill={TON.komurAcik} />
      {/* Ana konik huni */}
      <polygon points={huni} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
      <polygon points="114,148 280,158 280,224 114,168" fill={TON.kagitKoyu} />
      {/* Ön vurgu bileziği ve koyu ağız */}
      <polygon points="254,56 284,44 284,230 254,220" fill={vurgu} stroke={R.murekkep} strokeWidth={7} />
      <ellipse cx={284} cy={137} rx={24} ry={93} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      <ellipse cx={278} cy={137} rx={12} ry={34} fill={vt.acik} stroke={R.murekkep} strokeWidth={5} />
      {/* 3 düz geometrik ses dalgası */}
      {[
        {x1: 326, y1: 98, x2: 374, y2: 72},
        {x1: 332, y1: 138, x2: 384, y2: 138},
        {x1: 326, y1: 178, x2: 374, y2: 204},
      ].map((c, i) => (
        <g key={i}>
          <line x1={c.x1} y1={c.y1} x2={c.x2} y2={c.y2} stroke={R.murekkep} strokeWidth={18} strokeLinecap="square" />
          <line x1={c.x1} y1={c.y1} x2={c.x2} y2={c.y2} stroke={vurgu} strokeWidth={9} strokeLinecap="square" />
        </g>
      ))}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 23. FilmKamerasi
// ---------------------------------------------------------------------------
export type FilmKamerasiProps = NesneOrtak;

/** Çift makaralı eski film kamerası; t ile makaralar döner. */
export const FilmKamerasi: React.FC<FilmKamerasiProps> = ({
  genislik = 340,
  vurgu = R.kirmizi,
  t = 0,
  style,
}) => {
  const donus = t * 48;
  const lens = '294,190 378,154 378,284 294,250';
  const makaralar = [
    {cx: 112, cy: 90, r: 64},
    {cx: 242, cy: 96, r: 58},
  ];

  return (
    <Tuval g={genislik} vb={[420, 340]} style={style}>
      {/* Sert gölge */}
      <g transform="translate(18 18)" fill={R.murekkep} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="round">
        {makaralar.map((m, i) => (
          <circle key={i} cx={m.cx} cy={m.cy} r={m.r} />
        ))}
        <rect x={44} y={146} width={250} height={148} rx={14} />
        <polygon points={lens} />
      </g>
      {/* Koyu zemin için tek parça kalın kâğıt dış kontur */}
      <g fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 18} strokeLinejoin="round">
        {makaralar.map((m, i) => (
          <circle key={i} cx={m.cx} cy={m.cy} r={m.r} />
        ))}
        <rect x={44} y={146} width={250} height={148} rx={14} />
        <polygon points={lens} />
        <rect x={118} y={294} width={104} height={18} />
      </g>
      {/* Üst iki film makarası */}
      {makaralar.map((m, i) => (
        <g key={i} transform={`rotate(${(donus * (i === 0 ? 1 : -1.1)).toFixed(1)} ${m.cx} ${m.cy})`}>
          <circle cx={m.cx} cy={m.cy} r={m.r} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
          <circle cx={m.cx} cy={m.cy} r={m.r - 12} fill="none" stroke={TON.komurAcik} strokeWidth={6} />
          {[0, 120, 240].map((a) => {
            const rad = (a * Math.PI) / 180;
            return (
              <circle
                key={a}
                cx={m.cx + Math.cos(rad) * (m.r * 0.54)}
                cy={m.cy + Math.sin(rad) * (m.r * 0.54)}
                r={14}
                fill={R.kagit}
                stroke={R.murekkep}
                strokeWidth={5}
              />
            );
          })}
          <circle cx={m.cx} cy={m.cy} r={16} fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
        </g>
      ))}
      {/* Kamera gövdesi */}
      <rect x={44} y={146} width={250} height={148} rx={14} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      <rect x={68} y={170} width={168} height={100} fill={TON.komurAcik} stroke={R.murekkep} strokeWidth={6} />
      {/* Kayıt ışığı ve film şeridi çizgisi */}
      <circle cx={96} cy={196} r={12} fill={vurgu} />
      <rect x={122} y={188} width={92} height={14} fill={R.kagit} />
      <rect x={86} y={230} width={128} height={20} fill={R.murekkep} />
      {/* Geniş sinema objektifi */}
      <polygon points={lens} fill={TON.komurAcik} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
      <rect x={364} y={154} width={16} height={130} fill={vurgu} stroke={R.murekkep} strokeWidth={6} />
      {/* Alt tripod ayağı bağlantısı */}
      <rect x={118} y={294} width={104} height={18} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 24. Terazi
// ---------------------------------------------------------------------------
export type TeraziProps = NesneOrtak;

/** İki kefeli terazi. p: 0.5 denge (varsayılan), 0 sol ağır, 1 sağ ağır. */
export const Terazi: React.FC<TeraziProps> = ({
  genislik = 340,
  vurgu = R.sari,
  p = 0.5,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const aci = karis(-18, 18, k);
  const rad = (aci * Math.PI) / 180;
  const cx = 210;
  const cy = 96;
  const yarim = 132;
  const dx = Math.cos(rad) * yarim;
  const dy = Math.sin(rad) * yarim;
  const solX = cx - dx;
  const solY = cy - dy;
  const sagX = cx + dx;
  const sagY = cy + dy;
  const ipBoy = 108;

  const kefe = (x: number, y: number) => (
    <g>
      <line x1={x} y1={y} x2={x - 42} y2={y + ipBoy} stroke={R.murekkep} strokeWidth={6} />
      <line x1={x} y1={y} x2={x + 42} y2={y + ipBoy} stroke={R.murekkep} strokeWidth={6} />
      <path
        d={`M ${x - 54} ${y + ipBoy} H ${x + 54} A 54 34 0 0 1 ${x - 54} ${y + ipBoy} Z`}
        fill={R.murekkep}
        transform="translate(8 9)"
      />
      <path
        d={`M ${x - 54} ${y + ipBoy} H ${x + 54} A 54 34 0 0 1 ${x - 54} ${y + ipBoy} Z`}
        fill={vurgu}
        stroke={R.murekkep}
        strokeWidth={KONTUR}
        strokeLinejoin="miter"
      />
      <path
        d={`M ${x} ${y + ipBoy + 4} H ${x + 48} A 48 30 0 0 1 ${x} ${y + ipBoy + 30} Z`}
        fill={vt.koyu}
      />
    </g>
  );

  return (
    <Tuval g={genislik} vb={[420, 360]} style={style}>
      {/* Sert gölge */}
      <g transform="translate(14 14)" fill={R.murekkep} stroke={R.murekkep} strokeWidth={KONTUR}>
        <rect x={198} y={62} width={24} height={244} />
        <polygon points="116,330 140,298 280,298 304,330" />
      </g>
      {/* Koyu parçalar ve ipler için arkada tek parça kalın kâğıt dış kontur */}
      <g fill={R.kagit} stroke={R.kagit} strokeWidth={KONTUR + 18} strokeLinejoin="round" strokeLinecap="round">
        <rect x={198} y={56} width={24} height={244} />
        <polygon points="116,330 140,298 280,298 304,330" />
        <polygon points="196,62 210,34 224,62" />
        <line x1={solX} y1={solY} x2={sagX} y2={sagY} strokeWidth={36} strokeLinecap="square" />
        <line x1={solX} y1={solY} x2={solX - 42} y2={solY + ipBoy} strokeWidth={22} />
        <line x1={solX} y1={solY} x2={solX + 42} y2={solY + ipBoy} strokeWidth={22} />
        <line x1={sagX} y1={sagY} x2={sagX - 42} y2={sagY + ipBoy} strokeWidth={22} />
        <line x1={sagX} y1={sagY} x2={sagX + 42} y2={sagY + ipBoy} strokeWidth={22} />
      </g>
      {/* Merkez sütun ve kaide */}
      <rect x={198} y={56} width={24} height={244} fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      <polygon points="116,330 140,298 280,298 304,330" fill={R.komur} stroke={R.murekkep} strokeWidth={KONTUR} />
      <rect x={156} y={284} width={108} height={18} fill={vurgu} stroke={R.murekkep} strokeWidth={7} />
      {/* Eğilen terazi kolu */}
      <line x1={solX} y1={solY} x2={sagX} y2={sagY} stroke={R.murekkep} strokeWidth={18} strokeLinecap="square" />
      <line x1={solX} y1={solY} x2={sagX} y2={sagY} stroke={TON.kagitKoyu} strokeWidth={6} strokeLinecap="square" />
      {/* Kefeler */}
      {kefe(solX, solY)}
      {kefe(sagX, sagY)}
      {/* Tepe ekseni */}
      <polygon points="196,62 210,34 224,62" fill={vurgu} stroke={R.murekkep} strokeWidth={7} />
      <circle cx={cx} cy={cy} r={16} fill={vurgu} stroke={R.murekkep} strokeWidth={7} />
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 25. Harita
// ---------------------------------------------------------------------------
export type HaritaBolgesi = {ad: string; yol?: string; renk?: 'kagit' | 'vurgu' | 'gri'};
export type HaritaProps = NesneOrtak & {bolgeler: HaritaBolgesi[]};

type HazirParca = {yol: string; cx: number; cy: number; maxW: number};

const HARITA_HAZIR: Record<number, HazirParca[]> = {
  1: [
    {
      yol: 'M 76 92 L 154 44 L 256 36 L 348 56 L 414 114 L 392 184 L 412 244 L 332 292 L 228 298 L 128 282 L 54 236 L 42 158 Z',
      cx: 228,
      cy: 172,
      maxW: 250,
    },
  ],
  2: [
    {
      yol: 'M 76 92 L 154 44 L 226 38 L 244 108 L 212 174 L 236 240 L 218 296 L 128 282 L 54 236 L 42 158 Z',
      cx: 138,
      cy: 172,
      maxW: 134,
    },
    {
      yol: 'M 226 38 L 348 56 L 414 114 L 392 184 L 412 244 L 332 292 L 218 296 L 236 240 L 212 174 L 244 108 Z',
      cx: 318,
      cy: 172,
      maxW: 134,
    },
  ],
  3: [
    {
      yol: 'M 76 92 L 154 44 L 226 38 L 244 108 L 234 174 L 126 186 L 42 158 Z',
      cx: 148,
      cy: 118,
      maxW: 130,
    },
    {
      yol: 'M 226 38 L 348 56 L 414 114 L 392 184 L 318 166 L 234 174 L 244 108 Z',
      cx: 320,
      cy: 116,
      maxW: 124,
    },
    {
      yol: 'M 42 158 L 126 186 L 234 174 L 318 166 L 392 184 L 412 244 L 332 292 L 228 298 L 128 282 L 54 236 Z',
      cx: 228,
      cy: 236,
      maxW: 220,
    },
  ],
  4: [
    {
      yol: 'M 76 92 L 154 44 L 226 38 L 244 108 L 234 174 L 126 186 L 42 158 Z',
      cx: 148,
      cy: 118,
      maxW: 128,
    },
    {
      yol: 'M 226 38 L 348 56 L 414 114 L 392 184 L 318 166 L 234 174 L 244 108 Z',
      cx: 320,
      cy: 116,
      maxW: 122,
    },
    {
      yol: 'M 42 158 L 126 186 L 234 174 L 216 236 L 228 298 L 128 282 L 54 236 Z',
      cx: 138,
      cy: 232,
      maxW: 126,
    },
    {
      yol: 'M 234 174 L 318 166 L 392 184 L 412 244 L 332 292 L 228 298 L 216 236 Z',
      cx: 316,
      cy: 234,
      maxW: 128,
    },
  ],
};

const yolMerkez = (yol: string): {cx: number; cy: number; maxW: number} => {
  const sayilar = yol.match(/-?\d+(?:\.\d+)?/g)?.map(Number) ?? [];
  if (sayilar.length < 4) return {cx: 230, cy: 170, maxW: 150};
  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  for (let i = 0; i + 1 < sayilar.length; i += 2) {
    const x = sayilar[i];
    const y = sayilar[i + 1];
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  return {
    cx: (minX + maxX) / 2,
    cy: (minY + maxY) / 2,
    maxW: Math.max(56, (maxX - minX) * 0.7),
  };
};

/** Düz kesme kâğıt parçalı harita. p: bölgelerin tek tek oturması (0..1). */
export const Harita: React.FC<HaritaProps> = ({
  genislik = 380,
  vurgu = R.kirmizi,
  p = 1,
  bolgeler,
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const n = bolgeler.length;
  const hazir = HARITA_HAZIR[Math.min(4, Math.max(1, n))] ?? HARITA_HAZIR[4];

  const parcalar = bolgeler.map((b, i) => {
    if (b.yol) {
      const m = yolMerkez(b.yol);
      return {...b, yol: b.yol, cx: m.cx, cy: m.cy, maxW: m.maxW};
    }
    if (n <= 4) {
      const h = hazir[i];
      return {...b, yol: h.yol, cx: h.cx, cy: h.cy, maxW: h.maxW};
    }
    // 4'ten fazla hazır parça istenirse ızgara kesim
    const sutun = Math.ceil(Math.sqrt(n));
    const satir = Math.ceil(n / sutun);
    const col = i % sutun;
    const row = Math.floor(i / sutun);
    const w = 360 / sutun;
    const h = 250 / satir;
    const x = 44 + col * w;
    const y = 38 + row * h;
    return {
      ...b,
      yol: `M ${x} ${y} L ${x + w} ${y} L ${x + w} ${y + h} L ${x} ${y + h} Z`,
      cx: x + w / 2,
      cy: y + h / 2,
      maxW: w * 0.78,
    };
  });

  return (
    <Tuval g={genislik} vb={[460, 340]} style={style}>
      {/* Önce tüm parçaların sert gölgeleri */}
      {parcalar.map((b, i) => {
        const bas = n <= 1 ? 0 : (i / n) * 0.52;
        const pi = ilerle(k, bas, 0.48, E.cikis);
        if (pi <= 0.01) return null;
        const dy = karis(-26, 0, pi);
        return (
          <path
            key={`g-${i}`}
            d={b.yol}
            fill={R.murekkep}
            transform={`translate(12 ${(14 + dy).toFixed(1)})`}
            opacity={Math.min(1, pi * 3)}
          />
        );
      })}
      {/* Bölgeler */}
      {parcalar.map((b, i) => {
        const bas = n <= 1 ? 0 : (i / n) * 0.52;
        const pi = ilerle(k, bas, 0.48, E.cikis);
        if (pi <= 0.01) return null;
        const dy = karis(-26, 0, pi);
        const dolgu =
          b.renk === 'vurgu' ? vurgu : b.renk === 'gri' ? R.gri : R.kagit;
        const yaziRenk = b.renk === 'vurgu' ? vt.ustu : R.murekkep;
        return (
          <g
            key={`b-${i}`}
            transform={`translate(0 ${dy.toFixed(1)})`}
            opacity={Math.min(1, pi * 3)}
          >
            <path d={b.yol} fill={dolgu} stroke={R.murekkep} strokeWidth={KONTUR} strokeLinejoin="miter" />
            <SigYazi
              metin={b.ad}
              x={b.cx}
              y={b.cy}
              maxW={b.maxW}
              maxFont={30}
              minFont={13}
              fill={yaziRenk}
            />
          </g>
        );
      })}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 26. Igne
// ---------------------------------------------------------------------------
export type IgneProps = NesneOrtak;

/** Harita raptiyesi. */
export const Igne: React.FC<IgneProps> = ({
  genislik = 180,
  vurgu = R.kirmizi,
  style,
}) => {
  const vt = vurguTon(vurgu);
  return (
    <Tuval g={genislik} vb={[240, 320]} style={style}>
      {/* İğnenin ucundan başlayan ince eğik düz gölge */}
      <polygon points="102,294 210,264 212,272 102,298" fill={R.murekkep} />
      <g transform="rotate(10 102 294)">
        {/* Sivri metal iğne */}
        <polygon points="94,188 110,188 102,294" fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={7} strokeLinejoin="miter" />
        {/* Raptiye başı sert gölge */}
        <g transform="translate(10 10)" fill={R.murekkep}>
          <rect x={42} y={148} width={120} height={42} rx={12} />
          <polygon points="64,78 140,78 130,150 74,150" />
          <rect x={48} y={38} width={108} height={42} rx={12} />
        </g>
        {/* Alt taban diski */}
        <rect x={42} y={148} width={120} height={42} rx={12} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
        <rect x={116} y={152} width={42} height={34} rx={8} fill={vt.koyu} />
        {/* İnce bel gövdesi */}
        <polygon points="64,78 140,78 130,150 74,150" fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
        <polygon points="108,82 136,82 126,146 108,146" fill={vt.koyu} />
        <polygon points="74,82 90,82 86,146 78,146" fill={vt.acik} />
        {/* Üst düz başlık */}
        <rect x={48} y={38} width={108} height={42} rx={12} fill={vurgu} stroke={R.murekkep} strokeWidth={KONTUR} />
        <rect x={60} y={48} width={50} height={10} rx={4} fill={vt.acik} />
      </g>
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 27. Ok
// ---------------------------------------------------------------------------
export type OkProps = NesneOrtak & {tur?: 'duz' | 'kivrik'};

/** Yön oku (düz veya kıvrık). p: çizilme (0..1). */
export const Ok: React.FC<OkProps> = ({
  genislik = 300,
  vurgu = R.kirmizi,
  p = 1,
  tur = 'duz',
  style,
}) => {
  const k = sinir(p);
  const govdeP = ilerle(k, 0, 0.72, E.cikis);
  const ucP = ilerle(k, 0.62, 0.38, E.cikis);

  const govdeYol = tur === 'kivrik' ? 'M 36 154 Q 178 16 338 98' : 'M 28 98 L 336 98';
  const ucYol =
    tur === 'kivrik'
      ? 'M 294 56 L 344 102 L 284 128'
      : 'M 280 48 L 344 98 L 280 148';

  const ciz = (yol: string, ilerleme: number, kalin: number, ic: number) => {
    if (ilerleme <= 0.005) return null;
    const off = (1 - ilerleme) * 100;
    return (
      <g>
        <path
          d={yol}
          pathLength={100}
          fill="none"
          stroke={R.murekkep}
          strokeWidth={kalin}
          strokeLinecap="square"
          strokeLinejoin="miter"
          strokeDasharray={100}
          strokeDashoffset={off}
          transform="translate(8 10)"
        />
        <path
          d={yol}
          pathLength={100}
          fill="none"
          stroke={R.murekkep}
          strokeWidth={kalin}
          strokeLinecap="square"
          strokeLinejoin="miter"
          strokeDasharray={100}
          strokeDashoffset={off}
        />
        <path
          d={yol}
          pathLength={100}
          fill="none"
          stroke={vurgu}
          strokeWidth={ic}
          strokeLinecap="square"
          strokeLinejoin="miter"
          strokeDasharray={100}
          strokeDashoffset={off}
        />
      </g>
    );
  };

  return (
    <Tuval g={genislik} vb={[400, 200]} style={style}>
      {ciz(govdeYol, govdeP, 26, 12)}
      {ciz(ucYol, ucP, 26, 12)}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 28. Carpi
// ---------------------------------------------------------------------------
export type CarpiProps = NesneOrtak;

/** İki darbede çizilen çarpı işareti. p: çizilme (0..1). */
export const Carpi: React.FC<CarpiProps> = ({
  genislik = 200,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const p1 = ilerle(k, 0, 0.5, E.cikis);
  const p2 = ilerle(k, 0.5, 0.5, E.cikis);

  const darbe = (d: string, pr: number) => {
    if (pr <= 0.005) return null;
    const off = (1 - pr) * 100;
    return (
      <g>
        <path d={d} pathLength={100} fill="none" stroke={R.murekkep} strokeWidth={36} strokeLinecap="square" strokeDasharray={100} strokeDashoffset={off} transform="translate(10 12)" />
        <path d={d} pathLength={100} fill="none" stroke={R.murekkep} strokeWidth={36} strokeLinecap="square" strokeDasharray={100} strokeDashoffset={off} />
        <path d={d} pathLength={100} fill="none" stroke={vurgu} strokeWidth={18} strokeLinecap="square" strokeDasharray={100} strokeDashoffset={off} />
      </g>
    );
  };

  return (
    <Tuval g={genislik} vb={[260, 260]} style={style}>
      {darbe('M 46 46 L 208 208', p1)}
      {darbe('M 208 46 L 46 208', p2)}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 29. Daire
// ---------------------------------------------------------------------------
export type DaireProps = NesneOrtak;

/** Elle çizilmiş hissi veren işaret halkası. p: çizilme (0..1). */
export const Daire: React.FC<DaireProps> = ({
  genislik = 280,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const off = (1 - k) * 100;
  const halka =
    'M 122 36 C 218 18 312 62 308 124 C 304 188 228 218 140 208 C 52 198 22 152 34 96 C 46 44 128 22 204 42';

  return (
    <Tuval g={genislik} vb={[340, 240]} style={style}>
      {k > 0.005 && (
        <g>
          <path
            d={halka}
            pathLength={100}
            fill="none"
            stroke={R.murekkep}
            strokeWidth={22}
            strokeLinecap="round"
            strokeDasharray={100}
            strokeDashoffset={off}
            transform="translate(8 10)"
          />
          <path
            d={halka}
            pathLength={100}
            fill="none"
            stroke={R.murekkep}
            strokeWidth={22}
            strokeLinecap="round"
            strokeDasharray={100}
            strokeDashoffset={off}
          />
          <path
            d={halka}
            pathLength={100}
            fill="none"
            stroke={vurgu}
            strokeWidth={11}
            strokeLinecap="round"
            strokeDasharray={100}
            strokeDashoffset={off}
          />
        </g>
      )}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 30. UstuneCizgi
// ---------------------------------------------------------------------------
export type UstuneCizgiProps = NesneOrtak;

/** Yazı üstü karalama çizgisi. p: çizilme (0..1). */
export const UstuneCizgi: React.FC<UstuneCizgiProps> = ({
  genislik = 320,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const off = (1 - k) * 100;
  const yol = 'M 24 98 L 386 30 L 48 76 L 390 100';

  return (
    <Tuval g={genislik} vb={[420, 140]} style={style}>
      {k > 0.005 && (
        <g>
          <path
            d={yol}
            pathLength={100}
            fill="none"
            stroke={R.murekkep}
            strokeWidth={24}
            strokeLinecap="square"
            strokeLinejoin="miter"
            strokeDasharray={100}
            strokeDashoffset={off}
            transform="translate(7 9)"
          />
          <path
            d={yol}
            pathLength={100}
            fill="none"
            stroke={R.murekkep}
            strokeWidth={24}
            strokeLinecap="square"
            strokeLinejoin="miter"
            strokeDasharray={100}
            strokeDashoffset={off}
          />
          <path
            d={yol}
            pathLength={100}
            fill="none"
            stroke={vurgu}
            strokeWidth={12}
            strokeLinecap="square"
            strokeLinejoin="miter"
            strokeDasharray={100}
            strokeDashoffset={off}
          />
        </g>
      )}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// 31. Grafik
// ---------------------------------------------------------------------------
export type GrafikProps = NesneOrtak & {deger: number[]; tur?: 'cizgi' | 'cubuk'};

/** Eksenli çizgi veya çubuk grafik; p ile çizilir, son değer vurgulanır. */
export const Grafik: React.FC<GrafikProps> = ({
  genislik = 360,
  vurgu = R.kirmizi,
  p = 1,
  deger,
  tur = 'cizgi',
  style,
}) => {
  const vt = vurguTon(vurgu);
  const k = sinir(p);
  const veri = deger.length > 0 ? deger : [0];
  const n = veri.length;
  const minV = Math.min(0, ...veri);
  const maxV = Math.max(...veri);
  const aralik = maxV - minV || 1;

  const sol = 72;
  const sag = 384;
  const ust = 46;
  const alt = 250;
  const icW = sag - sol;
  const icH = alt - ust;
  const yCevir = (v: number) => alt - ((v - minV) / aralik) * icH;
  const tabanY = yCevir(Math.max(0, minV));

  const noktalar = veri.map((v, i) => ({
    x: n === 1 ? sol + icW / 2 : sol + 22 + (i / (n - 1)) * (icW - 44),
    y: yCevir(v),
  }));
  const cizgiYol = noktalar
    .map((pt, i) => `${i === 0 ? 'M' : 'L'} ${pt.x.toFixed(1)} ${pt.y.toFixed(1)}`)
    .join(' ');

  return (
    <Tuval g={genislik} vb={[440, 320]} style={style}>
      {/* Kâğıt levha sert gölgesi */}
      <rect x={26} y={26} width={398} height={278} fill={R.murekkep} />
      {/* Kâğıt renkli, mürekkep konturlu grafik levhası */}
      <rect x={12} y={12} width={398} height={278} fill={R.kagit} stroke={R.murekkep} strokeWidth={KONTUR} />
      <rect x={sol} y={ust} width={icW} height={icH} fill={TON.kagitAcik} />

      {/* Yatay kılavuz çizgileri */}
      {[0.25, 0.5, 0.75, 1].map((o) => {
        const y = alt - o * icH;
        return (
          <line
            key={o}
            x1={sol}
            y1={y}
            x2={sag}
            y2={y}
            stroke={TON.kagitGolge}
            strokeWidth={3.5}
            strokeDasharray="10 8"
          />
        );
      })}

      {/* ÇUBUK GRAFİK */}
      {tur === 'cubuk' &&
        veri.map((v, i) => {
          const bas = n <= 1 ? 0 : (i / n) * 0.45;
          const pi = ilerle(k, bas, 0.55, E.cikis);
          const slotW = (icW - 20) / n;
          const barW = Math.max(16, Math.min(54, slotW * 0.66));
          const x = sol + 10 + i * slotW + (slotW - barW) / 2;
          const hedefY = yCevir(v);
          const ustY = karis(tabanY, Math.min(tabanY, hedefY), pi);
          const altY = karis(tabanY, Math.max(tabanY, hedefY), pi);
          const h = Math.max(4, altY - ustY);
          const son = i === n - 1;
          return (
            <g key={i}>
              <rect x={x + 6} y={ustY + 6} width={barW} height={h} fill={R.murekkep} />
              <rect
                x={x}
                y={ustY}
                width={barW}
                height={h}
                fill={son ? vurgu : TON.kagitKoyu}
                stroke={R.murekkep}
                strokeWidth={7}
              />
              <rect
                x={x + barW * 0.68}
                y={ustY + 3}
                width={Math.max(4, barW * 0.28)}
                height={Math.max(0, h - 6)}
                fill={son ? vt.koyu : TON.kagitGolge}
              />
            </g>
          );
        })}

      {/* ÇİZGİ GRAFİK */}
      {tur === 'cizgi' && k > 0.005 && (
        <g>
          {n > 1 && (
            <>
              <path
                d={cizgiYol}
                pathLength={100}
                fill="none"
                stroke={TON.kagitGolge}
                strokeWidth={11}
                strokeLinecap="square"
                strokeLinejoin="miter"
                strokeDasharray={100}
                strokeDashoffset={(1 - k) * 100}
                transform="translate(5 7)"
              />
              <path
                d={cizgiYol}
                pathLength={100}
                fill="none"
                stroke={R.murekkep}
                strokeWidth={11}
                strokeLinecap="square"
                strokeLinejoin="miter"
                strokeDasharray={100}
                strokeDashoffset={(1 - k) * 100}
              />
            </>
          )}
          {/* Veri noktaları */}
          {noktalar.map((pt, i) => {
            const esik = n <= 1 ? 0 : i / (n - 1);
            if (k < esik - 0.01) return null;
            const son = i === n - 1;
            return (
              <g key={i}>
                {son && (
                  <line
                    x1={pt.x}
                    y1={pt.y + 17}
                    x2={pt.x}
                    y2={alt}
                    stroke={vurgu}
                    strokeWidth={5}
                    strokeDasharray="8 7"
                  />
                )}
                <circle
                  cx={pt.x}
                  cy={pt.y}
                  r={son ? 16 : 9}
                  fill={son ? vurgu : R.kagit}
                  stroke={R.murekkep}
                  strokeWidth={son ? 7 : 6}
                />
              </g>
            );
          })}
        </g>
      )}

      {/* L-eksen ve Y çentikleri */}
      <path d={`M ${sol} ${ust - 10} V ${alt} H ${sag + 8}`} fill="none" stroke={R.murekkep} strokeWidth={KONTUR} strokeLinecap="square" />
      {[0.25, 0.5, 0.75, 1].map((o) => {
        const y = alt - o * icH;
        return <line key={o} x1={sol - 12} y1={y} x2={sol} y2={y} stroke={R.murekkep} strokeWidth={6} />;
      })}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// Katalog Kaydı (31 nesne)
// ---------------------------------------------------------------------------
// ---------------------------------------------------------------------------
// Arma
// ---------------------------------------------------------------------------
export type ArmaProps = NesneOrtak & {p?: number};

const AHSAP = {govde: '#8A5A33', koyu: '#5E3A1F', acik: '#B98552'} as const;

/** Oyma ahşap kartal arması; p=0 bütün, p=1 ikiye ayrılır ve içindeki mikrofon görünür. */
export const Arma: React.FC<ArmaProps> = ({genislik = 420, vurgu = R.kirmizi, p = 0, style}) => {
  const id = useId();
  const k = sinir(p);
  const kanat = '204,196 150,150 96,132 46,138 92,166 52,176 100,196 66,212 116,224 90,246 140,246 196,262';
  const govde = (
    <g>
      <circle cx={220} cy={220} r={196} fill={AHSAP.govde} stroke={R.murekkep} strokeWidth={KONTUR} />
      <circle cx={220} cy={220} r={166} fill="none" stroke={AHSAP.koyu} strokeWidth={14} />
      <circle cx={220} cy={220} r={182} fill="none" stroke={AHSAP.acik} strokeWidth={6} strokeDasharray="4 18" />
      <g fill={AHSAP.acik} stroke={R.murekkep} strokeWidth={8} strokeLinejoin="round">
        <polygon points={kanat} />
        <polygon points={kanat} transform="translate(440 0) scale(-1 1)" />
        <polygon points="196,282 170,344 204,326 220,356 236,326 270,344 244,282" />
        <polygon points="194,182 200,128 222,108 256,112 274,134 244,132 236,142 246,182" />
      </g>
      <circle cx={232} cy={126} r={6} fill={R.murekkep} />
      <polygon points="256,112 290,126 264,138 252,134" fill="#E0B04A" stroke={R.murekkep} strokeWidth={6} />
      <path d="M 180 184 H 260 V 244 Q 260 282 220 300 Q 180 282 180 244 Z" fill={R.kagit} stroke={R.murekkep} strokeWidth={8} />
      <path d="M 196 214 V 278 M 220 214 V 292 M 244 214 V 278" stroke={vurgu} strokeWidth={12} />
      <rect x={180} y={184} width={80} height={28} fill={R.komur} />
      {[140, 180, 220, 260, 300].map((x, i) => (
        <circle key={x} cx={x} cy={[88, 72, 66, 72, 88][i]} r={7} fill={R.kagit} />
      ))}
    </g>
  );
  return (
    <Tuval g={genislik} vb={[440, 440]} style={style}>
      <clipPath id={`${id}ust`}>
        <rect x={0} y={0} width={440} height={224} />
      </clipPath>
      <clipPath id={`${id}alt`}>
        <rect x={0} y={224} width={440} height={216} />
      </clipPath>
      <circle cx={236} cy={236} r={196} fill={R.murekkep} opacity={1 - k} />
      {k > 0 && (
        <g opacity={k}>
          <rect x={120} y={190} width={200} height={70} rx={35} fill={R.komur} stroke={R.kagit} strokeWidth={8} />
          <circle cx={164} cy={225} r={22} fill={vurgu} stroke={R.kagit} strokeWidth={6} />
          <path d="M 190 225 H 392" stroke={R.kagit} strokeWidth={10} strokeLinecap="round" />
        </g>
      )}
      <g transform={`translate(0 ${(-90 * k).toFixed(1)})`} clipPath={k > 0 ? `url(#${id}ust)` : undefined}>
        {govde}
      </g>
      {k > 0 && (
        <g transform={`translate(0 ${(90 * k).toFixed(1)})`} clipPath={`url(#${id}alt)`}>
          {govde}
        </g>
      )}
    </Tuval>
  );
};

// ---------------------------------------------------------------------------
// Parmaklik
// ---------------------------------------------------------------------------
export type ParmaklikProps = NesneOrtak & {p?: number};

/** Hapishane parmaklığı; arkasındaki nesne görünür. p: yukarıdan inme (0..1). */
export const Parmaklik: React.FC<ParmaklikProps> = ({genislik = 420, vurgu = R.kirmizi, p = 1, style}) => {
  const k = sinir(p);
  return (
    <Tuval g={genislik} vb={[640, 660]} style={style}>
      <g transform={`translate(0 ${(-660 * (1 - k)).toFixed(1)})`} opacity={Math.min(1, k * 5)}>
        {[40, 152, 264, 376, 488, 600].map((x) => (
          <g key={x}>
            <rect x={x - 17} y={14} width={34} height={632} rx={17} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={KONTUR} />
            <rect x={x - 9} y={30} width={8} height={600} rx={4} fill={R.kagit} />
          </g>
        ))}
        {[70, 560].map((y) => (
          <g key={y}>
            <rect x={8} y={y} width={624} height={40} rx={8} fill={R.komur} stroke={R.kagit} strokeWidth={6} />
            {[40, 152, 264, 376, 488, 600].map((x) => (
              <circle key={x} cx={x} cy={y + 20} r={8} fill={vurgu} />
            ))}
          </g>
        ))}
      </g>
    </Tuval>
  );
};

export const ESYA: Record<string, NesneKaydi> = {
  Banknot: {
    Bilesen: Banknot,
    oran: 460 / 260,
    aciklama: 'Kesme kâğıt banknot; değer ve isteğe bağlı para birimi taşır.',
    ozellikler: {
      deger: 'Banknot üstündeki sayı veya değer metni',
      birim: 'İsteğe bağlı para birimi simgesi (örn. ₺, $)',
    },
    ornekler: [
      {deger: '100', birim: '₺'},
      {deger: '1', birim: '$'},
    ],
  },
  ParaDestesi: {
    Bilesen: ParaDestesi,
    oran: 460 / 340,
    aciklama: 'Bantlı para destesi; p ile yükselir.',
    ozellikler: {
      deger: 'İsteğe bağlı kuşak bandı yazısı',
    },
    ornekler: [{deger: '100'}, {}],
  },
  MadeniPara: {
    Bilesen: MadeniPara,
    oran: 300 / 300,
    aciklama: 'Tırtıklı madeni para; p ile dönerek yüzünü çevirir.',
    ozellikler: {
      isaret: 'İsteğe bağlı ön yüz simgesi',
    },
    ornekler: [{isaret: '1'}, {isaret: '₺', p: 0.65}],
  },
  FiyatEtiketi: {
    Bilesen: FiyatEtiketi,
    oran: 420 / 250,
    aciklama: 'İpli karton fiyat etiketi.',
    ozellikler: {
      metin: 'Etiket üstündeki fiyat veya kısa metin',
    },
    ornekler: [{metin: '50 ₺'}, {metin: 'İNDİRİM'}],
  },
  Bilet: {
    Bilesen: Bilet,
    oran: 480 / 250,
    aciklama: 'Çentikli bilet; p ile sağ koçan kopar.',
    ozellikler: {
      metin: 'İsteğe bağlı bilet yazısı',
    },
    ornekler: [{metin: 'GİRİŞ', p: 1}, {metin: 'GİRİŞ', p: 0}],
  },
  Bina: {
    Bilesen: Bina,
    oran: 420 / 380,
    aciklama: 'Tabelasız ilk bakışta tanınan 6 bina türü.',
    ozellikler: {
      tur: "'banka' | 'hastane' | 'fabrika' | 'ev' | 'okul' | 'mahkeme'",
    },
    ornekler: [
      {tur: 'banka'},
      {tur: 'hastane'},
      {tur: 'fabrika'},
      {tur: 'ev'},
      {tur: 'okul'},
      {tur: 'mahkeme'},
    ],
  },
  SehirSilueti: {
    Bilesen: SehirSilueti,
    oran: 640 / 300,
    aciklama: 'Yatay şehir ufku; tohumlu ışıklı pencereler.',
    ozellikler: {},
    ornekler: [{}],
  },
  Kapi: {
    Bilesen: Kapi,
    oran: 340 / 420,
    aciklama: 'Açılan ev, hastane veya kasa kapısı; p ile açılır.',
    ozellikler: {
      tur: "'ev' | 'hastane' | 'kasa' (varsayılan 'ev')",
    },
    ornekler: [
      {tur: 'ev', p: 1},
      {tur: 'hastane', p: 1},
      {tur: 'kasa', p: 0},
      {tur: 'kasa', p: 1},
    ],
  },
  Telefon: {
    Bilesen: Telefon,
    oran: 240 / 420,
    aciklama: 'Akıllı telefon; isteğe bağlı metin ekranda görünür.',
    ozellikler: {
      metin: 'İsteğe bağlı ekran metni',
    },
    ornekler: [{metin: 'MESAJ'}, {}],
  },
  Ekran: {
    Bilesen: Ekran,
    oran: 440 / 360,
    aciklama: 'Bilgisayar monitörü; isteğe bağlı metin ekranda görünür.',
    ozellikler: {
      metin: 'İsteğe bağlı ekran metni',
    },
    ornekler: [{metin: 'RAPOR'}, {}],
  },
  Sunucu: {
    Bilesen: Sunucu,
    oran: 280 / 440,
    aciklama: 'Işıklı sunucu rafı; durum ışıkları t ile yanıp söner.',
    ozellikler: {},
    ornekler: [{t: 0}, {t: 1.4}],
  },
  EskiTelefon: {
    Bilesen: EskiTelefon,
    oran: 380 / 340,
    aciklama: 'Çevirmeli, ahizeli klasik masa telefonu.',
    ozellikler: {},
    ornekler: [{}],
  },
  Saat: {
    Bilesen: Saat,
    oran: 320 / 320,
    aciklama: 'Duvar saati; t ile saniye ibresi döner.',
    ozellikler: {
      saat: 'Akrep saati (varsayılan 10)',
      dakika: 'Yelkovan dakikası (varsayılan 10)',
    },
    ornekler: [{saat: 10, dakika: 10, t: 15}, {saat: 3, dakika: 45, t: 0}],
  },
  KumSaati: {
    Bilesen: KumSaati,
    oran: 280 / 380,
    aciklama: 'Kum saati; p ile kum üstten alta akar.',
    ozellikler: {},
    ornekler: [{p: 0.45}, {p: 1}],
  },
  Arma: {
    Bilesen: Arma,
    oran: 440 / 440,
    aciklama: 'Oyma ahşap kartal arması; p ile ikiye ayrılıp gizli mikrofonu gösterir.',
    ozellikler: {},
    ornekler: [{p: 0}, {p: 1}],
  },
  Parmaklik: {
    Bilesen: Parmaklik,
    oran: 640 / 660,
    aciklama: 'Hapishane parmaklığı; tutsak kişi ya da nesnenin üstüne konur, p ile yukarıdan iner.',
    ozellikler: {},
    ornekler: [{p: 1}, {p: 0.6}],
  },
  Buyutec: {
    Bilesen: Buyutec,
    oran: 340 / 340,
    aciklama: 'Kalın çerçeveli büyüteç.',
    ozellikler: {},
    ornekler: [{}],
  },
  Kilit: {
    Bilesen: Kilit,
    oran: 280 / 340,
    aciklama: 'Asma kilit; p=0 açık, p=1 kapalı.',
    ozellikler: {},
    ornekler: [{p: 1}, {p: 0}],
  },
  Anahtar: {
    Bilesen: Anahtar,
    oran: 400 / 200,
    aciklama: 'Dişli klasik anahtar.',
    ozellikler: {},
    ornekler: [{}],
  },
  Makas: {
    Bilesen: Makas,
    oran: 380 / 280,
    aciklama: 'Kesme makası; p ile ağızları kapanır.',
    ozellikler: {},
    ornekler: [{p: 0}, {p: 1}],
  },
  Kitap: {
    Bilesen: Kitap,
    oran: 400 / 320,
    aciklama: 'Ciltli kitap; p ile kapağı açılır.',
    ozellikler: {
      baslik: 'İsteğe bağlı kapak/sayfa başlığı',
    },
    ornekler: [{baslik: 'KAYIT', p: 1}, {baslik: 'KAYIT', p: 0}],
  },
  Kavanoz: {
    Bilesen: Kavanoz,
    oran: 280 / 380,
    aciklama: 'Ölçekli, etiketli laboratuvar şişesi.',
    ozellikler: {
      metin: 'İsteğe bağlı etiket yazısı',
    },
    ornekler: [{metin: 'ÖRNEK'}, {}],
  },
  Ampul: {
    Bilesen: Ampul,
    oran: 320 / 380,
    aciklama: 'Ampul; p ile yanar ve düz ışınlar çıkar.',
    ozellikler: {},
    ornekler: [{p: 1}, {p: 0}],
  },
  Megafon: {
    Bilesen: Megafon,
    oran: 400 / 300,
    aciklama: 'Ses dalgalı megafon.',
    ozellikler: {},
    ornekler: [{}],
  },
  FilmKamerasi: {
    Bilesen: FilmKamerasi,
    oran: 420 / 340,
    aciklama: 'Çift makaralı eski film kamerası; t ile makaralar döner.',
    ozellikler: {},
    ornekler: [{}],
  },
  Terazi: {
    Bilesen: Terazi,
    oran: 420 / 360,
    aciklama: 'İki kefeli terazi; p=0.5 denge, 0 sol ağır, 1 sağ ağır.',
    ozellikler: {},
    ornekler: [{p: 0.5}, {p: 0}, {p: 1}],
  },
  Harita: {
    Bilesen: Harita,
    oran: 460 / 340,
    aciklama: 'Bitişik kesme kâğıt parçalı harita; p ile bölgeler tek tek oturur.',
    ozellikler: {
      bolgeler: "{ad: string; yol?: string; renk?: 'kagit' | 'vurgu' | 'gri'}[]",
    },
    ornekler: [
      {
        bolgeler: [
          {ad: 'KUZEY', renk: 'kagit'},
          {ad: 'DOĞU', renk: 'vurgu'},
          {ad: 'GÜNEY', renk: 'gri'},
        ],
      },
      {
        bolgeler: [
          {ad: 'KUZEYBATI', renk: 'kagit'},
          {ad: 'KUZEYDOĞU', renk: 'gri'},
          {ad: 'GÜNEYBATI', renk: 'vurgu'},
          {ad: 'GÜNEYDOĞU', renk: 'kagit'},
        ],
      },
    ],
  },
  Igne: {
    Bilesen: Igne,
    oran: 240 / 320,
    aciklama: 'Harita raptiyesi.',
    ozellikler: {},
    ornekler: [{}],
  },
  Ok: {
    Bilesen: Ok,
    oran: 400 / 200,
    aciklama: 'Düz veya kıvrık yön oku; p ile çizilir.',
    ozellikler: {
      tur: "'duz' | 'kivrik' (varsayılan 'duz')",
    },
    ornekler: [{tur: 'duz'}, {tur: 'kivrik'}],
  },
  Carpi: {
    Bilesen: Carpi,
    oran: 260 / 260,
    aciklama: 'İki darbede çizilen çarpı işareti; p ile çizilir.',
    ozellikler: {},
    ornekler: [{p: 1}],
  },
  Daire: {
    Bilesen: Daire,
    oran: 340 / 240,
    aciklama: 'Elle çizilmiş hissi veren işaret halkası; p ile çizilir.',
    ozellikler: {},
    ornekler: [{p: 1}],
  },
  UstuneCizgi: {
    Bilesen: UstuneCizgi,
    oran: 420 / 140,
    aciklama: 'Yazı üstü karalama çizgisi; p ile çizilir.',
    ozellikler: {},
    ornekler: [{p: 1}],
  },
  Grafik: {
    Bilesen: Grafik,
    oran: 440 / 320,
    aciklama: 'Eksenli çizgi veya çubuk grafik; p ile çizilir, son değer vurgulanır.',
    ozellikler: {
      deger: 'Sayı dizisi (number[])',
      tur: "'cizgi' | 'cubuk' (varsayılan 'cizgi')",
    },
    ornekler: [
      {deger: [18, 34, 28, 52, 74], tur: 'cizgi'},
      {deger: [22, 40, 35, 60, 88], tur: 'cubuk'},
    ],
  },
};
