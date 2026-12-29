import React, {useId} from 'react';
import {E, FONT, KESIK_ACI, R, buyuk, ilerle, karis, olc, rast} from '../temel';
import {KONTUR, TON, Tuval, vurguTon, type NesneKaydi, type NesneOrtak} from './ortak';

const sinir = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);

const koyuMu = (renk: string) =>
  renk === R.murekkep || renk === R.komur || renk === TON.komurAcik;

/** Karakter başına yaklaşık birim genişlik (Archivo Variable, fontSize=1). */
const harfEn = (ch: string): number => {
  if (ch === ' ') return 0.28;
  if ('Iİıiljtfr1.,:;!|\'"()-'.includes(ch)) return 0.36;
  if ('MWmwGGOÖQÜUŞÇ'.includes(ch)) return 0.74;
  return ch === ch.toLocaleUpperCase('tr-TR') ? 0.66 : 0.56;
};

const metinEn = (s: string, boyut: number, aralik = 0): number => {
  let toplam = 0;
  for (let i = 0; i < s.length; i++) toplam += harfEn(s[i]);
  return toplam * boyut + Math.max(0, s.length - 1) * boyut * aralik;
};

/** Kutusuna sığan SVG metin: uzun metinde fontu küçültür, gerekirse textLength uygular. */
const SiganYazi: React.FC<{
  metin: string;
  x: number;
  y: number;
  maksG: number;
  boyut: number;
  minBoyut?: number;
  agirlik?: number;
  renk: string;
  hiza?: 'start' | 'middle' | 'end';
  aralik?: number;
}> = ({
  metin,
  x,
  y,
  maksG,
  boyut,
  minBoyut = 14,
  agirlik = 900,
  renk,
  hiza = 'middle',
  aralik = 0,
}) => {
  const tahmin = metinEn(metin, boyut, aralik);
  const f = tahmin > maksG ? Math.max(minBoyut, boyut * (maksG / tahmin)) : boyut;
  const tahmin2 = metinEn(metin, f, aralik);
  const sikistir = tahmin2 > maksG * 0.96;
  return (
    <text
      x={x}
      y={y}
      textAnchor={hiza}
      fill={renk}
      fontFamily={FONT.ana}
      fontWeight={agirlik}
      fontSize={Number(f.toFixed(1))}
      letterSpacing={aralik ? `${aralik}em` : undefined}
      textLength={sikistir ? maksG : undefined}
      lengthAdjust={sikistir ? 'spacingAndGlyphs' : undefined}
    >
      {metin}
    </text>
  );
};

/** Metni kelime sınırından en çok maksSatir satıra böler; opsiyonel blok ifadeyi bölmez. */
const satirBol = (metin: string, maksSatir: number, satirBirim: number, koru?: string): string[] => {
  const temiz = metin.trim();
  if (!temiz) return [''];
  let parcalar: string[];
  if (koru && koru.trim().includes(' ')) {
    const kucuk = temiz.toLocaleLowerCase('tr-TR');
    const hedef = koru.trim().toLocaleLowerCase('tr-TR');
    const idx = kucuk.indexOf(hedef);
    if (idx >= 0) {
      const once = temiz.slice(0, idx).trim().split(/\s+/).filter(Boolean);
      const orta = temiz.slice(idx, idx + hedef.length);
      const sonra = temiz.slice(idx + hedef.length).trim().split(/\s+/).filter(Boolean);
      parcalar = [...once, orta, ...sonra];
    } else {
      parcalar = temiz.split(/\s+/).filter(Boolean);
    }
  } else {
    parcalar = temiz.split(/\s+/).filter(Boolean);
  }

  const satirlar: string[] = [];
  let mevcut = '';
  for (const k of parcalar) {
    if (!mevcut) {
      mevcut = k;
      continue;
    }
    const aday = `${mevcut} ${k}`;
    if (metinEn(aday, 1) <= satirBirim || satirlar.length >= maksSatir - 1) {
      mevcut = aday;
    } else {
      satirlar.push(mevcut);
      mevcut = k;
    }
  }
  if (mevcut) satirlar.push(mevcut);
  return satirlar;
};

/* ============================================================================
 * 1. Siluet — omuz-baş büstü (6 ayırt edici tür)
 * ========================================================================== */

export type SiluetTur = 'kadin' | 'erkek' | 'doktor' | 'polis' | 'isci' | 'takim';

export type SiluetProps = NesneOrtak & {
  tur: SiluetTur;
  renk?: string;
};

const KADIN_BUST =
  'M180,58 C222,58 250,90 254,142 C258,190 272,230 290,258 C266,268 244,264 228,254 L224,276 C278,288 318,318 330,390 L30,390 C42,318 82,288 136,276 L132,254 C116,264 94,268 70,258 C88,230 102,190 106,142 C110,90 138,58 180,58 Z';

const ERKEK_BUST =
  'M180,72 C218,72 240,100 240,148 C240,192 224,226 208,240 L212,272 C276,286 320,316 332,390 L28,390 C40,316 84,286 148,272 L152,240 C136,226 120,192 120,148 C120,100 142,72 180,72 Z';

const POLIS_KASKET_DIS = 'M92,76 L112,24 L248,24 L268,76 L284,114 L76,114 Z';

export const Siluet: React.FC<SiluetProps> = ({
  tur,
  renk,
  genislik = 300,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const vt = vurguTon(vurgu);
  const giris = E.cikis(k);
  const ekP = ilerle(k, 0.25, 0.75, E.cikis);
  const kayY = karis(10, 0, giris);
  const anaRenk = renk ?? R.komur;
  const koyu = koyuMu(anaRenk);
  const ikinciTon = koyu ? TON.komurAcik : TON.kagitKoyu;
  const bustYol = tur === 'kadin' ? KADIN_BUST : ERKEK_BUST;

  return (
    <Tuval g={genislik} vb={[360, 420]} style={style}>
      <g transform={`translate(0 ${kayY.toFixed(1)})`} opacity={Math.min(1, k * 3.5)}>
        {/* Sert sağ-alt kesme kâğıt gölge */}
        <path d={bustYol} fill={R.murekkep} transform="translate(16 18)" />
        {tur === 'polis' && (
          <path d={POLIS_KASKET_DIS} fill={R.murekkep} transform="translate(16 16)" opacity={ekP} />
        )}

        {/* Koyu siluete koyu zeminde belirgin (~8 birim) kâğıt dış kontur — tüm gövde arkasında */}
        {koyu && (
          <g>
            <path
              d={bustYol}
              fill="none"
              stroke={R.kagit}
              strokeWidth={20}
              strokeLinejoin="miter"
            />
            {tur === 'polis' && (
              <path
                d={POLIS_KASKET_DIS}
                fill="none"
                stroke={R.kagit}
                strokeWidth={20}
                strokeLinejoin="miter"
                opacity={ekP}
              />
            )}
          </g>
        )}

        {/* Ana büst gövdesi */}
        <path
          d={bustYol}
          fill={anaRenk}
          stroke={R.murekkep}
          strokeWidth={koyu ? 4 : 8}
          strokeLinejoin="miter"
        />

        {/* Düz ikinci hacim tonu (sağ yarı gölge düzlemi) */}
        {tur !== 'doktor' && (
          <path
            d={
              tur === 'kadin'
                ? 'M180,62 C220,62 246,92 250,142 C254,190 266,226 282,254 C260,262 240,258 226,250 L222,278 C274,290 312,320 324,386 L180,386 Z'
                : 'M180,76 C214,76 236,102 236,148 C236,190 220,224 206,238 L210,274 C272,288 314,318 326,386 L180,386 Z'
            }
            fill={ikinciTon}
            opacity={0.55}
          />
        )}

        {/* KADIN: saç ayrımı + açık yaka vurgusu */}
        {tur === 'kadin' && (
          <g opacity={ekP}>
            <path
              d="M124,282 Q180,336 236,282 L222,276 Q180,312 138,276 Z"
              fill={R.kagit}
              stroke={R.murekkep}
              strokeWidth={5}
            />
            <path
              d="M136,294 Q180,340 224,294"
              fill="none"
              stroke={vurgu}
              strokeWidth={7}
              strokeLinecap="square"
            />
          </g>
        )}

        {/* ERKEK: belirgin gömlek yakası */}
        {tur === 'erkek' && (
          <g opacity={ekP}>
            <polygon
              points="146,272 180,316 214,272 204,264 180,294 156,264"
              fill={R.kagit}
              stroke={R.murekkep}
              strokeWidth={6}
              strokeLinejoin="miter"
            />
            <polygon
              points="132,276 168,324 144,332 118,284"
              fill={TON.kagitKoyu}
              stroke={R.murekkep}
              strokeWidth={5}
            />
            <polygon
              points="228,276 192,324 216,332 242,284"
              fill={TON.kagitKoyu}
              stroke={R.murekkep}
              strokeWidth={5}
            />
          </g>
        )}

        {/* DOKTOR: beyaz önlük + abartılı stetoskop */}
        {tur === 'doktor' && (
          <g opacity={ekP}>
            {/* Beyaz doktor önlüğü gövde */}
            <path
              d="M148,272 L180,346 L212,272 C276,286 320,316 332,390 L28,390 C40,316 84,286 148,272 Z"
              fill={TON.kagitAcik}
              stroke={R.murekkep}
              strokeWidth={8}
              strokeLinejoin="miter"
            />
            {/* Önlük sağ düz gölge tonu */}
            <path
              d="M212,276 C272,290 314,318 326,386 L180,386 L180,348 Z"
              fill={TON.kagitKoyu}
            />
            {/* Önlük yakaları */}
            <polygon
              points="146,272 180,346 138,342 110,286"
              fill={R.kagit}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            <polygon
              points="214,272 180,346 222,342 250,286"
              fill={R.kagit}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            {/* Abartılı stetoskop hortumu */}
            <path
              d="M122,274 C104,316 112,356 146,356 C168,356 176,340 176,326 M238,274 C256,316 248,366 218,366"
              fill="none"
              stroke={R.murekkep}
              strokeWidth={14}
              strokeLinecap="round"
            />
            <path
              d="M122,274 C104,316 112,356 146,356 C168,356 176,340 176,326 M238,274 C256,316 248,366 218,366"
              fill="none"
              stroke={vurgu}
              strokeWidth={7}
              strokeLinecap="round"
            />
            {/* Stetoskop dinleme başlığı (diyafram) */}
            <circle cx={216} cy={364} r={24} fill={vurgu} stroke={R.murekkep} strokeWidth={7} />
            <circle cx={216} cy={364} r={10} fill={vt.ustu} />
            {/* Sol kulaklık uçları */}
            <circle cx={142} cy={354} r={9} fill={R.murekkep} />
            <circle cx={176} cy={326} r={9} fill={R.murekkep} />
          </g>
        )}

        {/* POLİS: abartılı kasket + rozet + omuz apoletleri */}
        {tur === 'polis' && (
          <g opacity={ekP}>
            {/* Omuz apoletleri */}
            <polygon
              points="46,324 128,284 136,304 56,344"
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            <polygon
              points="314,324 232,284 224,304 304,344"
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            {/* Yaka ve kravat */}
            <polygon
              points="152,272 180,318 208,272"
              fill={R.kagit}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            <polygon
              points="172,292 188,292 194,390 166,390"
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={5}
            />
            {/* Kasket tacı */}
            <polygon
              points="112,24 248,24 268,80 92,80"
              fill={R.komur}
              stroke={R.murekkep}
              strokeWidth={6}
              strokeLinejoin="miter"
            />
            <polygon points="180,28 244,28 262,78 180,78" fill={TON.komurAcik} />
            {/* Kasket şeridi */}
            <rect
              x={104}
              y={78}
              width={152}
              height={22}
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={7}
            />
            {/* Kasket siperliği */}
            <path
              d="M84,100 L276,100 L260,124 Q180,136 100,124 Z"
              fill={R.murekkep}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            {/* Kasket ön rozeti */}
            <polygon
              points="180,34 198,48 192,70 168,70 162,48"
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={5}
            />
            <circle cx={180} cy={54} r={6} fill={vt.ustu} />
          </g>
        )}

        {/* İŞÇİ: abartılı baret + yelek şeritleri */}
        {tur === 'isci' && (
          <g opacity={ekP}>
            {/* İş yeleği şeritleri */}
            <rect
              x={96}
              y={292}
              width={36}
              height={98}
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            <rect
              x={228}
              y={292}
              width={36}
              height={98}
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            <rect x={99} y={338} width={30} height={18} fill={vt.ustu} />
            <rect x={231} y={338} width={30} height={18} fill={vt.ustu} />
            {/* Baret sert gölgesi */}
            <path
              d="M82,118 C82,52 124,22 180,22 C236,22 278,52 278,118 L296,126 L64,126 Z"
              fill={R.murekkep}
              transform="translate(10 10)"
            />
            {/* Baret ana kubbesi */}
            <path
              d="M96,118 C96,56 130,26 180,26 C230,26 264,56 264,118 Z"
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={8}
            />
            {/* Baret sağ gölge yüzü */}
            <path
              d="M180,30 C226,30 258,58 258,114 L180,114 Z"
              fill={vt.koyu}
            />
            {/* Baret orta tepe kaburgası (ayırt edici) */}
            <path
              d="M162,24 L198,24 L204,116 L156,116 Z"
              fill={vt.acik}
              stroke={R.murekkep}
              strokeWidth={7}
              strokeLinejoin="miter"
            />
            {/* Baret geniş ön siperliği */}
            <rect
              x={64}
              y={108}
              width={232}
              height={22}
              rx={10}
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={8}
            />
          </g>
        )}

        {/* TAKIM: ceket yakaları + gömlek + belirgin kravat */}
        {tur === 'takim' && (
          <g opacity={ekP}>
            {/* Beyaz gömlek V alanı */}
            <polygon
              points="146,272 180,376 214,272"
              fill={TON.kagitAcik}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            {/* Kravat */}
            <polygon
              points="166,276 194,276 188,298 172,298"
              fill={vt.koyu}
              stroke={R.murekkep}
              strokeWidth={5}
            />
            <polygon
              points="172,298 188,298 198,370 180,392 162,370"
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={6}
              strokeLinejoin="miter"
            />
            <polygon points="180,300 186,300 194,368 180,388" fill={vt.koyu} />
            {/* Ceket yakaları */}
            <polygon
              points="144,272 180,388 124,358 104,288"
              fill={TON.komurAcik}
              stroke={R.murekkep}
              strokeWidth={6}
              strokeLinejoin="miter"
            />
            <polygon
              points="216,272 180,388 236,358 256,288"
              fill={TON.komurAcik}
              stroke={R.murekkep}
              strokeWidth={6}
              strokeLinejoin="miter"
            />
            {/* Cep mendili */}
            <polygon
              points="234,344 276,344 264,324 246,334"
              fill={R.kagit}
              stroke={R.murekkep}
              strokeWidth={5}
            />
            <line x1={230} y1={346} x2={282} y2={346} stroke={R.kagit} strokeWidth={5} />
          </g>
        )}
      </g>
    </Tuval>
  );
};

/* ============================================================================
 * 2. Ayakta — tam boy yüzsüz siluet (4 tür)
 * ========================================================================== */

export type AyaktaTur = 'erkek' | 'kadin' | 'doktor' | 'polis';

export type AyaktaProps = NesneOrtak & {
  tur: AyaktaTur;
  renk?: string;
};

export const Ayakta: React.FC<AyaktaProps> = ({
  tur,
  renk,
  genislik = 240,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const vt = vurguTon(vurgu);
  const giris = E.cikis(k);
  const olcek = karis(0.75, 1, giris);
  const anaRenk = renk ?? R.komur;
  const koyu = koyuMu(anaRenk);

  const govdeYol =
    tur === 'kadin'
      ? // Omuzdan sarkan saç + belli etek/palto + ince bacaklar
        'M140,42 C164,42 180,60 182,88 C184,112 192,130 202,144 C188,150 176,148 168,142 L166,154 L204,168 L224,296 L196,298 L184,218 L178,274 L214,386 L176,386 L174,518 L148,518 L144,386 L136,386 L132,518 L106,518 L104,386 L66,386 L102,274 L96,218 L84,298 L56,296 L76,168 L114,154 L112,142 C104,148 92,150 78,144 C88,130 96,112 98,88 C100,60 116,42 140,42 Z'
      : // Geniş omuzlu erkek / doktor / polis tam boy
        'M140,48 C162,48 176,66 176,94 C176,118 164,136 156,144 L158,156 L210,170 L226,312 L198,314 L186,216 L184,322 L182,518 L150,518 L144,358 L136,358 L130,518 L98,518 L96,322 L94,216 L82,314 L54,312 L70,170 L122,156 L124,144 C116,136 104,118 104,94 C104,66 118,48 140,48 Z';

  return (
    <Tuval g={genislik} vb={[280, 560]} style={style}>
      {/* Zemin gölgesi */}
      <ellipse
        cx={146}
        cy={530}
        rx={karis(36, 78, giris)}
        ry={13}
        fill={R.murekkep}
        opacity={Math.min(0.85, k * 2)}
      />

      <g
        transform={`translate(140 520) scale(${olcek.toFixed(3)}) translate(-140 -520)`}
        opacity={Math.min(1, k * 3.5)}
      >
        {/* Sert sağ-alt gölge */}
        <path d={govdeYol} fill={R.murekkep} transform="translate(13 13)" />
        {tur === 'polis' && (
          <polygon points="96,24 184,24 196,60 84,60" fill={R.murekkep} transform="translate(13 13)" />
        )}

        {/* Koyu figüre koyu zeminde belirgin (~8 birim) kâğıt dış hat */}
        {koyu && (
          <g>
            <path
              d={govdeYol}
              fill="none"
              stroke={R.kagit}
              strokeWidth={18}
              strokeLinejoin="miter"
            />
            {tur === 'polis' && (
              <polygon
                points="96,24 184,24 196,60 84,60"
                fill="none"
                stroke={R.kagit}
                strokeWidth={18}
                strokeLinejoin="miter"
              />
            )}
          </g>
        )}

        {/* Ana figür silueti */}
        <path
          d={govdeYol}
          fill={anaRenk}
          stroke={R.murekkep}
          strokeWidth={koyu ? 3 : 7}
          strokeLinejoin="miter"
        />

        {/* ERKEK: yaka ve kravat */}
        {tur === 'erkek' && (
          <g>
            <polygon points="122,156 140,192 158,156" fill={R.kagit} stroke={R.murekkep} strokeWidth={4} />
            <polygon points="135,168 145,168 148,236 140,248 132,236" fill={vurgu} stroke={R.murekkep} strokeWidth={4} />
            <rect x={96} y={306} width={88} height={14} fill={TON.komurAcik} stroke={R.murekkep} strokeWidth={4} />
          </g>
        )}

        {/* KADIN: bel kuşağı ve yaka çizgisi */}
        {tur === 'kadin' && (
          <g>
            <path d="M116,158 Q140,186 164,158" fill="none" stroke={R.kagit} strokeWidth={6} />
            <rect
              x={100}
              y={264}
              width={80}
              height={18}
              fill={vurgu}
              stroke={R.murekkep}
              strokeWidth={5}
            />
            <polygon points="140,282 178,282 208,382 140,382" fill={TON.komurAcik} opacity={0.5} />
          </g>
        )}

        {/* DOKTOR: diz altı beyaz önlük + stetoskop */}
        {tur === 'doktor' && (
          <g>
            <path
              d="M120,156 L140,206 L160,156 L210,170 L224,310 L198,312 L186,216 L194,394 L86,394 L94,216 L82,312 L56,310 L70,170 Z"
              fill={TON.kagitAcik}
              stroke={R.murekkep}
              strokeWidth={7}
              strokeLinejoin="miter"
            />
            <polygon points="140,206 184,216 190,390 140,390" fill={TON.kagitKoyu} />
            <line x1={140} y1={204} x2={140} y2={394} stroke={R.murekkep} strokeWidth={5} />
            {/* Cepler */}
            <rect x={96} y={294} width={32} height={36} fill={R.kagit} stroke={R.murekkep} strokeWidth={4.5} />
            <rect x={152} y={294} width={32} height={36} fill={R.kagit} stroke={R.murekkep} strokeWidth={4.5} />
            {/* Stetoskop */}
            <path
              d="M112,160 C100,192 106,218 126,218 M168,160 C180,196 174,238 156,238"
              fill="none"
              stroke={R.murekkep}
              strokeWidth={9}
              strokeLinecap="round"
            />
            <path
              d="M112,160 C100,192 106,218 126,218 M168,160 C180,196 174,238 156,238"
              fill="none"
              stroke={vurgu}
              strokeWidth={4.5}
              strokeLinecap="round"
            />
            <circle cx={154} cy={238} r={14} fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
            <circle cx={154} cy={238} r={5} fill={vt.ustu} />
          </g>
        )}

        {/* POLİS: kasket + apolet + kemer */}
        {tur === 'polis' && (
          <g>
            <polygon
              points="96,24 184,24 196,60 84,60"
              fill={R.komur}
              stroke={R.murekkep}
              strokeWidth={5}
            />
            <rect x={94} y={56} width={92} height={14} fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
            <polygon points="82,70 198,70 186,84 94,84" fill={R.murekkep} />
            <polygon points="140,30 150,40 146,52 134,52 130,40" fill={vurgu} stroke={R.murekkep} strokeWidth={3.5} />
            {/* Apoletler */}
            <rect x={74} y={162} width={38} height={14} fill={vurgu} stroke={R.murekkep} strokeWidth={4.5} />
            <rect x={168} y={162} width={38} height={14} fill={vurgu} stroke={R.murekkep} strokeWidth={4.5} />
            {/* Göğüs rozeti + kemer */}
            <polygon points="164,202 174,210 170,224 158,224 154,210" fill={vurgu} stroke={R.murekkep} strokeWidth={4} />
            <rect x={92} y={298} width={96} height={20} fill={R.murekkep} stroke={R.kagit} strokeWidth={3} />
            <rect x={128} y={296} width={24} height={24} fill={vurgu} stroke={R.murekkep} strokeWidth={4.5} />
          </g>
        )}
      </g>
    </Tuval>
  );
};

/* ============================================================================
 * 3. Kalabalik — omuz omuza ön/arka iki sıra baş (3..12 kişi)
 * ========================================================================== */

export type KalabalikProps = NesneOrtak & {
  sayi?: number;
};

export const Kalabalik: React.FC<KalabalikProps> = ({
  sayi = 7,
  genislik = 460,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const clipId = useId();
  const k = sinir(p);
  const n = Math.max(3, Math.min(12, Math.round(sayi)));
  const arkaAdet = Math.floor(n / 2);
  const onAdet = n - arkaAdet;
  const tabanY = 292;

  type KisiVeri = {
    anahtar: string;
    cx: number;
    basY: number;
    basR: number;
    omuzW: number;
    dolgu: string;
    vurgulu: boolean;
    uzunSac: boolean;
    animP: number;
  };

  const kisiDizi: KisiVeri[] = [];

  for (let i = 0; i < arkaAdet; i++) {
    const t = arkaAdet === 1 ? 0.5 : i / (arkaAdet - 1);
    const cx = karis(116, 444, t);
    const basY = 92 + (rast(i * 17 + n) - 0.5) * 18;
    const basR = Math.max(24, Math.min(34, 150 / Math.max(3, arkaAdet + 1)));
    const omuzW = Math.max(44, Math.min(64, 250 / Math.max(2, arkaAdet)));
    const mesafe = Math.abs(t - 0.5) * 0.45;
    kisiDizi.push({
      anahtar: `a-${i}`,
      cx,
      basY,
      basR,
      omuzW,
      dolgu: TON.komurAcik,
      vurgulu: false,
      uzunSac: rast(i * 29 + 5) > 0.55,
      animP: ilerle(k, mesafe, 0.55, E.cikis),
    });
  }

  const ortaIdx = Math.floor(onAdet / 2);
  for (let i = 0; i < onAdet; i++) {
    const t = onAdet === 1 ? 0.5 : i / (onAdet - 1);
    const cx = karis(86, 474, t);
    const basY = 148 + (rast(i * 31 + n * 3) - 0.5) * 18;
    const basR = Math.max(28, Math.min(38, 174 / Math.max(3, onAdet + 0.6)));
    const omuzW = Math.max(52, Math.min(68, 286 / Math.max(2, onAdet)));
    const mesafe = Math.abs(t - 0.5) * 0.4;
    kisiDizi.push({
      anahtar: `o-${i}`,
      cx,
      basY,
      basR,
      omuzW,
      dolgu: i % 2 === 0 ? R.murekkep : R.komur,
      vurgulu: i === ortaIdx,
      uzunSac: rast(i * 13 + 7) > 0.55,
      animP: ilerle(k, 0.1 + mesafe, 0.52, E.cikis),
    });
  }

  const disKonturCiz = (kv: KisiVeri) => {
    const kayY = karis(120, 0, kv.animP);
    const omuzY = kv.basY + kv.basR + 14;
    return (
      <g
        key={`h-${kv.anahtar}`}
        transform={`translate(0 ${kayY.toFixed(1)})`}
        opacity={Math.min(1, kv.animP * 3.5)}
      >
        <path
          d={`M${kv.cx - kv.omuzW},${tabanY + 8} L${kv.cx - kv.omuzW + 10},${omuzY + 26} Q${kv.cx},${omuzY - 12} ${kv.cx + kv.omuzW - 10},${omuzY + 26} L${kv.cx + kv.omuzW},${tabanY + 8} Z`}
          fill={R.kagit}
          stroke={R.kagit}
          strokeWidth={24}
          strokeLinejoin="miter"
        />
        {kv.uzunSac && (
          <path
            d={`M${kv.cx - kv.basR - 4},${kv.basY + 2} C${kv.cx - kv.basR - 12},${kv.basY + kv.basR + 18} ${kv.cx + kv.basR + 12},${kv.basY + kv.basR + 18} ${kv.cx + kv.basR + 4},${kv.basY + 2} Z`}
            fill={R.kagit}
            stroke={R.kagit}
            strokeWidth={24}
          />
        )}
        <ellipse
          cx={kv.cx}
          cy={kv.basY}
          rx={kv.basR}
          ry={kv.basR * 1.12}
          fill={R.kagit}
          stroke={R.kagit}
          strokeWidth={24}
        />
      </g>
    );
  };

  const kisiCiz = (kv: KisiVeri) => {
    const kayY = karis(120, 0, kv.animP);
    const omuzY = kv.basY + kv.basR + 14;
    return (
      <g
        key={kv.anahtar}
        transform={`translate(0 ${kayY.toFixed(1)})`}
        opacity={Math.min(1, kv.animP * 3.5)}
      >
        {/* Omuzlar — ince iç kâğıt ayrım çizgisi ile komşulardan net ayrılır */}
        <path
          d={`M${kv.cx - kv.omuzW},${tabanY + 8} L${kv.cx - kv.omuzW + 10},${omuzY + 26} Q${kv.cx},${omuzY - 12} ${kv.cx + kv.omuzW - 10},${omuzY + 26} L${kv.cx + kv.omuzW},${tabanY + 8} Z`}
          fill={kv.dolgu}
          stroke={R.kagit}
          strokeWidth={7}
          paintOrder="stroke"
          strokeLinejoin="miter"
        />
        {kv.vurgulu && (
          <polygon
            points={`${kv.cx - 18},${omuzY + 6} ${kv.cx},${omuzY + 42} ${kv.cx + 18},${omuzY + 6}`}
            fill={vurgu}
            stroke={R.murekkep}
            strokeWidth={4}
          />
        )}
        {kv.uzunSac && (
          <path
            d={`M${kv.cx - kv.basR - 4},${kv.basY + 2} C${kv.cx - kv.basR - 12},${kv.basY + kv.basR + 18} ${kv.cx + kv.basR + 12},${kv.basY + kv.basR + 18} ${kv.cx + kv.basR + 4},${kv.basY + 2} Z`}
            fill={kv.dolgu}
            stroke={R.kagit}
            strokeWidth={6}
            paintOrder="stroke"
          />
        )}
        <ellipse
          cx={kv.cx}
          cy={kv.basY}
          rx={kv.basR}
          ry={kv.basR * 1.12}
          fill={kv.dolgu}
          stroke={R.kagit}
          strokeWidth={7}
          paintOrder="stroke"
        />
      </g>
    );
  };

  return (
    <Tuval g={genislik} vb={[560, 320]} style={style}>
      <defs>
        <clipPath id={clipId}>
          <rect x={0} y={0} width={560} height={tabanY} />
        </clipPath>
      </defs>

      {/* Kalabalık taban gölgesi */}
      <rect x={28} y={tabanY + 8} width={514} height={14} fill={R.murekkep} />

      <g clipPath={`url(#${clipId})`}>
        {/* Kalın kâğıt dış kontur — tüm kalabalığın arkasında (kâğıt zeminde görünmez) */}
        {kisiDizi.map(disKonturCiz)}
        {kisiDizi.map(kisiCiz)}
      </g>

      {/* Düz kesme kâğıt taban çizgisi */}
      <rect
        x={18}
        y={tabanY - 6}
        width={524}
        height={18}
        fill={vurgu}
        stroke={R.murekkep}
        strokeWidth={6}
      />
    </Tuval>
  );
};

/* ============================================================================
 * 4. El — kol manşetiyle 5 parmaklı el (4 poz + eldiven seçeneği)
 * ========================================================================== */

export type ElPoz = 'isaret' | 'avuc' | 'yumruk' | 'tutan';

export type ElProps = NesneOrtak & {
  poz: ElPoz;
  eldiven?: boolean;
};

type ParmakTanim = {
  x: number;
  y: number;
  uz: number;
  kalin: number;
  aci: number;
  bogum: boolean;
  ton: 'acik' | 'ana';
};

export const El: React.FC<ElProps> = ({
  poz,
  eldiven = false,
  genislik = 420,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const vt = vurguTon(vurgu);
  const e = E.cikis(k);

  const elAna = eldiven ? vurgu : TON.tenAcik;
  const elAcik = eldiven ? vt.acik : TON.tenAcik;
  const elKoyu = eldiven ? vt.koyu : TON.tenKoyu;

  // 4 parmak (işaret, orta, yüzük, serçe) — her pozda eksiksiz 4 + 1 başparmak = 5 parmak
  let parmaklar: ParmakTanim[];
  let basparmak: {x: number; y: number; uz: number; aci: number; onde: boolean};

  if (poz === 'avuc') {
    parmaklar = [
      {x: 244, y: 150, uz: karis(72, 150, e), kalin: 38, aci: karis(0, 10, e), bogum: e < 0.35, ton: 'ana'},
      {x: 240, y: 192, uz: karis(76, 168, e), kalin: 38, aci: karis(0, 2, e), bogum: e < 0.35, ton: 'acik'},
      {x: 242, y: 234, uz: karis(72, 152, e), kalin: 38, aci: karis(0, -5, e), bogum: e < 0.35, ton: 'ana'},
      {x: 250, y: 274, uz: karis(64, 118, e), kalin: 34, aci: karis(0, -13, e), bogum: e < 0.35, ton: 'acik'},
    ];
    basparmak = {
      x: karis(314, 300, e),
      y: karis(168, 144, e),
      uz: 112,
      aci: karis(-10, 44, e),
      onde: true,
    };
  } else if (poz === 'yumruk') {
    parmaklar = [
      {x: 266, y: 154, uz: karis(126, 78, e), kalin: 42, aci: karis(6, 0, e), bogum: e > 0.35, ton: 'ana'},
      {x: 264, y: 196, uz: karis(136, 82, e), kalin: 42, aci: karis(2, 0, e), bogum: e > 0.35, ton: 'acik'},
      {x: 266, y: 238, uz: karis(126, 78, e), kalin: 42, aci: karis(-3, 0, e), bogum: e > 0.35, ton: 'ana'},
      {x: 272, y: 278, uz: karis(102, 68, e), kalin: 38, aci: karis(-8, 0, e), bogum: e > 0.35, ton: 'acik'},
    ];
    basparmak = {
      x: karis(306, 326, e),
      y: karis(144, 174, e),
      uz: 120,
      aci: karis(34, -14, e),
      onde: true,
    };
  } else if (poz === 'isaret') {
    // Sağdan sola gösteren işaret parmağı + 3 kıvrık alt parmak + üstte duran başparmak
    parmaklar = [
      {x: 248, y: 146, uz: karis(84, 178, e), kalin: 40, aci: 0, bogum: false, ton: 'acik'},
      {x: 268, y: 194, uz: 80, kalin: 40, aci: 0, bogum: true, ton: 'ana'},
      {x: 272, y: 234, uz: 74, kalin: 38, aci: 0, bogum: true, ton: 'acik'},
      {x: 278, y: 272, uz: 64, kalin: 36, aci: 0, bogum: true, ton: 'ana'},
    ];
    basparmak = {
      x: 318,
      y: karis(152, 184, e),
      uz: 108,
      aci: karis(26, -12, e),
      onde: true,
    };
  } else {
    // 'tutan': başparmak üstten, diğer 4 parmak alttan kavrar; aralarında net nesne boşluğu kalır
    parmaklar = [
      {x: 250, y: 240, uz: 118, kalin: 34, aci: karis(-14, 10, e), bogum: false, ton: 'acik'},
      {x: 256, y: 258, uz: 108, kalin: 32, aci: karis(-18, 4, e), bogum: false, ton: 'ana'},
      {x: 264, y: 274, uz: 94, kalin: 30, aci: karis(-22, -2, e), bogum: false, ton: 'acik'},
      {x: 274, y: 288, uz: 76, kalin: 28, aci: karis(-26, -8, e), bogum: false, ton: 'ana'},
    ];
    basparmak = {
      x: 296,
      y: 134,
      uz: 134,
      aci: karis(24, -4, e),
      onde: true,
    };
  }

  const parmakCiz = (pm: ParmakTanim, idx: number, golgeMi: boolean) => (
    <g
      key={`${golgeMi ? 'g' : 'p'}-${idx}`}
      transform={`translate(${pm.x.toFixed(1)} ${pm.y.toFixed(1)}) rotate(${pm.aci.toFixed(1)})`}
    >
      <rect
        x={-pm.uz}
        y={-pm.kalin / 2}
        width={pm.uz + 22}
        height={pm.kalin}
        rx={pm.kalin / 2}
        fill={golgeMi ? R.murekkep : pm.ton === 'acik' ? elAcik : elAna}
        stroke={golgeMi ? undefined : R.murekkep}
        strokeWidth={golgeMi ? undefined : 7.5}
      />
      {!golgeMi && pm.bogum && (
        <g>
          <rect
            x={-pm.uz + 10}
            y={-pm.kalin / 2 + 7}
            width={24}
            height={pm.kalin - 14}
            rx={10}
            fill={elKoyu}
            stroke={R.murekkep}
            strokeWidth={4.5}
          />
          <line
            x1={-pm.uz + 46}
            y1={-pm.kalin / 2 + 5}
            x2={-pm.uz + 46}
            y2={pm.kalin / 2 - 5}
            stroke={R.murekkep}
            strokeWidth={5}
          />
        </g>
      )}
      {!golgeMi && !pm.bogum && (
        <line
          x1={-pm.uz * 0.5}
          y1={-pm.kalin / 2 + 7}
          x2={-pm.uz * 0.5}
          y2={pm.kalin / 2 - 7}
          stroke={elKoyu}
          strokeWidth={4.5}
        />
      )}
    </g>
  );

  const basparmakCiz = (golgeMi: boolean) => (
    <g
      transform={`translate(${basparmak.x.toFixed(1)} ${basparmak.y.toFixed(1)}) rotate(${basparmak.aci.toFixed(1)})`}
    >
      <rect
        x={-basparmak.uz}
        y={-21}
        width={basparmak.uz + 28}
        height={42}
        rx={21}
        fill={golgeMi ? R.murekkep : elAcik}
        stroke={golgeMi ? undefined : R.murekkep}
        strokeWidth={golgeMi ? undefined : 7.5}
      />
      {!golgeMi && (
        <g>
          <rect
            x={-basparmak.uz + 10}
            y={6}
            width={basparmak.uz + 6}
            height={11}
            rx={5}
            fill={elKoyu}
          />
          <line x1={-basparmak.uz * 0.48} y1={-13} x2={-basparmak.uz * 0.48} y2={13} stroke={R.murekkep} strokeWidth={5} />
        </g>
      )}
    </g>
  );

  return (
    <Tuval g={genislik} vb={[560, 400]} style={style}>
      {/* Sert kesme kâğıt gölge (viewBox içinde) */}
      <g transform="translate(14 16)">
        <rect x={402} y={136} width={130} height={154} fill={R.murekkep} />
        <rect x={232} y={130} width={174} height={164} rx={30} fill={R.murekkep} />
        {parmaklar.map((pm, i) => parmakCiz(pm, i, true))}
        {basparmakCiz(true)}
      </g>

      {/* Ceket kolu dış kâğıt konturu (koyu zeminde belirgin ~10 birim, manşet arkasında) */}
      <rect
        x={448}
        y={132}
        width={84}
        height={162}
        fill="none"
        stroke={R.kagit}
        strokeWidth={24}
        strokeLinejoin="miter"
      />
      {/* Ceket kolu */}
      <rect
        x={448}
        y={132}
        width={84}
        height={162}
        fill={R.komur}
        stroke={R.murekkep}
        strokeWidth={4}
      />
      <rect x={448} y={224} width={80} height={66} fill={TON.komurAcik} />

      {/* Gömlek manşeti + düğme */}
      <rect
        x={400}
        y={138}
        width={52}
        height={150}
        fill={TON.kagitAcik}
        stroke={R.murekkep}
        strokeWidth={8}
      />
      <rect x={404} y={230} width={44} height={54} fill={TON.kagitKoyu} />
      <circle cx={426} cy={254} r={8} fill={vurgu} stroke={R.murekkep} strokeWidth={4} />

      {/* Eldiven bilek kıvrımı (eldiven varsa) */}
      {eldiven && (
        <rect
          x={380}
          y={132}
          width={24}
          height={162}
          rx={10}
          fill={vt.acik}
          stroke={R.murekkep}
          strokeWidth={7}
        />
      )}

      {/* 4 parmak (avuç arkasından birleşik) */}
      {poz === 'tutan'
        ? [...parmaklar].reverse().map((pm, i) => parmakCiz(pm, i, false))
        : parmaklar.map((pm, i) => parmakCiz(pm, i, false))}

      {/* Avuç / el gövdesi */}
      <path
        d={
          poz === 'tutan'
            ? 'M258,136 L390,148 L390,278 L272,292 C238,292 222,268 222,236 L222,190 C222,156 234,136 258,136 Z'
            : 'M258,132 L390,148 L390,278 L274,292 C238,292 220,268 220,232 L220,186 C220,152 234,132 258,132 Z'
        }
        fill={elAna}
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinejoin="miter"
      />
      {/* Avuç alt ikinci ton */}
      <path
        d="M226,232 L386,238 L386,274 L274,288 C242,288 228,268 226,232 Z"
        fill={elKoyu}
      />

      {/* Yumrukta 4 boğum, işarette kıvrık 3 alt parmak ön planda net görünsün */}
      {poz === 'yumruk' && parmaklar.map((pm, i) => parmakCiz(pm, i + 10, false))}
      {poz === 'isaret' && parmaklar.slice(1).map((pm, i) => parmakCiz(pm, i + 20, false))}

      {/* Başparmak (5. parmak) */}
      {basparmak.onde && basparmakCiz(false)}
    </Tuval>
  );
};

/* ============================================================================
 * 5. Belge — köşesi kıvrık resmî kâğıt
 * ========================================================================== */

export type BelgeProps = NesneOrtak & {
  baslik?: string;
  satir?: number;
  imza?: boolean;
  muhur?: boolean;
};

export const Belge: React.FC<BelgeProps> = ({
  baslik,
  satir = 5,
  imza = false,
  muhur = false,
  genislik = 300,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const vt = vurguTon(vurgu);
  const satirAdet = Math.max(1, Math.min(8, Math.round(satir)));
  const kagitPts = '24,20 244,20 322,98 322,428 24,428';
  const satirBasY = baslik ? 174 : 134;
  const satirSonY = imza || muhur ? 312 : 390;
  const adim = satirAdet > 1 ? (satirSonY - satirBasY) / (satirAdet - 1) : 0;

  const imzaP = ilerle(k, 0.62, 0.34, E.cikis);
  const muhurP = ilerle(k, 0.72, 0.28, E.geri);

  return (
    <Tuval g={genislik} vb={[360, 460]} style={style}>
      {/* Sert sağ-alt gölge */}
      <polygon points={kagitPts} fill={R.murekkep} transform="translate(14 16)" />

      {/* Ana belge kâğıdı */}
      <polygon
        points={kagitPts}
        fill={TON.kagitAcik}
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinejoin="miter"
      />

      {/* Kıvrık köşe gölgesi ve üçgeni */}
      <polygon points="244,98 320,98 320,114 236,114" fill={TON.kagitGolge} />
      <polygon
        points="244,20 244,98 322,98"
        fill={TON.kagitKoyu}
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinejoin="miter"
      />

      {/* Üst vurgu şeridi */}
      <rect x={48} y={52} width={168} height={14} fill={vurgu} />
      <rect x={48} y={76} width={116} height={8} fill={TON.kagitGolge} />

      {/* Başlık kutusu */}
      {baslik && (
        <g>
          <rect x={48} y={108} width={248} height={44} fill={R.murekkep} />
          <SiganYazi
            metin={buyuk(baslik)}
            x={172}
            y={139}
            maksG={224}
            boyut={26}
            minBoyut={14}
            renk={R.kagit}
            aralik={0.04}
          />
        </g>
      )}

      {/* p ile yazılan metin satırları */}
      {Array.from({length: satirAdet}, (_, i) => {
        const y = satirBasY + i * adim;
        const oran = i === satirAdet - 1 ? 0.58 : 0.76 + rast(i * 19 + 3) * 0.22;
        const tamG = 248 * oran;
        const sP = ilerle(k, i * (0.55 / satirAdet), 0.32, E.cikis);
        const w = tamG * sP;
        if (w < 1) return null;
        return (
          <rect
            key={i}
            x={48}
            y={y}
            width={w}
            height={11}
            fill={i === 0 ? R.murekkep : TON.kagitGolge}
          />
        );
      })}

      {/* İmza (alt-sol) */}
      {imza && (
        <g>
          <line x1={48} y1={398} x2={176} y2={398} stroke={R.murekkep} strokeWidth={4} />
          <path
            d="M54,386 C64,344 82,344 86,384 C94,358 110,356 116,382 C128,360 140,368 152,378 L172,374"
            fill="none"
            stroke={R.murekkep}
            strokeWidth={6}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeDasharray={240}
            strokeDashoffset={(1 - imzaP) * 240}
          />
        </g>
      )}

      {/* Resmî mühür ve kurdele (alt-sağ) */}
      {muhur && muhurP > 0.01 && (
        <g
          transform={`translate(254 358) scale(${karis(1.45, 1, muhurP).toFixed(3)})`}
          opacity={Math.min(1, muhurP * 3)}
        >
          <polygon
            points="-18,24 -30,62 -10,50 4,64 10,24"
            fill={vt.koyu}
            stroke={R.murekkep}
            strokeWidth={5}
          />
          <polygon
            points="6,24 16,64 28,50 46,60 24,24"
            fill={vurgu}
            stroke={R.murekkep}
            strokeWidth={5}
          />
          <circle cx={0} cy={0} r={34} fill={vurgu} stroke={R.murekkep} strokeWidth={6} />
          <circle cx={0} cy={0} r={22} fill="none" stroke={vt.ustu} strokeWidth={4} />
          <polygon points="0,-12 4,-3 13,-3 6,3 8,12 0,7 -8,12 -6,3 -13,-3 -4,-3" fill={vt.ustu} />
        </g>
      )}
    </Tuval>
  );
};

/* ============================================================================
 * 6. Gazete — dikey katlı ön sayfa
 * ========================================================================== */

export type GazeteProps = NesneOrtak & {
  ad?: string;
  manset: string;
  foto?: boolean;
};

export const Gazete: React.FC<GazeteProps> = ({
  ad = 'GAZETE',
  manset,
  foto = true,
  genislik = 340,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const giris = E.cikis(k);
  const olcek = karis(0.86, 1, giris);
  const aci = karis(-5, 0, giris);

  const satirlar = satirBol(buyuk(manset), 3, 10.5);
  const mansetBoyut = satirlar.length === 1 ? 42 : satirlar.length === 2 ? 36 : 29;
  const mansetSatirAralik = satirlar.length === 3 ? 33 : 40;
  const mansetBasY = 148;
  const mansetAltY = mansetBasY + (satirlar.length - 1) * mansetSatirAralik + 16;

  return (
    <Tuval g={genislik} vb={[420, 520]} style={style}>
      <g
        transform={`translate(210 260) rotate(${aci.toFixed(2)}) scale(${olcek.toFixed(3)}) translate(-210 -260)`}
        opacity={Math.min(1, k * 3.5)}
      >
        {/* Sert sağ-alt gölge */}
        <rect x={36} y={36} width={362} height={462} fill={R.murekkep} />

        {/* Katlı arka yaprak katmanı (sağ ve alttan taşan sayfa kalınlığı) */}
        <rect
          x={32}
          y={28}
          width={356}
          height={456}
          fill={TON.kagitKoyu}
          stroke={R.murekkep}
          strokeWidth={8}
        />

        {/* Ön sayfa */}
        <rect
          x={18}
          y={18}
          width={356}
          height={456}
          fill={TON.kagitAcik}
          stroke={R.murekkep}
          strokeWidth={8}
        />

        {/* Gazete başlık (masthead) bandı */}
        <rect x={38} y={36} width={316} height={8} fill={R.murekkep} />
        <rect x={38} y={50} width={22} height={28} fill={vurgu} />
        <rect x={332} y={50} width={22} height={28} fill={vurgu} />
        <SiganYazi
          metin={buyuk(ad)}
          x={196}
          y={79}
          maksG={256}
          boyut={40}
          minBoyut={18}
          renk={R.murekkep}
          aralik={0.08}
        />
        <line x1={38} y1={94} x2={354} y2={94} stroke={R.murekkep} strokeWidth={5} />
        <line x1={38} y1={102} x2={354} y2={102} stroke={R.murekkep} strokeWidth={2.5} />

        {/* Kalın manşet (2-3 satır) */}
        {satirlar.map((s, i) => (
          <SiganYazi
            key={i}
            metin={s}
            x={196}
            y={mansetBasY + i * mansetSatirAralik}
            maksG={316}
            boyut={mansetBoyut}
            minBoyut={18}
            renk={R.murekkep}
            aralik={-0.02}
          />
        ))}
        <rect x={38} y={mansetAltY} width={316} height={8} fill={vurgu} />

        {/* Orta yatay kat izi */}
        <line x1={22} y1={254} x2={370} y2={254} stroke={TON.kagitKoyu} strokeWidth={4} />

        {/* Alt gövde: foto kutulu veya 3 sütunlu */}
        {foto ? (
          <g>
            {/* Foto kutusu (sol geniş) */}
            <rect
              x={38}
              y={mansetAltY + 20}
              width={186}
              height={128}
              fill={TON.kagitKoyu}
              stroke={R.murekkep}
              strokeWidth={6}
            />
            {/* Foto içi soyut kesme kâğıt sahne (siluet + vurgu güneş) */}
            <circle cx={190} cy={mansetAltY + 52} r={16} fill={vurgu} />
            <polygon
              points={`42,${mansetAltY + 144} 102,${mansetAltY + 72} 156,${mansetAltY + 144}`}
              fill={TON.komurAcik}
            />
            <polygon
              points={`110,${mansetAltY + 144} 168,${mansetAltY + 88} 220,${mansetAltY + 144}`}
              fill={R.komur}
            />
            {/* Foto yanı sağ sütun */}
            <line
              x1={236}
              y1={mansetAltY + 20}
              x2={236}
              y2={450}
              stroke={R.murekkep}
              strokeWidth={3}
            />
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <rect
                key={`rs-${i}`}
                x={248}
                y={mansetAltY + 24 + i * 20}
                width={i === 5 ? 74 : 104}
                height={10}
                fill={i === 0 ? R.murekkep : TON.kagitGolge}
              />
            ))}
            {/* Foto altı iki sütun */}
            {[0, 1, 2].map((i) => {
              const y = Math.min(436, mansetAltY + 164 + i * 20);
              return (
                <g key={`as-${i}`}>
                  <rect x={38} y={y} width={i === 2 ? 132 : 186} height={10} fill={TON.kagitGolge} />
                  <rect x={248} y={y} width={i === 2 ? 64 : 104} height={10} fill={TON.kagitGolge} />
                </g>
              );
            })}
          </g>
        ) : (
          <g>
            {/* 3 sütunlu metin akışı */}
            <line x1={142} y1={mansetAltY + 20} x2={142} y2={452} stroke={R.murekkep} strokeWidth={3} />
            <line x1={250} y1={mansetAltY + 20} x2={250} y2={452} stroke={R.murekkep} strokeWidth={3} />
            {[0, 1, 2].map((sut) => {
              const sx = 38 + sut * 108;
              return (
                <g key={sut}>
                  <rect x={sx} y={mansetAltY + 24} width={92} height={12} fill={R.murekkep} />
                  {Array.from({length: 8}, (_, r) => {
                    const y = mansetAltY + 48 + r * 20;
                    if (y > 442) return null;
                    return (
                      <rect
                        key={r}
                        x={sx}
                        y={y}
                        width={r === 7 ? 56 : 92 - ((r + sut) % 3) * 8}
                        height={9}
                        fill={TON.kagitGolge}
                      />
                    );
                  })}
                </g>
              );
            })}
          </g>
        )}
      </g>
    </Tuval>
  );
};

/* ============================================================================
 * 7. Kupur — MARKA NESNESİ: yırtık/kesik gazete parçası + fosforlu kalem
 * ========================================================================== */

export type KupurProps = NesneOrtak & {
  metin: string;
  vurguKelime?: string;
};

/** Üst ve sol makasla düz-çarpık kesik; sağ ve alt rast ile düzensiz yırtık + açık lif katmanı. */
const KUPUR_SEKIL = (() => {
  const ustSol: [number, number] = [22, 26];
  const ustSag: [number, number] = [504, 18];
  const solAlt: [number, number] = [28, 304];

  const sagDis: Array<[number, number]> = [ustSag];
  const sagIc: Array<[number, number]> = [[ustSag[0] - 8, ustSag[1]]];
  let sy = 18;
  let si = 0;
  while (sy < 276) {
    sy = Math.min(292, sy + 14 + Math.round(rast(si * 17 + 3) * 26));
    const dx = Math.round((rast(si * 29 + 11) - 0.45) * 22);
    const xDis = Math.max(486, Math.min(514, 502 + dx));
    const lif = 7 + Math.round(rast(si * 41 + 5) * 7);
    sagDis.push([xDis, sy]);
    sagIc.push([xDis - lif, sy]);
    si++;
  }

  const altDis: Array<[number, number]> = [];
  const altIc: Array<[number, number]> = [];
  let ax = sagDis[sagDis.length - 1][0];
  let ai = 0;
  while (ax > 56) {
    ax = Math.max(30, ax - (18 + Math.round(rast(ai * 23 + 7) * 34)));
    const dy = Math.round((rast(ai * 37 + 13) - 0.45) * 22);
    const yDis = Math.max(284, Math.min(312, 298 + dy));
    const lif = 7 + Math.round(rast(ai * 47 + 19) * 7);
    altDis.push([ax, yDis]);
    altIc.push([ax, yDis - lif]);
    ai++;
  }

  const yol = (pts: Array<[number, number]>) =>
    `M${pts[0][0]},${pts[0][1]} ${pts.slice(1).map(([x, y]) => `L${x},${y}`).join(' ')} Z`;
  const cizgi = (pts: Array<[number, number]>) =>
    pts.map(([x, y]) => `${x},${y}`).join(' ');

  const icYirtik: Array<[number, number]> = [...sagIc, ...altIc, [solAlt[0], solAlt[1] - 8]];

  return {
    dis: yol([ustSol, ...sagDis, ...altDis, solAlt]),
    ic: yol([ustSol, ...icYirtik]),
    lifSirt: cizgi(icYirtik),
  };
})();

const normKelime = (s: string) =>
  s.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '').toLocaleLowerCase('tr-TR');

const olcKelime = (metin: string, boyut: number, agirlik = 900, aralik = 0): number => {
  const w100 = typeof document !== 'undefined' ? olc(metin, 100, agirlik, aralik) : 0;
  return w100 > 0 ? (w100 * boyut) / 100 : metinEn(metin, boyut, aralik);
};

export const Kupur: React.FC<KupurProps> = ({
  metin,
  vurguKelime,
  genislik = 460,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const hlClipId = useId();
  const k = sinir(p);
  const vt = vurguTon(vurgu);
  const cizP = E.cikis(k);

  const metinSolX = 56;
  const satirMaksG = 408;
  const maksYuk = 232;
  const merkezY = 154;

  const kelimeler = metin.trim().split(/\s+/).filter(Boolean);
  const hedefler = (vurguKelime ?? '')
    .trim()
    .split(/\s+/)
    .map(normKelime)
    .filter(Boolean);

  // Vurgulanacak tek veya çok kelimeli aralığı bul
  let eslesBas = -1;
  let eslesSon = -1;
  if (hedefler.length > 0 && kelimeler.length >= hedefler.length) {
    for (let i = 0; i <= kelimeler.length - hedefler.length; i++) {
      let tam = true;
      for (let j = 0; j < hedefler.length; j++) {
        if (normKelime(kelimeler[i + j]) !== hedefler[j]) {
          tam = false;
          break;
        }
      }
      if (tam) {
        eslesBas = i;
        eslesSon = i + hedefler.length - 1;
        break;
      }
    }
    if (eslesBas < 0) {
      for (let i = 0; i <= kelimeler.length - hedefler.length; i++) {
        let icerir = true;
        for (let j = 0; j < hedefler.length; j++) {
          if (!normKelime(kelimeler[i + j]).includes(hedefler[j])) {
            icerir = false;
            break;
          }
        }
        if (icerir) {
          eslesBas = i;
          eslesSon = i + hedefler.length - 1;
          break;
        }
      }
    }
  }

  type YerlesikKelime = {
    idx: number;
    metin: string;
    x: number;
    w: number;
    sikistir: boolean;
  };

  // Sabit kelime aralığı + gerçek olc() genişlikleriyle satır düzeni
  const yerlestir = (boyut: number) => {
    const bosluk = Math.max(24, Math.round(boyut * 0.34));
    const satirlar: YerlesikKelime[][] = [];
    let mevcut: YerlesikKelime[] = [];
    let curX = metinSolX;
    let tasma = false;

    for (let i = 0; i < kelimeler.length; i++) {
      const wHam = olcKelime(kelimeler[i], boyut, 900, 0);
      const sikistir = wHam > satirMaksG;
      if (sikistir) tasma = true;
      const w = Math.min(wHam, satirMaksG);

      if (mevcut.length === 0) {
        mevcut.push({idx: i, metin: kelimeler[i], x: metinSolX, w, sikistir});
        curX = metinSolX + w;
      } else if (curX + bosluk + w <= metinSolX + satirMaksG) {
        const x = curX + bosluk;
        mevcut.push({idx: i, metin: kelimeler[i], x, w, sikistir});
        curX = x + w;
      } else {
        satirlar.push(mevcut);
        mevcut = [{idx: i, metin: kelimeler[i], x: metinSolX, w, sikistir}];
        curX = metinSolX + w;
      }
    }
    if (mevcut.length > 0) satirlar.push(mevcut);
    return {boyut, satirlar, tasma};
  };

  // Kâğıdı manşet gibi dolduran en büyük font boyutunu seç (2-4 satır, en az %55 yükseklik)
  let duzen = yerlestir(22);
  let bulundu = false;
  for (let f = 92; f >= 24; f -= 2) {
    const d = yerlestir(f);
    const blokYuk = f + (d.satirlar.length - 1) * (f * 1.18);
    if (!d.tasma && d.satirlar.length <= 4 && blokYuk <= maksYuk) {
      duzen = d;
      bulundu = true;
      break;
    }
  }
  if (!bulundu) {
    for (let f = 24; f >= 16; f -= 2) {
      const d = yerlestir(f);
      const blokYuk = f + (d.satirlar.length - 1) * (f * 1.18);
      if (blokYuk <= maksYuk) {
        duzen = d;
        break;
      }
    }
  }

  const f = duzen.boyut;
  const satirYuk = f * 1.18;
  const blokYuk = f + (duzen.satirlar.length - 1) * satirYuk;
  const ustBlokY = merkezY - blokYuk / 2;

  const satirY = (li: number) => ustBlokY + f * 0.84 + li * satirYuk;

  // Vurgulanan kelime(ler)in satır bazlı fosfor kutuları (tam 10 birim pay, komşuya değmez)
  const kutular: Array<{li: number; x: number; y: number; w: number; h: number}> = [];
  if (eslesBas >= 0) {
    duzen.satirlar.forEach((satir, li) => {
      const secili = satir.filter((kw) => kw.idx >= eslesBas && kw.idx <= eslesSon);
      if (secili.length > 0) {
        const ilk = secili[0];
        const son = secili[secili.length - 1];
        const y = satirY(li);
        kutular.push({
          li,
          x: ilk.x - 10,
          y: y - f * 0.84,
          w: son.x + son.w - ilk.x + 20,
          h: f * 1.06,
        });
      }
    });
  }

  const toplamKutuW = kutular.reduce((s, b) => s + b.w, 0) || 1;
  let birikimW = 0;
  const animKutular = kutular.map((b, bi) => {
    const bas = birikimW / toplamKutuW;
    const oran = b.w / toplamKutuW;
    birikimW += b.w;
    const bp = sinir((cizP - bas) / oran);
    return {...b, bi, bp};
  });

  const fallbackW = 240 * cizP;

  return (
    <Tuval g={genislik} vb={[540, 340]} style={style}>
      {animKutular.length > 0 && (
        <defs>
          {animKutular.map((b) => (
            <clipPath key={b.bi} id={`${hlClipId}-${b.bi}`}>
              <rect x={b.x} y={b.y - 4} width={b.w * b.bp} height={b.h + 8} />
            </clipPath>
          ))}
        </defs>
      )}

      {/* Sert sağ-alt kesme kâğıt gölge */}
      <path d={KUPUR_SEKIL.dis} fill={R.murekkep} transform="translate(12 14)" />

      {/* Dış yırtık kâğıt (açık kâğıt lifi katmanı) */}
      <path
        d={KUPUR_SEKIL.dis}
        fill={TON.kagitAcik}
        stroke={R.murekkep}
        strokeWidth={KONTUR}
        strokeLinejoin="miter"
      />

      {/* İç gazete yüzeyi (sağ ve alt yırtık kenarda açık lif şeridini görünür bırakır) */}
      <path d={KUPUR_SEKIL.ic} fill={R.kagit} />
      <polyline
        points={KUPUR_SEKIL.lifSirt}
        fill="none"
        stroke={TON.kagitKoyu}
        strokeWidth={3.5}
        strokeLinejoin="miter"
      />

      {/* Dış mürekkep konturu netleştir (iç yüzey üst ve sol kenara tam otursun) */}
      <path
        d={KUPUR_SEKIL.dis}
        fill="none"
        stroke={R.murekkep}
        strokeWidth={KONTUR}
        strokeLinejoin="miter"
      />

      {/* Fosforlu kalem darbesi (p ile soldan sağa, 10 birim pay) */}
      {animKutular.length > 0 ? (
        animKutular.map((b) => (
          <g key={`hl-${b.bi}`} clipPath={`url(#${hlClipId}-${b.bi})`}>
            <polygon
              points={`${b.x + 2},${b.y} ${b.x + b.w},${b.y} ${b.x + b.w - 2},${b.y + b.h} ${b.x},${b.y + b.h}`}
              fill={vurgu}
            />
            <polygon
              points={`${b.x + 2},${b.y} ${b.x + b.w},${b.y} ${b.x + b.w - 1},${b.y + 6} ${b.x + 1},${b.y + 6}`}
              fill={vt.acik}
            />
          </g>
        ))
      ) : (
        fallbackW > 1 && (
          <polygon
            points={`${metinSolX + 2},266 ${metinSolX + fallbackW},266 ${metinSolX + fallbackW - 2},278 ${metinSolX},278`}
            fill={vurgu}
          />
        )
      )}

      {/* Kelime kelime yerleştirilmiş gazete yazısı (mürekkep) */}
      {duzen.satirlar.map((satir, li) => {
        const y = satirY(li);
        return satir.map((kw) => (
          <text
            key={`t-${kw.idx}`}
            x={Number(kw.x.toFixed(1))}
            y={Number(y.toFixed(1))}
            textAnchor="start"
            fill={R.murekkep}
            fontFamily={FONT.ana}
            fontWeight={900}
            fontStretch="100%"
            fontSize={f}
            textLength={kw.sikistir ? satirMaksG : undefined}
            lengthAdjust={kw.sikistir ? 'spacingAndGlyphs' : undefined}
          >
            {kw.metin}
          </text>
        ));
      })}

      {/* Fosforlu kalem üstüne gelen kelimeleri vt.ustu rengine boyar */}
      {animKutular.map((b) => {
        const y = satirY(b.li);
        return (
          <g key={`vt-${b.bi}`} clipPath={`url(#${hlClipId}-${b.bi})`}>
            {duzen.satirlar[b.li].map((kw) => (
              <text
                key={`v-${kw.idx}`}
                x={Number(kw.x.toFixed(1))}
                y={Number(y.toFixed(1))}
                textAnchor="start"
                fill={vt.ustu}
                fontFamily={FONT.ana}
                fontWeight={900}
                fontStretch="100%"
                fontSize={f}
                textLength={kw.sikistir ? satirMaksG : undefined}
                lengthAdjust={kw.sikistir ? 'spacingAndGlyphs' : undefined}
              >
                {kw.metin}
              </text>
            ))}
          </g>
        );
      })}
    </Tuval>
  );
};

/* ============================================================================
 * 8. Dosya — manila klasör (p: kapağın açılıp içinden kâğıt çıkması)
 * ========================================================================== */

export type DosyaProps = NesneOrtak & {
  etiket?: string;
};

export const Dosya: React.FC<DosyaProps> = ({
  etiket,
  genislik = 360,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const kapakP = ilerle(k, 0, 0.55, E.cikis);
  const kagitP = ilerle(k, 0.2, 0.8, E.cikis);

  const acikUstY = karis(96, 146, kapakP);
  const acikSolX = karis(24, 42, kapakP);
  const acikSagX = karis(382, 404, kapakP);
  const kagitY = karis(116, 22, kagitP);

  return (
    <Tuval g={genislik} vb={[420, 380]} style={style}>
      {/* Sert sağ-alt gölge */}
      <polygon
        points="36,64 176,64 202,102 394,102 394,364 36,364"
        fill={R.murekkep}
      />

      {/* Arka manila klasör gövdesi + sol üst sekme (kulakçık) */}
      <polygon
        points="24,52 164,52 190,90 382,90 382,350 24,350"
        fill={TON.tenKoyu}
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinejoin="miter"
      />
      {/* Sekme vurgu bandı */}
      <polygon
        points="36,64 156,64 170,84 36,84"
        fill={vurgu}
        stroke={R.murekkep}
        strokeWidth={4}
      />

      {/* Klasör iç karanlık cebi */}
      <rect x={32} y={96} width={342} height={246} fill={R.komur} />

      {/* İçinden çıkan kâğıt yaprakları */}
      <g transform={`translate(0 ${kagitY.toFixed(1)})`}>
        {/* Arka kâğıt */}
        <rect
          x={74}
          y={12}
          width={268}
          height={216}
          fill={TON.kagitKoyu}
          stroke={R.murekkep}
          strokeWidth={7}
        />
        {/* Ön kâğıt */}
        <rect
          x={54}
          y={0}
          width={272}
          height={224}
          fill={TON.kagitAcik}
          stroke={R.murekkep}
          strokeWidth={7}
        />
        {/* Kâğıt üstü soyut satırlar ve vurgu şeridi */}
        <rect x={78} y={24} width={96} height={14} fill={vurgu} />
        <rect x={78} y={52} width={220} height={11} fill={R.murekkep} />
        <rect x={78} y={76} width={184} height={10} fill={TON.kagitGolge} />
        <rect x={78} y={98} width={206} height={10} fill={TON.kagitGolge} />
      </g>

      {/* Ön manila kapak (açıldıkça öne eğilen düz kesme kâğıt) */}
      <polygon
        points={`${acikSolX.toFixed(1)},${acikUstY.toFixed(1)} ${acikSagX.toFixed(1)},${acikUstY.toFixed(1)} 382,350 24,350`}
        fill={TON.tenAcik}
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinejoin="miter"
      />
      {/* Kapak alt gölge şeridi */}
      <polygon
        points="28,318 378,318 378,346 28,346"
        fill={TON.tenKoyu}
      />

      {/* Ön kapak etiket kartı */}
      <g transform={`translate(${karis(0, 12, kapakP).toFixed(1)} ${karis(0, 22, kapakP).toFixed(1)})`}>
        <rect
          x={74}
          y={178}
          width={248}
          height={82}
          fill={TON.kagitAcik}
          stroke={R.murekkep}
          strokeWidth={6}
        />
        <rect x={74} y={178} width={18} height={82} fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
        {etiket ? (
          <SiganYazi
            metin={buyuk(etiket)}
            x={206}
            y={230}
            maksG={200}
            boyut={30}
            minBoyut={14}
            renk={R.murekkep}
            aralik={0.04}
          />
        ) : (
          <g>
            <rect x={110} y={202} width={174} height={14} fill={R.murekkep} />
            <rect x={110} y={228} width={122} height={11} fill={TON.kagitGolge} />
          </g>
        )}
      </g>
    </Tuval>
  );
};

/* ============================================================================
 * 9. Zarf — p: kapağın açılıp mektubun yükselmesi
 * ========================================================================== */

export type ZarfProps = NesneOrtak;

export const Zarf: React.FC<ZarfProps> = ({
  genislik = 360,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const clipId = useId();
  const k = sinir(p);
  const vt = vurguTon(vurgu);
  const kapakP = ilerle(k, 0, 0.52, E.ikisi);
  const mektupP = ilerle(k, 0.36, 0.64, E.cikis);

  const kapakAcik = kapakP >= 0.5;
  const ucuY = karis(264, 42, kapakP);
  const mektupY = karis(168, 72, mektupP);

  return (
    <Tuval g={genislik} vb={[420, 380]} style={style}>
      <defs>
        <clipPath id={clipId}>
          <rect x={32} y={20} width={344} height={330} />
        </clipPath>
      </defs>

      {/* Sert sağ-alt gölge */}
      <rect x={44} y={166} width={344} height={198} fill={R.murekkep} />

      {/* Açılmış üst üçgen kapak (mektubun arkasında) */}
      {kapakAcik && (
        <polygon
          points={`32,154 204,${ucuY.toFixed(1)} 376,154`}
          fill={TON.kagitKoyu}
          stroke={R.murekkep}
          strokeWidth={8}
          strokeLinejoin="miter"
        />
      )}

      {/* Zarf iç arka yüz */}
      <rect
        x={32}
        y={154}
        width={344}
        height={198}
        fill={TON.kagitGolge}
        stroke={R.murekkep}
        strokeWidth={8}
      />

      {/* İçinden yükselen mektup kâğıdı */}
      <g clipPath={`url(#${clipId})`}>
        <g transform={`translate(0 ${mektupY.toFixed(1)})`}>
          <rect
            x={64}
            y={0}
            width={280}
            height={210}
            fill={TON.kagitAcik}
            stroke={R.murekkep}
            strokeWidth={7}
          />
          <rect x={88} y={22} width={114} height={14} fill={vurgu} />
          <rect x={88} y={50} width={230} height={11} fill={R.murekkep} />
          <rect x={88} y={74} width={196} height={10} fill={TON.kagitGolge} />
          <rect x={88} y={96} width={212} height={10} fill={TON.kagitGolge} />
        </g>
      </g>

      {/* Zarf ön yan katları */}
      <polygon
        points="32,154 176,254 32,352"
        fill={R.kagit}
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinejoin="miter"
      />
      <polygon
        points="376,154 232,254 376,352"
        fill={TON.kagitKoyu}
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinejoin="miter"
      />

      {/* Zarf ön alt katı */}
      <polygon
        points="32,352 162,240 246,240 376,352"
        fill={TON.kagitAcik}
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinejoin="miter"
      />

      {/* Kapalı üst üçgen kapak (kapak henüz açılmadıysa önde + balmumu mühür) */}
      {!kapakAcik && (
        <g>
          <polygon
            points={`32,154 204,${ucuY.toFixed(1)} 376,154`}
            fill={R.kagit}
            stroke={R.murekkep}
            strokeWidth={8}
            strokeLinejoin="miter"
          />
          <circle
            cx={204}
            cy={ucuY - 6}
            r={22}
            fill={vurgu}
            stroke={R.murekkep}
            strokeWidth={6}
          />
          <circle cx={204} cy={ucuY - 6} r={9} fill={vt.ustu} />
        </g>
      )}
    </Tuval>
  );
};

/* ============================================================================
 * 10. Takvim — duvar takvimi yaprağı (p: önceki sayfanın kopması)
 * ========================================================================== */

export type TakvimProps = NesneOrtak & {
  ust: string;
  gun: string;
};

export const Takvim: React.FC<TakvimProps> = ({
  ust,
  gun,
  genislik = 280,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const clipId = useId();
  const k = sinir(p);
  const vt = vurguTon(vurgu);
  const kopP = 1 - Math.pow(1 - k, 1.6);
  const kopanGoster = k < 0.99;

  return (
    <Tuval g={genislik} vb={[340, 420]} style={style}>
      <defs>
        <clipPath id={clipId}>
          <rect x={0} y={132} width={340} height={284} />
        </clipPath>
      </defs>

      {/* Sert sağ-alt gölge */}
      <rect x={42} y={62} width={274} height={338} fill={R.murekkep} />

      {/* Alt yaprak kalınlığı (deste hissi) */}
      <rect
        x={28}
        y={56}
        width={274}
        height={332}
        fill={TON.kagitGolge}
        stroke={R.murekkep}
        strokeWidth={8}
      />
      <rect
        x={28}
        y={50}
        width={274}
        height={326}
        fill={TON.kagitKoyu}
        stroke={R.murekkep}
        strokeWidth={8}
      />

      {/* Alttaki güncel takvim yaprağı ({gun} p=0.5'te açıkça görünür) */}
      <polygon
        points="28,136 302,136 302,326 258,366 28,366"
        fill={TON.kagitAcik}
        stroke={R.murekkep}
        strokeWidth={8}
        strokeLinejoin="miter"
      />
      {/* Sağ alt hafif kıvrık köşe */}
      <polygon
        points="258,326 302,326 258,366"
        fill={TON.kagitKoyu}
        stroke={R.murekkep}
        strokeWidth={6}
        strokeLinejoin="miter"
      />

      {/* İri gün sayısı */}
      <SiganYazi
        metin={buyuk(gun)}
        x={165}
        y={296}
        maksG={236}
        boyut={148}
        minBoyut={48}
        renk={R.murekkep}
        aralik={-0.04}
      />

      {/* p 0->1: üstteki eski sayfa yırtılıp aşağı kayarak açılır */}
      {kopanGoster && (
        <g clipPath={`url(#${clipId})`}>
          <g
            transform={`translate(0 ${karis(0, 184, kopP).toFixed(1)}) translate(302 136) rotate(${karis(0, -7, kopP).toFixed(1)}) scale(1 ${karis(1, 0.78, kopP).toFixed(3)}) translate(-302 -136)`}
            opacity={1 - ilerle(k, 0.72, 0.28, E.giris)}
          >
            <polygon
              points="28,136 302,136 302,308 238,366 28,366"
              fill={R.murekkep}
              transform="translate(8 10)"
            />
            <polygon
              points="28,136 62,142 96,134 132,142 168,134 204,142 240,134 272,142 302,136 302,308 238,366 28,366"
              fill={R.kagit}
              stroke={R.murekkep}
              strokeWidth={8}
              strokeLinejoin="miter"
            />
            <polygon
              points="238,308 302,308 238,366"
              fill={TON.kagitGolge}
              stroke={R.murekkep}
              strokeWidth={6}
              strokeLinejoin="miter"
            />
            <rect x={88} y={208} width={154} height={24} fill={TON.kagitKoyu} />
            <rect x={112} y={252} width={106} height={24} fill={TON.kagitGolge} />
          </g>
        </g>
      )}

      {/* Üst vurgu şeridi (başlık) */}
      <rect
        x={28}
        y={44}
        width={274}
        height={92}
        fill={vurgu}
        stroke={R.murekkep}
        strokeWidth={8}
      />
      <rect x={32} y={48} width={266} height={14} fill={vt.acik} />

      {/* Koparma tırtık çizgisi */}
      <line
        x1={34}
        y1={136}
        x2={296}
        y2={136}
        stroke={R.murekkep}
        strokeWidth={6}
        strokeDasharray="12 10"
      />

      {/* Üst ay / etiket metni */}
      <SiganYazi
        metin={buyuk(ust)}
        x={165}
        y={114}
        maksG={236}
        boyut={42}
        minBoyut={18}
        renk={vt.ustu}
        aralik={0.08}
      />

      {/* İki metal askı halkası */}
      {[96, 234].map((hx) => (
        <g key={hx}>
          <circle cx={hx} cy={68} r={11} fill={R.murekkep} />
          <rect
            x={hx - 10}
            y={18}
            width={20}
            height={52}
            rx={10}
            fill={R.kagit}
            stroke={R.murekkep}
            strokeWidth={7}
          />
        </g>
      ))}
    </Tuval>
  );
};

/* ============================================================================
 * 11. Kimlik — foto siluetli kart
 * ========================================================================== */

export type KimlikProps = NesneOrtak & {
  ad?: string;
  tur?: 'kadin' | 'erkek';
};

export const Kimlik: React.FC<KimlikProps> = ({
  ad,
  tur = 'erkek',
  genislik = 380,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const clipId = useId();
  const k = sinir(p);
  const vt = vurguTon(vurgu);
  const giris = E.cikis(k);
  const olcek = karis(0.86, 1, giris);
  const aci = karis(-4, 0, giris);
  const cizgiP = ilerle(k, 0.25, 0.75, E.cikis);

  return (
    <Tuval g={genislik} vb={[460, 300]} style={style}>
      <defs>
        <clipPath id={clipId}>
          <rect x={44} y={96} width={120} height={146} />
        </clipPath>
      </defs>

      <g
        transform={`translate(230 150) rotate(${aci.toFixed(2)}) scale(${olcek.toFixed(3)}) translate(-230 -150)`}
        opacity={Math.min(1, k * 3.5)}
      >
        {/* Sert sağ-alt gölge */}
        <rect x={32} y={34} width={412} height={252} rx={16} fill={R.murekkep} />

        {/* Kart gövdesi */}
        <rect
          x={18}
          y={20}
          width={412}
          height={252}
          rx={16}
          fill={TON.kagitAcik}
          stroke={R.murekkep}
          strokeWidth={8}
        />

        {/* Üst güvenlik vurgu şeridi */}
        <path
          d="M18,36 Q18,20 34,20 L414,20 Q430,20 430,36 L430,72 L18,72 Z"
          fill={vurgu}
          stroke={R.murekkep}
          strokeWidth={8}
        />
        <rect x={42} y={38} width={88} height={16} fill={vt.ustu} />
        <rect x={368} y={36} width={38} height={20} rx={4} fill={vt.ustu} />

        {/* Sol fotoğraf kutusu */}
        <rect
          x={42}
          y={94}
          width={124}
          height={150}
          fill={TON.kagitKoyu}
          stroke={R.murekkep}
          strokeWidth={7}
        />
        <g clipPath={`url(#${clipId})`}>
          {tur === 'kadin' ? (
            <path
              d="M104,114 C122,114 134,128 136,150 C138,170 144,186 150,196 C140,200 130,198 124,194 L122,204 C146,210 162,222 168,248 L40,248 C46,222 62,210 86,204 L84,194 C78,198 68,200 58,196 C64,186 70,170 72,150 C74,128 86,114 104,114 Z"
              fill={R.komur}
              stroke={R.murekkep}
              strokeWidth={4}
            />
          ) : (
            <path
              d="M104,116 C120,116 130,130 130,152 C130,170 122,184 116,190 L118,204 C146,210 164,224 170,248 L38,248 C44,224 62,210 90,204 L92,190 C86,184 78,170 78,152 C78,130 88,116 104,116 Z"
              fill={R.komur}
              stroke={R.murekkep}
              strokeWidth={4}
            />
          )}
        </g>

        {/* Sağ bilgi satırları */}
        {ad ? (
          <SiganYazi
            metin={buyuk(ad)}
            x={190}
            y={128}
            maksG={214}
            boyut={28}
            minBoyut={14}
            renk={R.murekkep}
            hiza="start"
          />
        ) : (
          <rect x={190} y={104} width={196 * cizgiP} height={22} fill={R.murekkep} />
        )}

        <rect x={190} y={146} width={164 * cizgiP} height={13} fill={TON.kagitGolge} />
        <rect x={190} y={170} width={132 * cizgiP} height={13} fill={TON.kagitGolge} />
        <rect x={190} y={194} width={92 * cizgiP} height={10} fill={vurgu} />

        {/* Alt sağ barkod çizgileri */}
        <g transform="translate(190 218)">
          {[0, 14, 24, 40, 52, 68, 78, 96, 110, 122, 138, 152, 166, 180, 194].map((bx, i) => (
            <rect
              key={bx}
              x={bx}
              y={0}
              width={i % 3 === 0 ? 8 : 4}
              height={26}
              fill={R.murekkep}
            />
          ))}
        </g>
      </g>
    </Tuval>
  );
};

/* ============================================================================
 * 12. Cerceve — çivi ve iple asılı çerçeve (p: hafif sallanıp düzelme)
 * ========================================================================== */

export type CerceveIcerik = 'bos' | 'portre' | 'manzara';

export type CerceveProps = NesneOrtak & {
  cocuk?: CerceveIcerik;
};

export const Cerceve: React.FC<CerceveProps> = ({
  cocuk = 'bos',
  genislik = 340,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const clipId = useId();
  const k = sinir(p);
  const sallanti = Math.cos(k * Math.PI * 2.5) * (1 - k) * 7.5;

  return (
    <Tuval g={genislik} vb={[440, 400]} style={style}>
      <defs>
        <clipPath id={clipId}>
          <rect x={100} y={136} width={240} height={168} />
        </clipPath>
      </defs>

      <g transform={`rotate(${sallanti.toFixed(2)} 220 28)`}>
        {/* Askı ipi (koyu zeminde belirgin ~7 birim kâğıt dış hat, çerçevenin arkasında) */}
        <polyline
          points="116,96 220,28 324,96"
          fill="none"
          stroke={R.kagit}
          strokeWidth={20}
          strokeLinejoin="miter"
        />
        <polyline
          points="116,96 220,28 324,96"
          fill="none"
          stroke={R.murekkep}
          strokeWidth={6}
          strokeLinejoin="miter"
        />

        {/* Sert sağ-alt gölge */}
        <rect x={74} y={110} width={324} height={252} fill={R.murekkep} />

        {/* Dış çerçeve kâğıt konturu (koyu zeminde ~9 birim görünür, kâğıt zeminde bozmaz) */}
        <rect
          x={58}
          y={94}
          width={324}
          height={252}
          fill="none"
          stroke={R.kagit}
          strokeWidth={22}
          strokeLinejoin="miter"
        />
        <rect
          x={58}
          y={94}
          width={324}
          height={252}
          fill={R.komur}
          stroke={R.murekkep}
          strokeWidth={4}
        />

        {/* Çerçeve köşe kesim çizgileri ve iç paspartu */}
        <rect x={86} y={122} width={268} height={196} fill={TON.kagitKoyu} stroke={R.murekkep} strokeWidth={6} />
        <rect x={100} y={136} width={240} height={168} fill={TON.kagitAcik} stroke={R.murekkep} strokeWidth={5} />

        {/* İçerik: boş / portre / manzara */}
        <g clipPath={`url(#${clipId})`}>
          {cocuk === 'bos' && (
            <polygon
              points="100,136 340,136 340,154 118,154 118,304 100,304"
              fill={TON.kagitKoyu}
            />
          )}

          {cocuk === 'portre' && (
            <g>
              <rect x={100} y={136} width={240} height={168} fill={R.kagit} />
              <circle cx={220} cy={196} r={28} fill={R.komur} stroke={R.murekkep} strokeWidth={5} />
              <path
                d="M150,308 C158,254 184,238 220,238 C256,238 282,254 290,308 Z"
                fill={R.komur}
                stroke={R.murekkep}
                strokeWidth={5}
              />
              <polygon points="204,242 220,274 236,242" fill={TON.kagitAcik} />
              <polygon points="215,252 225,252 228,304 212,304" fill={vurgu} />
            </g>
          )}

          {cocuk === 'manzara' && (
            <g>
              <rect x={100} y={136} width={240} height={168} fill={TON.kagitAcik} />
              <circle cx={286} cy={176} r={22} fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
              <polygon
                points="100,282 174,186 244,282"
                fill={TON.kagitGolge}
                stroke={R.murekkep}
                strokeWidth={6}
                strokeLinejoin="miter"
              />
              <polygon
                points="182,282 262,200 342,282"
                fill={R.komur}
                stroke={R.murekkep}
                strokeWidth={6}
                strokeLinejoin="miter"
              />
              <rect x={100} y={276} width={240} height={28} fill={TON.komurAcik} />
            </g>
          )}
        </g>
      </g>

      {/* Duvar çivisi (sabit, koyu zeminde seçilir) */}
      <circle cx={220} cy={28} r={20} fill={R.kagit} />
      <circle cx={220} cy={28} r={13} fill={vurgu} stroke={R.murekkep} strokeWidth={5} />
      <circle cx={220} cy={28} r={4} fill={R.kagit} />
    </Tuval>
  );
};

/* ============================================================================
 * 13. Damga — eğik çift çizgili mürekkep damga izi (p: yukarıdan vurma)
 * ========================================================================== */

export type DamgaProps = NesneOrtak & {
  metin: string;
};

export const Damga: React.FC<DamgaProps> = ({
  metin,
  genislik = 360,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const vt = vurguTon(vurgu);
  const vurus = E.cikis(k);
  const olcek = karis(1.36, 1, vurus);
  const dusY = karis(-14, 0, vurus);

  return (
    <Tuval g={genislik} vb={[520, 300]} style={style}>
      <g
        transform={`translate(260 ${(150 + dusY).toFixed(1)}) rotate(${KESIK_ACI}) scale(${olcek.toFixed(3)})`}
        opacity={Math.min(1, k * 4)}
      >
        {/* Sert kesme kâğıt gölge */}
        <rect x={-166} y={-56} width={348} height={128} fill={R.murekkep} />

        {/* Damga ana gövdesi */}
        <rect
          x={-174}
          y={-64}
          width={348}
          height={128}
          fill={vurgu}
          stroke={R.murekkep}
          strokeWidth={9}
        />

        {/* Çift çerçeve iç çizgisi */}
        <rect
          x={-158}
          y={-48}
          width={316}
          height={96}
          fill="none"
          stroke={vt.ustu}
          strokeWidth={5}
        />

        {/* Köşe mühür çentikleri */}
        <rect x={-150} y={-40} width={10} height={10} fill={vt.ustu} />
        <rect x={140} y={-40} width={10} height={10} fill={vt.ustu} />
        <rect x={-150} y={30} width={10} height={10} fill={vt.ustu} />
        <rect x={140} y={30} width={10} height={10} fill={vt.ustu} />

        {/* Damga metni */}
        <SiganYazi
          metin={buyuk(metin)}
          x={0}
          y={24}
          maksG={282}
          boyut={68}
          minBoyut={20}
          renk={vt.ustu}
          aralik={0.06}
        />
      </g>
    </Tuval>
  );
};

/* ============================================================================
 * 14. Balon — konuşma balonu
 * ========================================================================== */

export type BalonProps = NesneOrtak & {
  metin: string;
  yon?: 'sol' | 'sag';
};

export const Balon: React.FC<BalonProps> = ({
  metin,
  yon = 'sol',
  genislik = 360,
  vurgu = R.kirmizi,
  p = 1,
  style,
}) => {
  const k = sinir(p);
  const giris = E.cikis(k);
  const olcek = karis(0.25, 1, giris);
  const sol = yon === 'sol';
  const pivotX = sol ? 56 : 396;

  // Tek parça gövde + kuyruk yolu (dikişsiz kontur)
  const yol = sol
    ? 'M36,20 L414,20 Q430,20 430,36 L430,170 Q430,186 414,186 L142,186 L54,236 L86,186 L36,186 Q20,186 20,170 L20,36 Q20,20 36,20 Z'
    : 'M36,20 L414,20 Q430,20 430,36 L430,170 Q430,186 414,186 L364,186 L396,236 L308,186 L36,186 Q20,186 20,170 L20,36 Q20,20 36,20 Z';

  const satirlar = satirBol(metin, 3, 15.5);
  const boyut = satirlar.length === 1 ? 34 : satirlar.length === 2 ? 29 : 24;
  const satirAra = satirlar.length === 3 ? 31 : 38;
  const toplamY = (satirlar.length - 1) * satirAra;
  const basY = 104 - toplamY / 2 + boyut * 0.34;

  return (
    <Tuval g={genislik} vb={[460, 260]} style={style}>
      <g
        transform={`translate(${pivotX} 232) scale(${olcek.toFixed(3)}) translate(${-pivotX} -232)`}
        opacity={Math.min(1, k * 4)}
      >
        {/* Sert sağ-alt gölge */}
        <path d={yol} fill={R.murekkep} transform="translate(12 14)" />

        {/* Konuşma balonu gövdesi */}
        <path
          d={yol}
          fill={TON.kagitAcik}
          stroke={R.murekkep}
          strokeWidth={8}
          strokeLinejoin="miter"
        />

        {/* Yan vurgu şeridi */}
        <rect
          x={sol ? 36 : 402}
          y={40}
          width={12}
          height={126}
          fill={vurgu}
        />

        {/* Metin satırları */}
        {satirlar.map((s, i) => (
          <SiganYazi
            key={i}
            metin={s}
            x={sol ? 232 : 218}
            y={basY + i * satirAra}
            maksG={334}
            boyut={boyut}
            minBoyut={14}
            agirlik={800}
            renk={R.murekkep}
          />
        ))}
      </g>
    </Tuval>
  );
};

/* ============================================================================
 * Katalog Kaydı
 * ========================================================================== */

export const INSAN: Record<string, NesneKaydi> = {
  Siluet: {
    Bilesen: Siluet,
    oran: 360 / 420,
    aciklama: 'Yüzsüz omuz-baş silueti; meslek ve kimlik ayırt edici aksesuarlarla.',
    ozellikler: {
      tur: "'kadin' | 'erkek' | 'doktor' | 'polis' | 'isci' | 'takim'",
      renk: 'İsteğe bağlı gövde dolgusu (varsayılan R.komur)',
    },
    ornekler: [
      {tur: 'kadin'},
      {tur: 'erkek'},
      {tur: 'doktor'},
      {tur: 'polis'},
      {tur: 'isci'},
      {tur: 'takim'},
    ],
  },
  Ayakta: {
    Bilesen: Ayakta,
    oran: 280 / 560,
    aciklama: 'Tam boy yüzsüz insan silueti.',
    ozellikler: {
      tur: "'erkek' | 'kadin' | 'doktor' | 'polis'",
      renk: 'İsteğe bağlı gövde dolgusu (varsayılan R.komur)',
    },
    ornekler: [
      {tur: 'erkek'},
      {tur: 'kadin'},
      {tur: 'doktor'},
      {tur: 'polis'},
    ],
  },
  Kalabalik: {
    Bilesen: Kalabalik,
    oran: 560 / 320,
    aciklama: 'Ön ve arka iki sıra omuz omuza kalabalık silueti.',
    ozellikler: {
      sayi: '3..12 arası kişi sayısı (varsayılan 7)',
    },
    ornekler: [{sayi: 3}, {sayi: 7}, {sayi: 12}],
  },
  El: {
    Bilesen: El,
    oran: 560 / 400,
    aciklama: 'Kol manşetiyle 5 parmaklı kesme kâğıt el; çıplak ya da eldivenli.',
    ozellikler: {
      poz: "'isaret' | 'avuc' | 'yumruk' | 'tutan'",
      eldiven: 'Eldivenli çizim (boolean, varsayılan false)',
    },
    ornekler: [
      {poz: 'isaret'},
      {poz: 'avuc'},
      {poz: 'yumruk'},
      {poz: 'tutan'},
      {poz: 'avuc', eldiven: true},
    ],
  },
  Belge: {
    Bilesen: Belge,
    oran: 360 / 460,
    aciklama: 'Köşesi kıvrık resmî kâğıt; satırlar p ile yazılır.',
    ozellikler: {
      baslik: 'İsteğe bağlı üst başlık metni',
      satir: 'Gövde satır sayısı (1..8, varsayılan 5)',
      imza: 'Alt solda imza çizgisi (boolean)',
      muhur: 'Alt sağda resmî mühür ve kurdele (boolean)',
    },
    ornekler: [
      {baslik: 'TUTANAK', satir: 5, imza: true, muhur: true},
      {satir: 4},
      {baslik: 'RAPOR', satir: 6, imza: true},
    ],
  },
  Gazete: {
    Bilesen: Gazete,
    oran: 420 / 520,
    aciklama: 'Dikey katlı gazete ön sayfası; çok satırlı manşet, sütunlar ve foto kutusu.',
    ozellikler: {
      ad: 'Üst gazete adı (varsayılan "GAZETE")',
      manset: 'Kalın manşet metni (2-3 satıra bölünür)',
      foto: 'Fotoğraf kutusu gösterimi (boolean, varsayılan true)',
    },
    ornekler: [
      {manset: 'KENTTE YENİ DÖNEM BAŞLIYOR', foto: true},
      {ad: 'BÜLTEN', manset: 'ARŞİV KAYITLARI YENİDEN AÇILDI', foto: false},
    ],
  },
  Kupur: {
    Bilesen: Kupur,
    oran: 540 / 340,
    aciklama: 'Yırtık ve kesik kenarlı gazete kupürü; vurguKelime fosforlu kalemle çizilir.',
    ozellikler: {
      metin: 'Kupür içindeki yazı',
      vurguKelime: 'Arkası fosforlu kalemle p ile çizilecek kelime veya ifade',
    },
    ornekler: [
      {metin: 'Kayıtlarda tek bir ayrıntı gözden kaçmıştı.', vurguKelime: 'ayrıntı'},
      {metin: 'Arşivden çıkan tek satırlık not.'},
    ],
  },
  Dosya: {
    Bilesen: Dosya,
    oran: 420 / 380,
    aciklama: 'Manila klasör; p ile kapağı açılıp içinden kâğıt çıkar.',
    ozellikler: {
      etiket: 'İsteğe bağlı ön kapak etiket yazısı',
    },
    ornekler: [{etiket: 'DOSYA'}, {}],
  },
  Zarf: {
    Bilesen: Zarf,
    oran: 420 / 380,
    aciklama: 'Kesme kâğıt zarf; p ile kapağı açılıp içindeki mektup yükselir.',
    ozellikler: {},
    ornekler: [{}, {p: 0}],
  },
  Takvim: {
    Bilesen: Takvim,
    oran: 340 / 420,
    aciklama: 'Duvar takvimi yaprağı; p ile üst sayfa koparak yenisini açar.',
    ozellikler: {
      ust: 'Üst şerit metni (ay vb.)',
      gun: 'İri gün metni',
    },
    ornekler: [
      {ust: 'OCAK', gun: '14'},
      {ust: 'EKİM', gun: '29'},
    ],
  },
  Kimlik: {
    Bilesen: Kimlik,
    oran: 460 / 300,
    aciklama: 'Fotoğraf siluetli kimlik kartı; ad verilmezse çizgi görünür.',
    ozellikler: {
      ad: 'İsteğe bağlı ad metni (yoksa kalın çizgi)',
      tur: "'kadin' | 'erkek' (varsayılan 'erkek')",
    },
    ornekler: [
      {ad: 'AD SOYAD', tur: 'kadin'},
      {ad: 'AD SOYAD', tur: 'erkek'},
      {tur: 'kadin'},
    ],
  },
  Cerceve: {
    Bilesen: Cerceve,
    oran: 440 / 400,
    aciklama: 'Çivi ve iple asılı duvar çerçevesi; p ile hafif sallanıp düzelir.',
    ozellikler: {
      cocuk: "'bos' | 'portre' | 'manzara' (varsayılan 'bos')",
    },
    ornekler: [{cocuk: 'bos'}, {cocuk: 'portre'}, {cocuk: 'manzara'}],
  },
  Damga: {
    Bilesen: Damga,
    oran: 520 / 300,
    aciklama: 'Eğik çift çizgili mürekkep damga izi; p ile yukarıdan vurur.',
    ozellikler: {
      metin: 'Damga içindeki metin',
    },
    ornekler: [{metin: 'ONAYLI'}, {metin: 'GİZLİ'}],
  },
  Balon: {
    Bilesen: Balon,
    oran: 460 / 260,
    aciklama: 'Kesme kâğıt konuşma balonu.',
    ozellikler: {
      metin: 'Balon içindeki konuşma metni',
      yon: "'sol' | 'sag' kuyruk yönü (varsayılan 'sol')",
    },
    ornekler: [
      {metin: 'Burada bir terslik var.', yon: 'sol'},
      {metin: 'Tüm kayıtlar doğrulandı.', yon: 'sag'},
    ],
  },
};
