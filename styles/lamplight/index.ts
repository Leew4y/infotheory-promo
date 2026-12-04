/**
 * "灯下 · Lamplight", the look of renao: a building at night seen from across the street. Blue-black ground, warm window
 * light as the one accent, a cold phone-screen blue, bloom and film grain on whatever is lit. Scenes draw the world; the
 * style gives the colours, the type, the grade, and captions meant to be read: one line of serif Chinese with an italic
 * English line under it, no plate, one word in gold (written {like this} in the caption text).
 */
import { ctx, text, measure, label, rgba } from '../../engine/draw';
import { glPlate } from '../../engine/gl';
import { C, F, M, type StylePackage, type SubLine } from '../../engine/style';
import { clamp, eout, portrait, win, H, SCALE, W } from '../../engine/util';
import { PLATE_FS } from './shader';

const capX = () => (portrait() ? Math.round(W * 0.47) : W / 2);
const capY = () => (portrait() ? Math.round(H * 0.698) : 962);
const capSize = () => (portrait() ? 44 : 42);
const enSize = () => (portrait() ? 29 : 27);

/** A caption's Chinese as runs: [text, gold]; `{x}` marks gold, the braces are dropped. */
export function runs(zh: string): [string, boolean][] {
  return zh.split(/(\{[^}]*\})/).filter(Boolean).map((s): [string, boolean] => (s[0] === '{' ? [s.slice(1, -1), true] : [s, false]));
}

/** Draw with a soft dark halo, so light text reads over a lit window (the blur scales with the render, as text does). */
export function halo(draw: () => void, blur = 10): void {
  ctx.save();
  ctx.shadowColor = 'rgba(3,4,10,0.95)';
  ctx.shadowBlur = blur * SCALE;
  draw();
  ctx.restore();
}

const style: StylePackage = {
  id: 'lamplight',
  palette: {
    bg: '#06070F',
    bg2: '#11131F',
    fg: '#F6EFE2',
    fg2: '#CBC3B4',
    muted: '#9DA0AE',
    rule: '#2A2D3D',
    accent: '#F5C76B',
    accent2: '#FFE3A6',
    alt: '#E8564A',
    alt2: '#7CCBF0',
    fgOnDark: '#F6EFE2',
    mutedOnDark: '#BDBFCA',
  },
  fonts: {
    body: '"Noto Serif SC", "STIX Two Text", "STIX Two Math", serif',
    latin: '"Instrument Serif", "STIX Two Text", "Noto Serif SC", "STIX Two Math", serif',
    math: '"STIX Two Text", "Noto Serif SC", "STIX Two Math", serif',
    mono: '"JetBrains Mono", "STIX Two Text", "Noto Serif SC", "STIX Two Math", monospace',
  },
  grade: { bloom: 0.34, ca: 0.0007, vig: 0.62, grain: 0.055, sat: 1.04, split: 0.35, tintS: [0.94, 0.97, 1.08], tintH: [1.06, 1.0, 0.92] },
  plateGrade: { bloom: 0.34, vig: 0.62, grain: 0.055 },
  fills: { page: '#06070F', plate: '#06070F' },
  motion: { fadeIn: 0.5, fadeOut: 0.5, drift: 0 },
  layout: { margin: 170, column: 1010, portrait: { margin: 96, column: 96 } },

  background() {
    ctx.fillStyle = C.bg;
    ctx.fillRect(0, 0, W, H);
  },
  plate: (u) => glPlate(PLATE_FS, 1, { time: u.time, p: u.progress, q: u.highlight }),

  statement(zh, _en, lt, t0 = 0.4, y = 300, size = 56) {
    const a = eout(clamp((lt - t0) / 1.0));
    text(zh, M, y + (1 - a) * 10, { size, weight: 700, color: C.fg, alpha: a, ls: 4 });
  },

  row(key, title, note, x, y, a, keyW = 120) {
    if (a <= 0.002) return;
    text(key, x, y, { font: F.mono, size: 24, color: C.accent, alpha: a });
    text(title, x + keyW, y, { size: 30, color: C.fg, alpha: a, ls: 2 });
    text(note, x + keyW, y + 38, { size: 24, color: C.muted, alpha: a, ls: 1 });
  },

  label(s, x, y, a, color, size, align) {
    text(s, x, y, { font: F.mono, size, ls: size * 0.14, color, alpha: a, align });
  },

  transition(amount, color) {
    ctx.fillStyle = color;
    ctx.globalAlpha = amount;
    ctx.fillRect(0, 0, W, H);
    ctx.globalAlpha = 1;
  },

  backdrop(cx, cy, w, h, a) {
    if (a <= 0.002) return;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(w, h);
    const g = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    for (let i = 0; i <= 8; i++) g.addColorStop(i / 8, rgba('#04050B', 0.8 * a * (1 - (i / 8) ** 2)));
    ctx.fillStyle = g;
    ctx.fillRect(-1, -1, 2, 2);
    ctx.restore();
  },

  // renao shows no screen capture; a plain window in the palette so the style meets the demo contract
  demo: {
    get area() { return portrait() ? { x: M, y: 420, w: W - 2 * M, h: 760 } : { x: 170, y: 190, w: W - 340, h: H - 420 }; },
    rippleDur: 0.6,
    pressDur: 0.15,
    cursorEase: (u) => u * u * (3 - 2 * u),
    window(r, title, a) {
      ctx.save();
      ctx.globalAlpha = a;
      ctx.fillStyle = C.bg2;
      ctx.fillRect(r.x - 1, r.y - 28, r.w + 2, r.h + 29);
      ctx.restore();
      if (title) text(title, r.x + r.w / 2, r.y - 9, { font: F.mono, size: 13, color: C.muted, alpha: a, align: 'center' });
      return r;
    },
    cursor(x, y, press, a) {
      ctx.save();
      ctx.globalAlpha = a;
      ctx.fillStyle = C.fg;
      ctx.beginPath();
      ctx.arc(x, y, 9 - 2 * press, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    },
    ripple(x, y, k, a) {
      ctx.save();
      ctx.globalAlpha = a * (1 - k);
      ctx.strokeStyle = C.accent;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(x, y, 8 + 34 * eout(k), 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    },
  },

  /** Top left, barely there: the chapter's number, one character, its English in small caps. */
  chapterLabel(lt, d, n, ch) {
    const a = win(lt, 0.2, d, 0.8, 0.5) * 0.86;
    if (a <= 0) return;
    const x = portrait() ? 96 : 100, y = portrait() ? 300 : 96;
    halo(() => {
      text(String(n).padStart(2, '0'), x, y, { font: F.mono, size: 22, color: C.fg, alpha: a });
      text(ch[0], x + 44, y + 2, { size: 30, color: C.fg, alpha: a });
      label(ch[1].toUpperCase(), x + 44 + measure(ch[0], 30, F.body) + 14, y, a, C.fg, 18, 'left');
    }, 12);
  },

  captions(T: number, subs: SubLine[]) {
    const size = capSize(), en = enSize(), y0 = capY(), cx = capX();
    for (const s of subs) {
      if (T < s.a || T > s.b + 0.3) continue;
      const a = win(T, s.a, s.b, 0.4, 0.3);
      if (a <= 0) continue;
      const parts = runs(s.zh), ls = 2;
      const w = parts.reduce((x, [p]) => x + measure(p, size, F.body, 600, ls), 0);
      const lift = (1 - eout(clamp((T - s.a) / 0.5))) * 8;
      // a soft pool of dark, so a line stays readable when the camera carries something bright under it
      ctx.save();
      ctx.translate(cx, y0 + 12);
      ctx.scale(Math.max(w * 0.72, 330), 118);
      const pool = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
      pool.addColorStop(0, `rgba(3,4,10,${0.72 * a})`);
      pool.addColorStop(0.6, `rgba(3,4,10,${0.5 * a})`);
      pool.addColorStop(1, 'rgba(3,4,10,0)');
      ctx.fillStyle = pool;
      ctx.fillRect(-1, -1, 2, 2);
      ctx.restore();
      ctx.save();
      ctx.shadowColor = 'rgba(2,3,8,0.95)';
      ctx.shadowBlur = 22 * SCALE;
      let x = cx - w / 2;
      for (const [p, gold] of parts) {
        text(p, x, y0 + lift, { size, weight: 600, color: gold ? C.accent : C.fg, alpha: a, ls });
        x += measure(p, size, F.body, 600, ls);
      }
      if (s.en) text(s.en, cx, y0 + 50 + lift, { font: F.latin, style: 'italic', size: en, color: C.fg2, alpha: win(T, s.a + 0.15, s.b, 0.4, 0.3), align: 'center' });
      ctx.restore();
    }
  },
};

export default style;
