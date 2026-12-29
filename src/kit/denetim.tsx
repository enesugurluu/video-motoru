import React, {useLayoutEffect, useRef} from 'react';
import {continueRender, delayRender, useCurrentFrame} from 'remotion';
import {BOY, EN} from './temel';

export type Nokta = [number, number];

export type YaziOlcum = {
  metin: string;
  x: number;
  y: number;
  w: number;
  h: number;
  punto: number;
  /** Yazının tuvaldeki dönüşü (radyan) */
  aci: number;
  renk: string;
  op: number;
  blok: string;
  muaf: boolean;
  kirpik?: boolean;
};

export type LevhaOlcum = {
  koseler: [Nokta, Nokta, Nokta, Nokta];
  renk: string;
  blok: string;
};

export type ZeminOlcum = {
  koseler: [Nokta, Nokta, Nokta, Nokta];
  renk: string;
  clip: boolean;
  blok: string;
  clip_kutu?: [number, number, number, number];
};

export type KareOlcum = {
  kare: number;
  yazilar: YaziOlcum[];
  levhalar: LevhaOlcum[];
  zeminler: ZeminOlcum[];
};

type Kutu = {l: number; t: number; r: number; b: number};
type Olcek = {kokRect: DOMRect; sx: number; sy: number};

const TUVAL_ALAN = EN * BOY;
const LEVHA_MIN = TUVAL_ALAN * 0.003;
const LEVHA_MAX = TUVAL_ALAN * 0.35;
const YUVARLA1 = (v: number) => Math.round(v * 10) / 10;
const YUVARLA3 = (v: number) => Math.round(v * 1000) / 1000;

const renkAlfa = (renk: string): number => {
  const s = renk.trim().toLowerCase();
  if (!s || s === 'none' || s === 'transparent') return 0;
  const m = s.match(/rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)/);
  if (m) {
    if (m[4] === undefined) return 1;
    const raw = m[4].endsWith('%') ? parseFloat(m[4]) / 100 : parseFloat(m[4]);
    return Number.isFinite(raw) ? Math.max(0, Math.min(1, raw)) : 1;
  }
  if (s.startsWith('#')) {
    if (s.length === 5) return parseInt(s[4] + s[4], 16) / 255;
    if (s.length === 9) return parseInt(s.slice(7, 9), 16) / 255;
    return 1;
  }
  return 1;
};

const tuvalKokunuBul = (isaretci: HTMLElement | null): HTMLElement | null => {
  let el = isaretci?.parentElement ?? null;
  while (el && el !== document.documentElement) {
    if (Math.abs(el.offsetWidth - EN) < 2 && Math.abs(el.offsetHeight - BOY) < 2) return el;
    el = el.parentElement;
  }
  el = isaretci?.parentElement ?? null;
  while (el && el !== document.documentElement) {
    const r = el.getBoundingClientRect();
    if (Math.abs(r.width - EN) < 2 && Math.abs(r.height - BOY) < 2) return el;
    el = el.parentElement;
  }
  return isaretci?.parentElement ?? null;
};

const domYolu = (el: Element, kok: Element): string => {
  const parcalar: string[] = [];
  let cur: Element | null = el;
  while (cur && cur !== kok) {
    const p: Element | null = cur.parentElement;
    let idx = 0;
    if (p) {
      const cocuklar = p.children;
      for (let i = 0; i < cocuklar.length; i++) {
        if (cocuklar[i] === cur) {
          idx = i;
          break;
        }
      }
    }
    parcalar.push(`${cur.tagName.toLowerCase()}:${idx}`);
    cur = p;
  }
  parcalar.reverse();
  return parcalar.join('/');
};

const gizliVeyaOpaklik = (
  el: Element,
  kok: Element,
): {gizli: boolean; op: number; muaf: boolean} => {
  let op = 1;
  let muaf = false;
  const kendi = getComputedStyle(el);
  if (kendi.visibility !== 'visible') return {gizli: true, op: 0, muaf: false};
  let cur: Element | null = el;
  while (cur) {
    const cs = cur === el ? kendi : getComputedStyle(cur);
    if (cs.display === 'none') return {gizli: true, op: 0, muaf: false};
    const o = parseFloat(cs.opacity);
    if (Number.isFinite(o)) op *= o;
    if (cur.getAttribute('data-denetim') === 'muaf') muaf = true;
    if (cur === kok) break;
    cur = cur.parentElement;
  }
  return {gizli: false, op, muaf};
};

const birlesikMatris = (el: Element, kok: Element): DOMMatrix => {
  const zincir: Element[] = [];
  let cur: Element | null = el;
  while (cur && cur !== kok) {
    zincir.push(cur);
    cur = cur.parentElement;
  }
  let m = new DOMMatrix();
  for (let i = zincir.length - 1; i >= 0; i--) {
    const t = getComputedStyle(zincir[i]).transform;
    if (t && t !== 'none') {
      try {
        m = m.multiply(new DOMMatrix(t));
      } catch {
        // Geçersiz matris yok sayılır
      }
    }
  }
  return m;
};

const matrisOlcegi = (m: DOMMatrix, sx = 1, sy = 1): number => {
  const ox = Math.hypot(m.a * sx, m.b * sy);
  const oy = Math.hypot(m.c * sx, m.d * sy);
  return Math.sqrt(ox * oy);
};

const kesisim = (a: Kutu, b: Kutu): Kutu | null => {
  const l = Math.max(a.l, b.l);
  const t = Math.max(a.t, b.t);
  const r = Math.min(a.r, b.r);
  const bt = Math.min(a.b, b.b);
  if (r - l <= 0.1 || bt - t <= 0.1) return null;
  return {l, t, r, b: bt};
};

const degerCoz = (ham: string, boyut: number, pxOlcek: number): number | null => {
  const s = ham.trim();
  if (s === '0') return 0;
  if (s.endsWith('%')) {
    const v = parseFloat(s);
    return Number.isFinite(v) ? (v / 100) * boyut : null;
  }
  if (s.endsWith('px')) {
    const v = parseFloat(s);
    return Number.isFinite(v) ? v * pxOlcek : null;
  }
  const v = parseFloat(s);
  return Number.isFinite(v) ? v * pxOlcek : null;
};

type ClipSonuc =
  | {durum: 'yok'}
  | {durum: 'tam_kirpik'}
  | {durum: 'kismi'; kutu?: Kutu; kesinKutu?: Kutu};

const clipCoz = (
  clipPath: string,
  ancRect: DOMRect,
  ancEl: Element,
  kok: Element,
  olcek: Olcek,
): ClipSonuc => {
  const s = clipPath.trim();
  if (!s || s === 'none') return {durum: 'yok'};
  if (ancRect.width <= 0.1 || ancRect.height <= 0.1) return {durum: 'tam_kirpik'};

  const m = birlesikMatris(ancEl, kok);
  const pxX = Math.hypot(m.a, m.b) / olcek.sx;
  const pxY = Math.hypot(m.c, m.d) / olcek.sy;

  const insetM = s.match(/^inset\(([^)]+)\)/);
  if (insetM) {
    const govde = insetM[1].split(/\bround\b/i)[0].trim();
    const tok = govde.split(/\s+/).filter(Boolean);
    if (tok.length >= 1 && tok.length <= 4) {
      const tStr = tok[0];
      const rStr = tok[1] ?? tok[0];
      const bStr = tok[2] ?? tok[0];
      const lStr = tok[3] ?? tok[1] ?? tok[0];
      const top = degerCoz(tStr, ancRect.height, pxY);
      const right = degerCoz(rStr, ancRect.width, pxX);
      const bottom = degerCoz(bStr, ancRect.height, pxY);
      const left = degerCoz(lStr, ancRect.width, pxX);
      if (top !== null && right !== null && bottom !== null && left !== null) {
        const l = ancRect.left + left;
        const r = ancRect.right - right;
        const t = ancRect.top + top;
        const b = ancRect.bottom - bottom;
        if (r - l <= 0.1 || b - t <= 0.1) return {durum: 'tam_kirpik'};
        return {durum: 'kismi', kutu: {l, t, r, b}, kesinKutu: {l, t, r, b}};
      }
    }
    return {durum: 'kismi'};
  }

  const polyM = s.match(/^polygon\(([^)]+)\)/);
  if (polyM) {
    const parcalar = polyM[1].split(',').map((p) => p.trim()).filter(Boolean);
    const ilk = parcalar[0]?.toLowerCase();
    const noktalarStr = ilk === 'nonzero' || ilk === 'evenodd' ? parcalar.slice(1) : parcalar;
    if (noktalarStr.length < 3) return {durum: 'tam_kirpik'};
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    let gecerli = true;
    for (const np of noktalarStr) {
      const xy = np.split(/\s+/).filter(Boolean);
      if (xy.length !== 2) {
        gecerli = false;
        break;
      }
      const x = degerCoz(xy[0], ancRect.width, pxX);
      const y = degerCoz(xy[1], ancRect.height, pxY);
      if (x === null || y === null) {
        gecerli = false;
        break;
      }
      const gx = ancRect.left + x;
      const gy = ancRect.top + y;
      if (gx < minX) minX = gx;
      if (gy < minY) minY = gy;
      if (gx > maxX) maxX = gx;
      if (gy > maxY) maxY = gy;
    }
    if (gecerli) {
      if (maxX - minX <= 0.1 || maxY - minY <= 0.1) return {durum: 'tam_kirpik'};
      return {durum: 'kismi', kutu: {l: minX, t: minY, r: maxX, b: maxY}};
    }
    return {durum: 'kismi'};
  }

  if (/^circle\(\s*0(?:px|%)?\b/i.test(s)) return {durum: 'tam_kirpik'};
  return {durum: 'kismi'};
};

const kirpmaUygula = (
  kutu: Kutu,
  el: Element,
  kok: Element,
  olcek: Olcek,
): {kutu: Kutu | null; kirpik: boolean} => {
  let guncel: Kutu = {...kutu};
  let kirpik = false;
  let cur: Element | null = el;
  while (cur) {
    const cs = getComputedStyle(cur);
    const ancRect = cur.getBoundingClientRect();

    if (cur !== el) {
      const ovX = cs.overflowX === 'hidden' || cs.overflowX === 'clip';
      const ovY = cs.overflowY === 'hidden' || cs.overflowY === 'clip';
      if (ovX || ovY) {
        const tamTuval =
          ancRect.width * olcek.sx >= EN - 4 && ancRect.height * olcek.sy >= BOY - 4;
        const hedef: Kutu = {
          l: ovX ? ancRect.left : -1e9,
          r: ovX ? ancRect.right : 1e9,
          t: ovY ? ancRect.top : -1e9,
          b: ovY ? ancRect.bottom : 1e9,
        };
        const kes = kesisim(guncel, hedef);
        if (!kes) return {kutu: null, kirpik: true};
        if (!tamTuval) guncel = kes;
      }
    }

    if (cs.clipPath && cs.clipPath !== 'none') {
      const c = clipCoz(cs.clipPath, ancRect, cur, kok, olcek);
      if (c.durum === 'tam_kirpik') return {kutu: null, kirpik: true};
      if (c.durum === 'kismi') {
        if (c.kesinKutu) {
          const icinde =
            guncel.l >= c.kesinKutu.l - 1 &&
            guncel.r <= c.kesinKutu.r + 1 &&
            guncel.t >= c.kesinKutu.t - 1 &&
            guncel.b <= c.kesinKutu.b + 1;
          if (!icinde) {
            const kes = kesisim(guncel, c.kesinKutu);
            if (!kes) return {kutu: null, kirpik: true};
            guncel = kes;
            kirpik = true;
          }
        } else if (c.kutu) {
          const kes = kesisim(guncel, c.kutu);
          if (!kes) return {kutu: null, kirpik: true};
          kirpik = true;
        } else {
          kirpik = true;
        }
      }
    }

    if (cur === kok) break;
    cur = cur.parentElement;
  }
  return {kutu: guncel, kirpik};
};

const tuvaleCevir = (k: Kutu, olcek: Olcek): Kutu => ({
  l: (k.l - olcek.kokRect.left) * olcek.sx,
  t: (k.t - olcek.kokRect.top) * olcek.sy,
  r: (k.r - olcek.kokRect.left) * olcek.sx,
  b: (k.b - olcek.kokRect.top) * olcek.sy,
});

const cokgenAlani = (koseler: [Nokta, Nokta, Nokta, Nokta]): number => {
  let s = 0;
  for (let i = 0; i < 4; i++) {
    const [x1, y1] = koseler[i];
    const [x2, y2] = koseler[(i + 1) % 4];
    s += x1 * y2 - x2 * y1;
  }
  return Math.abs(s) * 0.5;
};

const htmlKoseleri = (
  el: HTMLElement,
  kok: HTMLElement,
  olcek: Olcek,
): [Nokta, Nokta, Nokta, Nokta] | null => {
  const w = el.offsetWidth;
  const h = el.offsetHeight;
  if (w <= 0 || h <= 0) return null;
  const r = el.getBoundingClientRect();
  if (r.width <= 0.1 && r.height <= 0.1) return null;

  const cx = ((r.left + r.right) * 0.5 - olcek.kokRect.left) * olcek.sx;
  const cy = ((r.top + r.bottom) * 0.5 - olcek.kokRect.top) * olcek.sy;
  const m = birlesikMatris(el, kok);

  if (m.is2D) {
    const ux = (m.a * w) * 0.5;
    const uy = (m.b * w) * 0.5;
    const vx = (m.c * h) * 0.5;
    const vy = (m.d * h) * 0.5;
    const tahminiW = 2 * (Math.abs(ux) + Math.abs(vx));
    const tahminiH = 2 * (Math.abs(uy) + Math.abs(vy));
    const gercekW = r.width * olcek.sx;
    const gercekH = r.height * olcek.sy;
    if (Math.abs(tahminiW - gercekW) <= 8 && Math.abs(tahminiH - gercekH) <= 8) {
      return [
        [YUVARLA1(cx - ux - vx), YUVARLA1(cy - uy - vy)],
        [YUVARLA1(cx + ux - vx), YUVARLA1(cy + uy - vy)],
        [YUVARLA1(cx + ux + vx), YUVARLA1(cy + uy + vy)],
        [YUVARLA1(cx - ux + vx), YUVARLA1(cy - uy + vy)],
      ];
    }
  }

  const tk = tuvaleCevir({l: r.left, t: r.top, r: r.right, b: r.bottom}, olcek);
  return [
    [YUVARLA1(tk.l), YUVARLA1(tk.t)],
    [YUVARLA1(tk.r), YUVARLA1(tk.t)],
    [YUVARLA1(tk.r), YUVARLA1(tk.b)],
    [YUVARLA1(tk.l), YUVARLA1(tk.b)],
  ];
};

const svgRectKoseleri = (
  el: SVGRectElement,
  olcek: Olcek,
): [Nokta, Nokta, Nokta, Nokta] | null => {
  const x = el.x.baseVal.value;
  const y = el.y.baseVal.value;
  const w = el.width.baseVal.value;
  const h = el.height.baseVal.value;
  if (w <= 0 || h <= 0) return null;
  const ctm = el.getScreenCTM();
  if (!ctm) return null;
  const cevir = (lx: number, ly: number): Nokta => {
    const px = ctm.a * lx + ctm.c * ly + ctm.e;
    const py = ctm.b * lx + ctm.d * ly + ctm.f;
    return [
      YUVARLA1((px - olcek.kokRect.left) * olcek.sx),
      YUVARLA1((py - olcek.kokRect.top) * olcek.sy),
    ];
  };
  return [cevir(x, y), cevir(x + w, y), cevir(x + w, y + h), cevir(x, y + h)];
};

const BLOK_DISPLAY = new Set(['block', 'flex', 'grid', 'list-item', 'table', 'table-cell', 'flow-root']);

const grupAnahtariBul = (
  el: Element,
  kok: HTMLElement,
): {grup: Element; kesikYari: Element | null} => {
  if (el instanceof SVGElement) {
    const svgMetin = el.closest('text');
    if (svgMetin && kok.contains(svgMetin)) return {grup: svgMetin, kesikYari: null};
  }

  let aday: Element | null = el;
  while (aday && aday !== kok) {
    const d = getComputedStyle(aday).display;
    if (BLOK_DISPLAY.has(d)) break;
    aday = aday.parentElement;
  }
  if (!aday || aday === kok) return {grup: el, kesikYari: null};

  // Sayac haneleri gibi inline-block içindeki display:block yapıları üst bloğa çıkar.
  let kontrol: Element | null = aday.parentElement;
  let inlineBlokAtasi: Element | null = null;
  while (kontrol && kontrol !== kok) {
    const d = getComputedStyle(kontrol).display;
    if (d === 'inline-block' || d === 'inline-flex') {
      inlineBlokAtasi = kontrol;
    }
    kontrol = kontrol.parentElement;
  }
  if (inlineBlokAtasi) {
    let ust = inlineBlokAtasi.parentElement;
    while (ust && ust !== kok) {
      if (BLOK_DISPLAY.has(getComputedStyle(ust).display)) {
        aday = ust;
        break;
      }
      ust = ust.parentElement;
    }
  }

  // Kesik bileşeninin aynı metni taşıyan iki clipPath kopyasını tek kayıtta birleştir.
  let kesikYari: Element | null = null;
  const p = aday.parentElement;
  if (
    p &&
    p !== kok &&
    p.children.length === 2 &&
    getComputedStyle(aday).clipPath !== 'none'
  ) {
    const c0 = p.children[0];
    const c1 = p.children[1];
    if (
      getComputedStyle(c0).clipPath !== 'none' &&
      getComputedStyle(c1).clipPath !== 'none' &&
      (c0.textContent ?? '').trim() === (c1.textContent ?? '').trim()
    ) {
      kesikYari = aday;
      aday = p;
    }
  }

  return {grup: aday, kesikYari};
};

const kenarlikRengi = (cs: CSSStyleDeclaration): string | null => {
  const kenarlar: [string, string, string][] = [
    [cs.borderTopWidth, cs.borderTopStyle, cs.borderTopColor],
    [cs.borderRightWidth, cs.borderRightStyle, cs.borderRightColor],
    [cs.borderBottomWidth, cs.borderBottomStyle, cs.borderBottomColor],
    [cs.borderLeftWidth, cs.borderLeftStyle, cs.borderLeftColor],
  ];
  for (const [w, stil, renk] of kenarlar) {
    if (stil !== 'none' && stil !== 'hidden' && parseFloat(w) >= 1 && renkAlfa(renk) > 0.05) {
      return renk;
    }
  }
  return null;
};

const zeminClipBilgisi = (
  el: Element,
  kok: HTMLElement,
  olcek: Olcek,
): {clip: boolean; clipKutu?: [number, number, number, number]} => {
  let clip = false;
  let kesin: Kutu | null = null;
  let belirsiz = false;
  let cur: Element | null = el;
  while (cur) {
    const cs = getComputedStyle(cur);
    if (cs.clipPath && cs.clipPath !== 'none') {
      clip = true;
      const c = clipCoz(cs.clipPath, cur.getBoundingClientRect(), cur, kok, olcek);
      if (c.durum === 'kismi' && c.kesinKutu) {
        const tk = tuvaleCevir(c.kesinKutu, olcek);
        kesin = kesin ? kesisim(kesin, tk) : tk;
      } else {
        belirsiz = true;
      }
    }
    if (cur === kok) break;
    cur = cur.parentElement;
  }
  if (clip && !belirsiz && kesin) {
    return {
      clip: true,
      clipKutu: [
        YUVARLA1(kesin.l),
        YUVARLA1(kesin.t),
        YUVARLA1(kesin.r - kesin.l),
        YUVARLA1(kesin.b - kesin.t),
      ],
    };
  }
  return {clip};
};

type GrupBirikim = {
  parcalar: string[];
  kesikIlkYari: Element | null;
  l: number;
  t: number;
  r: number;
  b: number;
  punto: number;
  aci: number;
  renk: string;
  op: number;
  blok: string;
  muaf: boolean;
  kirpik: boolean;
};

const olcTuval = (kok: HTMLElement, kare: number, isaretci: HTMLElement | null): KareOlcum => {
  const kokRect = kok.getBoundingClientRect();
  const sx = kokRect.width > 0 ? EN / kokRect.width : 1;
  const sy = kokRect.height > 0 ? BOY / kokRect.height : 1;
  const olcek: Olcek = {kokRect, sx, sy};

  // 1. Yazılar
  const gruplar = new Map<Element, GrupBirikim>();
  const walker = document.createTreeWalker(kok, NodeFilter.SHOW_TEXT);
  let dugum: Node | null = walker.nextNode();
  while (dugum) {
    const ham = dugum.nodeValue ?? '';
    const el = dugum.parentElement;
    if (
      ham.trim() &&
      el &&
      el !== isaretci &&
      el.tagName !== 'SCRIPT' &&
      el.tagName !== 'STYLE'
    ) {
      const durum = gizliVeyaOpaklik(el, kok);
      if (!durum.gizli) {
        const cs = getComputedStyle(el);
        const svgMi = el instanceof SVGElement;
        const renk = svgMi ? cs.getPropertyValue('fill') || cs.color : cs.color;
        const fillOp = svgMi ? parseFloat(cs.getPropertyValue('fill-opacity') || '1') : 1;
        const op = durum.op * renkAlfa(renk) * (Number.isFinite(fillOp) ? fillOp : 1);

        if (op >= 0.05) {
          const aralik = document.createRange();
          aralik.selectNodeContents(dugum);
          const dikdortgenler = Array.from(aralik.getClientRects()).filter(
            (rc) => rc.width > 0.1 && rc.height > 0.1,
          );
          if (dikdortgenler.length > 0) {
            let l = Infinity;
            let t = Infinity;
            let r = -Infinity;
            let b = -Infinity;
            for (const rc of dikdortgenler) {
              if (rc.left < l) l = rc.left;
              if (rc.top < t) t = rc.top;
              if (rc.right > r) r = rc.right;
              if (rc.bottom > b) b = rc.bottom;
            }
            const kirp = kirpmaUygula({l, t, r, b}, el, kok, olcek);
            if (kirp.kutu) {
              const tk = tuvaleCevir(kirp.kutu, olcek);
              const fs = parseFloat(cs.fontSize) || 0;
              let olcekCarpan = 1;
              let aci = 0;
              if (el instanceof SVGGraphicsElement) {
                const ctm = el.getScreenCTM();
                if (ctm) {
                  olcekCarpan = matrisOlcegi(ctm, sx, sy);
                  aci = Math.atan2(ctm.b * sy, ctm.a * sx);
                }
              } else {
                const m = birlesikMatris(el, kok);
                olcekCarpan = matrisOlcegi(m);
                aci = Math.atan2(m.b, m.a);
              }
              const punto = fs * olcekCarpan;

              const {grup, kesikYari} = grupAnahtariBul(el, kok);
              const mevcut = gruplar.get(grup);
              if (!mevcut) {
                gruplar.set(grup, {
                  parcalar: [ham],
                  kesikIlkYari: kesikYari,
                  l: tk.l,
                  t: tk.t,
                  r: tk.r,
                  b: tk.b,
                  punto,
                  aci,
                  renk,
                  op,
                  blok: domYolu(grup, kok),
                  muaf: durum.muaf,
                  kirpik: kirp.kirpik,
                });
              } else {
                if (!kesikYari || mevcut.kesikIlkYari === kesikYari) {
                  mevcut.parcalar.push(ham);
                }
                if (tk.l < mevcut.l) mevcut.l = tk.l;
                if (tk.t < mevcut.t) mevcut.t = tk.t;
                if (tk.r > mevcut.r) mevcut.r = tk.r;
                if (tk.b > mevcut.b) mevcut.b = tk.b;
                if (punto > 0 && (mevcut.punto <= 0 || punto < mevcut.punto)) {
                  mevcut.punto = punto;
                }
                if (op > mevcut.op) mevcut.op = op;
                if (durum.muaf) mevcut.muaf = true;
                if (kirp.kirpik) mevcut.kirpik = true;
              }
            }
          }
        }
      }
    }
    dugum = walker.nextNode();
  }

  const yazilar: YaziOlcum[] = [];
  for (const g of gruplar.values()) {
    const metin = g.parcalar.join('').replace(/\s+/g, ' ').trim();
    if (!metin) continue;
    const w = YUVARLA1(g.r - g.l);
    const h = YUVARLA1(g.b - g.t);
    if (w <= 0 || h <= 0) continue;
    const kayit: YaziOlcum = {
      metin,
      x: YUVARLA1(g.l),
      y: YUVARLA1(g.t),
      w,
      h,
      punto: YUVARLA1(g.punto),
      aci: Math.round(g.aci * 10000) / 10000,
      renk: g.renk,
      op: YUVARLA3(g.op),
      blok: g.blok,
      muaf: g.muaf,
    };
    if (g.kirpik) kayit.kirpik = true;
    yazilar.push(kayit);
  }

  // 2. Levhalar ve Zeminler
  const levhalar: LevhaOlcum[] = [];
  const zeminler: ZeminOlcum[] = [];
  const tumOgeler = kok.querySelectorAll('*');
  for (const el of Array.from(tumOgeler)) {
    if (el === isaretci) continue;
    const tag = el.tagName;
    if (tag === 'AUDIO' || tag === 'STYLE' || tag === 'SCRIPT') continue;

    const durum = gizliVeyaOpaklik(el, kok);
    if (durum.gizli || durum.op <= 0.5) continue;

    const cs = getComputedStyle(el);

    if (el instanceof HTMLElement) {
      const bg = cs.backgroundColor;
      const bgAlfa = renkAlfa(bg);
      const kenar = kenarlikRengi(cs);
      const bgOpak = bgAlfa >= 0.95 && durum.op >= 0.95;

      // Zemin: dönüşümden önce en az 1080x1900 ve opak arka plan
      if (bgOpak && el.offsetWidth >= EN && el.offsetHeight >= 1900) {
        const koseler = htmlKoseleri(el, kok, olcek);
        if (koseler) {
          const cb = zeminClipBilgisi(el, kok, olcek);
          const kayit: ZeminOlcum = {
            koseler,
            renk: bg,
            clip: cb.clip,
            blok: domYolu(el, kok),
          };
          if (cb.clipKutu) kayit.clip_kutu = cb.clipKutu;
          zeminler.push(kayit);
        }
      }

      // Levha: arka plan rengi veya kenarlığı olan, alanı %0,3-%35 arası, op>0.5
      const levhaRenk = bgAlfa > 0.05 ? bg : kenar;
      if (levhaRenk) {
        const koseler = htmlKoseleri(el, kok, olcek);
        if (koseler) {
          const alan = cokgenAlani(koseler);
          if (alan >= LEVHA_MIN && alan <= LEVHA_MAX) {
            const r = el.getBoundingClientRect();
            const kirp = kirpmaUygula(
              {l: r.left, t: r.top, r: r.right, b: r.bottom},
              el,
              kok,
              olcek,
            );
            if (kirp.kutu) {
              levhalar.push({
                koseler,
                renk: levhaRenk,
                blok: domYolu(el, kok),
              });
            }
          }
        }
      }
    } else if (el instanceof SVGRectElement) {
      const fill = cs.getPropertyValue('fill');
      const fillOp = parseFloat(cs.getPropertyValue('fill-opacity') || '1');
      const fillAlfa = renkAlfa(fill) * (Number.isFinite(fillOp) ? fillOp : 1);
      const stroke = cs.getPropertyValue('stroke');
      const strokeW = parseFloat(cs.getPropertyValue('stroke-width') || '0');
      const strokeOp = parseFloat(cs.getPropertyValue('stroke-opacity') || '1');
      const strokeAlfa =
        strokeW >= 1 ? renkAlfa(stroke) * (Number.isFinite(strokeOp) ? strokeOp : 1) : 0;

      if (fillAlfa >= 0.95 && durum.op >= 0.95 && el.width.baseVal.value >= EN && el.height.baseVal.value >= 1900) {
        const koseler = svgRectKoseleri(el, olcek);
        if (koseler) {
          const cb = zeminClipBilgisi(el, kok, olcek);
          const kayit: ZeminOlcum = {
            koseler,
            renk: fill,
            clip: cb.clip,
            blok: domYolu(el, kok),
          };
          if (cb.clipKutu) kayit.clip_kutu = cb.clipKutu;
          zeminler.push(kayit);
        }
      }

      if (fillAlfa > 0.05 || strokeAlfa > 0.05) {
        const koseler = svgRectKoseleri(el, olcek);
        if (koseler) {
          const alan = cokgenAlani(koseler);
          if (alan >= LEVHA_MIN && alan <= LEVHA_MAX) {
            const r = el.getBoundingClientRect();
            const kirp = kirpmaUygula(
              {l: r.left, t: r.top, r: r.right, b: r.bottom},
              el,
              kok,
              olcek,
            );
            if (kirp.kutu) {
              levhalar.push({
                koseler,
                renk: fillAlfa > 0.05 ? fill : stroke,
                blok: domYolu(el, kok),
              });
            }
          }
        }
      }
    }
  }

  return {kare, yazilar, levhalar, zeminler};
};

const DenetimAktif: React.FC = () => {
  const kare = useCurrentFrame();
  const ref = useRef<HTMLSpanElement>(null);

  useLayoutEffect(() => {
    const kulp = delayRender(`denetim-${kare}`);
    let iptal = false;
    let bitti = false;
    const bitir = () => {
      if (bitti) return;
      bitti = true;
      continueRender(kulp);
    };

    const calistir = async () => {
      try {
        await document.fonts.ready;
        if (iptal) return;
        // FontKapisi içeriği yazı tipleri gelene kadar boş tutar; ölçüm dolana kadar beklenir.
        const bitis = Date.now() + 15000;
        let olcum: KareOlcum = {kare, yazilar: [], levhalar: [], zeminler: []};
        while (!iptal) {
          const kok = tuvalKokunuBul(ref.current);
          if (kok) olcum = olcTuval(kok, kare, ref.current);
          if (olcum.yazilar.length + olcum.levhalar.length + olcum.zeminler.length > 0 || Date.now() > bitis) break;
          await new Promise<void>((r) => setTimeout(r, 30));
        }
        if (iptal) return;
        console.log('DENETIM ' + JSON.stringify(olcum));
      } finally {
        bitir();
      }
    };

    void calistir();
    return () => {
      iptal = true;
      bitir();
    };
  }, [kare]);

  return <span ref={ref} data-denetim="isaretci" style={{display: 'none'}} />;
};

/** Görsel denetim ölçüm bileşeni. acik: false iken hiçbir maliyet oluşturmaz. */
export const Denetim: React.FC<{acik: boolean}> = ({acik}) => (acik ? <DenetimAktif /> : null);
