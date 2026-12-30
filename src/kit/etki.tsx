import React from 'react';
import {BOY, E, EN, rast} from './temel';
import {useVideoZamani} from './zaman';

/** Merkezden dışa doğru fırlayan hız ışınları. p: 0..1 ilerleme. */
export const HizCizgileri: React.FC<{
  p: number;
  renk: string;
  tohum?: number;
  merkez?: [number, number];
  sayi?: number;
}> = ({p, renk, tohum = 1, merkez = [EN / 2, BOY / 2], sayi = 26}) => {
  if (!(p >= 0 && p < 1)) return null;
  const [cx, cy] = merkez;
  const ic = 420 + 900 * E.cikis(p);
  return (
    <svg width={EN} height={BOY} viewBox={`0 0 ${EN} ${BOY}`} style={{position: 'absolute', inset: 0, opacity: 1 - p, pointerEvents: 'none'}}>
      {Array.from({length: sayi}, (_, i) => {
        const s = tohum * 131 + i * 17;
        const aci = (((i + rast(s + 1) * 0.7) * 360) / sayi) * (Math.PI / 180);
        const uz = (260 + 420 * rast(s + 2)) * (1 - p);
        const dis = ic + uz;
        const yw = (10 + 26 * rast(s + 3)) / 2;
        const dx = Math.cos(aci);
        const dy = Math.sin(aci);
        const px = -dy;
        const py = dx;
        const x0 = cx + dx * ic;
        const y0 = cy + dy * ic;
        const x1 = cx + dx * dis + px * yw;
        const y1 = cy + dy * dis + py * yw;
        const x2 = cx + dx * dis - px * yw;
        const y2 = cy + dy * dis - py * yw;
        return (
          <polygon
            key={i}
            points={`${x0.toFixed(1)},${y0.toFixed(1)} ${x1.toFixed(1)},${y1.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`}
            fill={renk}
          />
        );
      })}
    </svg>
  );
};

/** Merkezden saçılan, dönen ve düşen düz kâğıt parçaları. p: 0..1 ilerleme. */
export const Sacilim: React.FC<{
  p: number;
  renkler: string[];
  tohum?: number;
  merkez?: [number, number];
  sayi?: number;
  yol?: number;
}> = ({p, renkler, tohum = 1, merkez = [EN / 2, BOY / 2], sayi = 22, yol = 900}) => {
  if (!(p >= 0 && p < 1) || renkler.length === 0) return null;
  const [cx, cy] = merkez;
  const op = p < 0.7 ? 1 : (1 - p) / 0.3;
  const ep = E.cikis(p);
  return (
    <svg width={EN} height={BOY} viewBox={`0 0 ${EN} ${BOY}`} style={{position: 'absolute', inset: 0, opacity: op, pointerEvents: 'none'}}>
      {Array.from({length: sayi}, (_, i) => {
        const s = tohum * 197 + i * 29;
        const aci = rast(s + 1) * Math.PI * 2;
        const u = yol * (0.45 + 0.55 * rast(s + 2)) * ep;
        const x = cx + Math.cos(aci) * u;
        const y = cy + Math.sin(aci) * u + 520 * p * p;
        const don = (rast(s + 3) - 0.5) * 720 * p;
        const hw = (22 + 38 * rast(s + 4)) / 2;
        const hh = (22 + 38 * rast(s + 5)) / 2;
        const k: [number, number][] = [
          [-hw * (0.75 + 0.4 * rast(s + 6)), -hh * (0.75 + 0.4 * rast(s + 7))],
          [hw * (0.75 + 0.4 * rast(s + 8)), -hh * (0.75 + 0.4 * rast(s + 9))],
          [hw * (0.75 + 0.4 * rast(s + 10)), hh * (0.75 + 0.4 * rast(s + 11))],
          [-hw * (0.75 + 0.4 * rast(s + 12)), hh * (0.75 + 0.4 * rast(s + 13))],
        ];
        const pts = k.map(([ax, ay]) => `${ax.toFixed(1)},${ay.toFixed(1)}`).join(' ');
        return (
          <polygon
            key={i}
            points={pts}
            fill={renkler[i % renkler.length]}
            transform={`translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${don.toFixed(1)})`}
          />
        );
      })}
    </svg>
  );
};

/** İçeriği saniyede 12 kez küçük miktarda oynatır; duran nesneye elle yapılmış hareket hissi verir. */
export const Titrek: React.FC<{
  guc?: number;
  tohum?: number;
  style?: React.CSSProperties;
  children: React.ReactNode;
}> = ({guc = 1, tohum = 1, style, children}) => {
  const {sn} = useVideoZamani();
  const k = Math.floor(sn * 12);
  const b = tohum * 97 + k * 3;
  const x = (rast(b) - 0.5) * 4 * guc;
  const y = (rast(b + 1) - 0.5) * 4 * guc;
  const r = (rast(b + 2) - 0.5) * 1 * guc;
  const don = `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) rotate(${r.toFixed(2)}deg)`;
  return (
    <div style={{...style, transform: style?.transform ? `${style.transform} ${don}` : don}}>
      {children}
    </div>
  );
};
