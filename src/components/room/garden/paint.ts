/**
 * Painting helpers for the garden: colour maths, seeded randomness and the
 * pre-rendered layers (sky, land, bushes, clouds). Everything here draws in
 * "world" units: a 1600 × 900 stage that is scaled to cover the canvas.
 */
import type { GardenTheme } from "./themes";

export const W = 1600;
export const H = 900;
export const HORIZON = 540;
export const TAU = Math.PI * 2;

export const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const smooth = (t: number) => {
  const x = clamp(t);
  return x * x * (3 - 2 * x);
};

export function rng(seed: number) {
  let a = seed | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export type Rand = ReturnType<typeof rng>;

function hex(h: string): [number, number, number] {
  const s = h.replace("#", "");
  const n = parseInt(s.length === 3 ? s.replace(/./g, "$&$&") : s, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
/** Mix two hex colours, optionally with alpha. Returns an rgb()/rgba() string. */
export function mix(a: string, b: string, t: number, alpha = 1): string {
  const [r1, g1, b1] = hex(a);
  const [r2, g2, b2] = hex(b);
  const r = Math.round(lerp(r1, r2, t));
  const g = Math.round(lerp(g1, g2, t));
  const bl = Math.round(lerp(b1, b2, t));
  return alpha >= 1 ? `rgb(${r},${g},${bl})` : `rgba(${r},${g},${bl},${alpha})`;
}
export const rgba = (h: string, a: number) => mix(h, h, 0, a);

export const canBlur = typeof CanvasRenderingContext2D !== "undefined" && "filter" in CanvasRenderingContext2D.prototype;

export function makeCanvas(w: number, h: number): HTMLCanvasElement {
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.ceil(w));
  c.height = Math.max(1, Math.ceil(h));
  return c;
}

export function ctx2d(c: HTMLCanvasElement): CanvasRenderingContext2D {
  const x = c.getContext("2d");
  if (!x) throw new Error("2d canvas unavailable");
  return x;
}

/** A pointed leaf. */
export function leaf(c: CanvasRenderingContext2D, x: number, y: number, len: number, ang: number, color: string) {
  const w = len * 0.42;
  const ca = Math.cos(ang);
  const sa = Math.sin(ang);
  const tx = x + ca * len;
  const ty = y + sa * len;
  const mx = x + ca * len * 0.5;
  const my = y + sa * len * 0.5;
  c.fillStyle = color;
  c.beginPath();
  c.moveTo(x, y);
  c.quadraticCurveTo(mx - sa * w, my + ca * w, tx, ty);
  c.quadraticCurveTo(mx + sa * w, my - ca * w, x, y);
  c.fill();
}

/** Light direction across the stage: -1 from the left, 1 from the right, 0 overhead. */
export function lightSide(t: GardenTheme): number {
  if (!t.orb) return 0.3;
  return clamp((t.orbPos[0] - W / 2) / (W / 2), -1, 1);
}

/* ───────────────── Sprites ───────────────── */

export interface Sprite {
  canvas: HTMLCanvasElement;
  /** Anchor (base centre) inside the canvas, in canvas pixels. */
  ax: number;
  ay: number;
  /** Where the anchor sits in the world. */
  x: number;
  y: number;
  phase: number;
  /** How much it sways (tall things sway more). */
  sway: number;
}

/**
 * A bush built from hundreds of shaded leaves over a domed mass, lit from the
 * key light's side, with darker leaves at the base and a soft rim of light.
 */
export function makeBush(theme: GardenTheme, w: number, h: number, k: number, r: Rand, flowers = false): Omit<Sprite, "x" | "y" | "phase" | "sway"> {
  const pad = 26;
  const canvas = makeCanvas((w + pad * 2) * k, (h + pad * 1.6) * k);
  const c = ctx2d(canvas);
  const ax = (pad + w / 2) * k;
  const ay = (h + pad * 1.1) * k;
  c.setTransform(k, 0, 0, k, ax, ay);
  const side = lightSide(theme);
  const [dark, mid, lit] = theme.leaf;
  // A domed outline with a few lumps, so no two bushes share a silhouette.
  const bumps = Array.from({ length: 3 }, () => ({ f: lerp(0.015, 0.04, r()) * (260 / w), p: r() * TAU, a: lerp(0.04, 0.09, r()) }));
  const top = (x: number) => {
    const dome = -h * Math.pow(Math.max(0, 1 - Math.pow(Math.abs((2 * x) / w), 2.3)), 0.5);
    return dome * (1 + bumps.reduce((acc, q) => acc + q.a * Math.sin(x * q.f * 4 + q.p), 0));
  };
  const litAt = (x: number, y: number) => clamp(0.5 + ((x / w) * 2) * side * 0.45 + (-y / h - 0.45) * 0.9);
  const scale = clamp(w / 260, 0.7, 1.35);

  // Mass: overlapping clumps in three tones.
  // Solid core first, so the mass never shows gaps or "legs" underneath.
  c.fillStyle = mix(dark, "#000000", 0.3);
  c.beginPath();
  c.moveTo(-w / 2, 0);
  for (let x = -w / 2; x <= w / 2; x += 6) c.lineTo(x * 0.96, top(x) * 0.92);
  c.lineTo(w / 2, 0);
  c.quadraticCurveTo(0, 8, -w / 2, 0);
  c.fill();
  const clumps = Array.from({ length: Math.round((w * h) / 700) }, () => {
    const x = (r() * 2 - 1) * (w / 2) * 0.88;
    const t = top(x);
    const rad = lerp(12, 28, r()) * scale;
    const y = lerp(t + rad * 0.75, -rad * 0.7, Math.pow(r(), 1.3));
    return { x, y: Math.min(y, -rad * 0.6), rad };
  });
  for (const q of clumps) {
    c.fillStyle = mix(dark, "#000000", 0.25);
    c.beginPath();
    c.arc(q.x, q.y, q.rad * 1.08, 0, TAU);
    c.fill();
  }
  for (const q of clumps) {
    const l = litAt(q.x, q.y);
    c.fillStyle = mix(dark, mid, 0.35 + 0.6 * l);
    c.beginPath();
    c.arc(q.x + side * q.rad * 0.2, q.y - q.rad * 0.22, q.rad * 0.86, 0, TAU);
    c.fill();
  }
  for (const q of clumps) {
    const l = litAt(q.x, q.y);
    if (l < 0.5) continue;
    c.fillStyle = mix(mid, lit, (l - 0.5) * 1.6, 0.85);
    c.beginPath();
    c.arc(q.x + side * q.rad * 0.38, q.y - q.rad * 0.4, q.rad * 0.5, 0, TAU);
    c.fill();
  }

  // Leaves: dense on the surface, giving the silhouette its texture.
  const n = Math.round((w * h) / 38);
  for (let i = 0; i < n; i++) {
    const x = (r() * 2 - 1) * (w / 2) * 0.98;
    const t = top(x);
    const depth = Math.pow(r(), 2.2);
    const y = lerp(t, t * 0.35, depth) + (r() - 0.5) * 6;
    const nx = (x / w) * 2;
    const out = Math.atan2(-(1 - depth) * 1.2 + 0.2, nx * 1.4) + (r() - 0.5) * 1.6;
    const l = clamp(litAt(x, y) + (r() - 0.5) * 0.35 - depth * 0.35);
    const col = l > 0.62 ? mix(mid, lit, (l - 0.62) * 2.4) : l > 0.3 ? mix(dark, mid, (l - 0.3) * 3) : mix("#000000", dark, 0.55 + l);
    leaf(c, x, y, lerp(7, 13, r()) * scale, out, col);
  }
  // A skirt of upward leaves hides the flat base where it meets the grass.
  for (let i = 0; i < w / 3; i++) {
    const x = (r() * 2 - 1) * (w / 2) * 0.97;
    leaf(c, x, r() * 4, lerp(9, 16, r()) * scale, -Math.PI / 2 + (r() - 0.5) * 1.3, mix("#000000", dark, 0.5 + r() * 0.5));
  }
  // A few bright specular leaves on the lit shoulder (fewer at night, or it reads as frost).
  const night = clamp(1 - theme.shade * 1.9, 0.12, 1);
  for (let i = 0; i < n * 0.05; i++) {
    const x = (side * 0.35 + (r() - 0.5) * 0.9) * (w / 2);
    const y = top(x) * lerp(0.95, 0.7, r());
    leaf(c, x, y, lerp(6, 10, r()) * scale, -Math.PI / 2 + (r() - 0.5) * 2, rgba(theme.light, 0.35 * night));
  }

  if (flowers && theme.flowers) {
    for (let i = 0; i < Math.round(w / 14); i++) {
      const x = (r() * 2 - 1) * (w / 2) * 0.85;
      const y = top(x) * lerp(0.98, 0.55, r());
      const col = theme.flowers[Math.floor(r() * theme.flowers.length)];
      const s = lerp(2, 3.2, r()) * scale;
      for (let p = 0; p < 5; p++) {
        const a = (p / 5) * TAU + r();
        c.fillStyle = col;
        c.beginPath();
        c.arc(x + Math.cos(a) * s, y + Math.sin(a) * s, s * 0.8, 0, TAU);
        c.fill();
      }
      c.fillStyle = "#f6c445";
      c.beginPath();
      c.arc(x, y, s * 0.6, 0, TAU);
      c.fill();
    }
  }

  // Ambient occlusion at the base and a rim of key light.
  c.globalCompositeOperation = "source-atop";
  const ao = c.createLinearGradient(0, -h * 0.45, 0, 4);
  ao.addColorStop(0, "rgba(0,0,0,0)");
  ao.addColorStop(1, "rgba(0,0,0,0.5)");
  c.fillStyle = ao;
  c.fillRect(-w, -h * 1.2, w * 2, h * 1.4);
  const rim = c.createRadialGradient(side * w * 0.45, -h * 0.9, 0, side * w * 0.45, -h * 0.9, w * 0.7);
  rim.addColorStop(0, rgba(theme.light, 0.32 * night));
  rim.addColorStop(1, rgba(theme.light, 0));
  c.fillStyle = rim;
  c.fillRect(-w, -h * 1.2, w * 2, h * 1.4);
  c.globalCompositeOperation = "source-over";
  return { canvas, ax, ay };
}

/** A soft, lit cloud. */
export function makeCloud(theme: GardenTheme, w: number, k: number, r: Rand): HTMLCanvasElement {
  const h = w * 0.42;
  const pad = 30;
  const canvas = makeCanvas((w + pad * 2) * k, (h + pad * 2) * k);
  const c = ctx2d(canvas);
  c.setTransform(k, 0, 0, k, pad * k, pad * k);
  if (canBlur) c.filter = `blur(${Math.max(1, 5 * k)}px)`;
  const g = c.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, mix(theme.cloudColor, theme.light, 0.45));
  g.addColorStop(0.6, theme.cloudColor);
  g.addColorStop(1, mix(theme.cloudColor, theme.sky[1], 0.45));
  c.fillStyle = g;
  for (let i = 0; i < 12; i++) {
    const x = lerp(w * 0.12, w * 0.88, r());
    const rad = lerp(h * 0.22, h * 0.48, r()) * (1 - Math.abs(x / w - 0.5) * 0.8);
    c.beginPath();
    c.arc(x, h - rad * lerp(0.9, 1.3, r()), rad, 0, TAU);
    c.fill();
  }
  c.fillRect(w * 0.1, h * 0.72, w * 0.8, h * 0.28);
  return canvas;
}

/* ───────────────── Static layers ───────────────── */

export interface Stage {
  k: number;
  ox: number;
  oy: number;
}

export function paintSky(c: CanvasRenderingContext2D, theme: GardenTheme, s: Stage, r: Rand) {
  c.setTransform(s.k, 0, 0, s.k, s.ox, s.oy);
  const g = c.createLinearGradient(0, -200, 0, HORIZON + 40);
  g.addColorStop(0, theme.sky[0]);
  g.addColorStop(0.55, theme.sky[1]);
  g.addColorStop(1, theme.sky[2]);
  c.fillStyle = g;
  c.fillRect(-400, -400, W + 800, HORIZON + 480);

  if (theme.stars) {
    for (let i = 0; i < 220; i++) {
      const y = Math.pow(r(), 1.6) * (HORIZON - 80);
      c.fillStyle = `rgba(240,248,255,${(0.25 + r() * 0.6) * (1 - y / HORIZON)})`;
      c.beginPath();
      c.arc(r() * W, y, r() < 0.08 ? 1.4 : 0.5 + r() * 0.6, 0, TAU);
      c.fill();
    }
  }

  if (theme.orb) {
    const [x, y] = theme.orbPos;
    const glow = c.createRadialGradient(x, y, theme.orbRadius * 0.6, x, y, theme.orbRadius * (theme.orb === "sun" ? 9 : 6));
    glow.addColorStop(0, rgba(theme.orbColor, theme.orb === "sun" ? 0.55 : 0.28));
    glow.addColorStop(0.3, rgba(theme.orbColor, theme.orb === "sun" ? 0.16 : 0.07));
    glow.addColorStop(1, rgba(theme.orbColor, 0));
    c.fillStyle = glow;
    c.fillRect(-400, -400, W + 800, HORIZON + 480);
    c.fillStyle = theme.orbColor;
    c.beginPath();
    c.arc(x, y, theme.orbRadius, 0, TAU);
    c.fill();
    if (theme.orb === "moon") {
      c.fillStyle = "rgba(160,180,210,0.25)";
      for (const [dx, dy, rr] of [
        [-9, -6, 6],
        [8, 7, 4.5],
        [3, -12, 3],
        [-4, 11, 3.5],
      ]) {
        c.beginPath();
        c.arc(x + dx, y + dy, rr, 0, TAU);
        c.fill();
      }
    }
  }
}

function ridge(c: CanvasRenderingContext2D, base: number, amp: [number, number, number], freq: [number, number, number], phase: number) {
  c.beginPath();
  c.moveTo(-400, HORIZON + 200);
  for (let x = -400; x <= W + 400; x += 12) {
    const y = base - amp[0] * Math.sin(x * freq[0] + phase) - amp[1] * Math.sin(x * freq[1] + phase * 2.1) - amp[2] * Math.sin(x * freq[2] + phase * 0.6);
    c.lineTo(x, y);
  }
  c.lineTo(W + 400, HORIZON + 200);
  c.closePath();
}

export function paintLand(c: CanvasRenderingContext2D, theme: GardenTheme, s: Stage, r: Rand, shadows: { x: number; y: number; w: number }[]) {
  c.setTransform(s.k, 0, 0, s.k, s.ox, s.oy);
  const blur = (px: number) => {
    if (canBlur) c.filter = px > 0 ? `blur(${px * s.k}px)` : "none";
  };

  // Far hills, softened by distance.
  blur(2.5);
  c.fillStyle = mix(theme.hills[0], theme.haze, theme.hazeAmount * 0.8);
  ridge(c, HORIZON - 60, [28, 14, 6], [0.0021, 0.0057, 0.013], 1.3);
  c.fill();
  blur(1.2);
  c.fillStyle = mix(theme.hills[1], theme.haze, theme.hazeAmount * 0.45);
  ridge(c, HORIZON - 22, [22, 10, 5], [0.0016, 0.0049, 0.011], 4.1);
  c.fill();

  // Tree line.
  blur(0.8);
  const side = theme.orb ? Math.sign(theme.orbPos[0] - W / 2) || 1 : 1;
  for (let x = -60; x < W + 60; x += 22 + r() * 34) {
    const th = 34 + r() * 70;
    const base = HORIZON + 6 + r() * 8;
    const tone = mix(theme.treeLine, theme.haze, theme.hazeAmount * (0.15 + r() * 0.2));
    if (r() < 0.25) {
      c.fillStyle = tone;
      c.beginPath();
      c.moveTo(x - th * 0.22, base);
      c.lineTo(x, base - th * 1.25);
      c.lineTo(x + th * 0.22, base);
      c.fill();
      continue;
    }
    for (let j = 0; j < 6; j++) {
      const rr = th * lerp(0.18, 0.34, r());
      const cx = x + (r() - 0.5) * th * 0.6;
      const cy = base - th * lerp(0.35, 0.85, r());
      c.fillStyle = tone;
      c.beginPath();
      c.arc(cx, cy, rr, 0, TAU);
      c.fill();
      c.fillStyle = mix(theme.treeLine, theme.light, 0.12, 0.6);
      c.beginPath();
      c.arc(cx + side * rr * 0.3, cy - rr * 0.3, rr * 0.5, 0, TAU);
      c.fill();
    }
  }
  blur(0);

  // Meadow.
  const g = c.createLinearGradient(0, HORIZON, 0, H);
  g.addColorStop(0, mix(theme.ground[0], theme.haze, theme.hazeAmount * 0.4));
  g.addColorStop(0.35, theme.ground[0]);
  g.addColorStop(1, theme.ground[1]);
  c.fillStyle = g;
  c.fillRect(-400, HORIZON + 8, W + 800, H - HORIZON + 400);

  // Distant shrubs dotting the field.
  for (let i = 0; i < 26; i++) {
    const x = r() * W;
    const y = HORIZON + 30 + Math.pow(r(), 1.5) * 70;
    const sz = 8 + (y - HORIZON) * 0.22 + r() * 6;
    c.fillStyle = mix(theme.leaf[0], theme.haze, theme.hazeAmount * 0.35);
    c.beginPath();
    c.ellipse(x, y, sz * 1.6, sz, 0, Math.PI, 0);
    c.fill();
    c.fillStyle = mix(theme.leaf[1], theme.light, 0.1, 0.7);
    c.beginPath();
    c.ellipse(x + side * sz * 0.4, y - sz * 0.4, sz * 0.8, sz * 0.5, 0, 0, TAU);
    c.fill();
  }

  // Grass texture, finer in the distance.
  for (let i = 0; i < 4200; i++) {
    const d = Math.pow(r(), 0.7);
    const y = HORIZON + 20 + d * (H - HORIZON);
    const x = r() * (W + 100) - 50;
    const len = 2 + d * 10;
    const lit = r();
    c.strokeStyle = lit > 0.6 ? mix(theme.ground[0], theme.light, 0.25, 0.35) : mix(theme.ground[1], "#000000", 0.2, 0.4);
    c.lineWidth = 0.6 + d * 1.2;
    c.beginPath();
    c.moveTo(x, y);
    c.lineTo(x + (r() - 0.5) * len * 0.5, y - len);
    c.stroke();
  }

  // Pool of light on the ground under the key light.
  if (theme.orb) {
    const lx = clamp(theme.orbPos[0], 200, W - 200);
    const pool = c.createRadialGradient(lx, 720, 0, lx, 720, 700);
    pool.addColorStop(0, rgba(theme.light, theme.orb === "sun" ? 0.16 : 0.06));
    pool.addColorStop(1, rgba(theme.light, 0));
    c.fillStyle = pool;
    c.fillRect(-400, HORIZON, W + 800, H);
  }

  // Horizon haze.
  const hz = c.createLinearGradient(0, HORIZON - 110, 0, HORIZON + 90);
  hz.addColorStop(0, rgba(theme.haze, 0));
  hz.addColorStop(0.55, rgba(theme.haze, theme.hazeAmount * 0.55));
  hz.addColorStop(1, rgba(theme.haze, 0));
  c.fillStyle = hz;
  c.fillRect(-400, HORIZON - 110, W + 800, 200);

  // Soft contact shadows under the bushes.
  for (const sh of shadows) {
    c.save();
    c.translate(sh.x, sh.y);
    c.scale(1, 0.16);
    const gs = c.createRadialGradient(0, 0, 0, 0, 0, sh.w * 0.62);
    gs.addColorStop(0, "rgba(0,0,0,0.45)");
    gs.addColorStop(1, "rgba(0,0,0,0)");
    c.fillStyle = gs;
    c.beginPath();
    c.arc(0, 0, sh.w * 0.62, 0, TAU);
    c.fill();
    c.restore();
  }
}

/** A blurred, out-of-focus branch for the top corner: cheap depth of field. */
export function makeBranch(theme: GardenTheme, k: number, r: Rand): HTMLCanvasElement {
  const w = 520;
  const h = 300;
  const canvas = makeCanvas(w * k, h * k);
  const c = ctx2d(canvas);
  c.setTransform(k, 0, 0, k, 0, 0);
  if (canBlur) c.filter = `blur(${Math.max(1, 5 * k)}px)`;
  const col = mix(theme.leaf[0], "#000000", 0.45);
  c.strokeStyle = col;
  c.lineWidth = 9;
  c.lineCap = "round";
  c.beginPath();
  c.moveTo(-20, 20);
  c.quadraticCurveTo(200, 70, 430, 150);
  c.stroke();
  for (let i = 0; i < 110; i++) {
    const t = r();
    const x = lerp(0, 430, t);
    const y = 20 + 130 * t * t + (r() - 0.5) * 40;
    leaf(c, x, y, lerp(24, 46, r()), Math.PI * 0.25 + (r() - 0.5) * 2.4, r() > 0.75 ? mix(theme.leaf[0], theme.light, 0.15) : col);
  }
  return canvas;
}

export function makeGrain(): HTMLCanvasElement {
  const n = 160;
  const canvas = makeCanvas(n, n);
  const c = ctx2d(canvas);
  const img = c.createImageData(n, n);
  const r = rng(99);
  for (let i = 0; i < n * n; i++) {
    const v = Math.floor(r() * 255);
    img.data[i * 4] = v;
    img.data[i * 4 + 1] = v;
    img.data[i * 4 + 2] = v;
    img.data[i * 4 + 3] = 255;
  }
  c.putImageData(img, 0, 0);
  return canvas;
}
