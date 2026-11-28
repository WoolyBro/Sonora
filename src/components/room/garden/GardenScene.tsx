"use client";

import { useEffect, useRef } from "react";

import { useSpectrum } from "@/components/player/Visualizer";
import { useReducedMotion } from "@/hooks/useMedia";
import type { Emotion } from "@/lib/emotion/taxonomy";

import { ROUTINE, drawKitten, routine } from "./kitten";
import {
  H,
  HORIZON,
  TAU,
  W,
  clamp,
  ctx2d,
  lerp,
  makeBranch,
  makeBush,
  makeCanvas,
  makeCloud,
  makeGrain,
  mix,
  paintLand,
  paintSky,
  rgba,
  rng,
  type Rand,
  type Sprite,
  type Stage,
} from "./paint";
import { GARDEN_THEMES, type GardenTheme } from "./themes";

/** Where the kitten's paws meet the ground, and how big it is. */
const GROUND = 744;
const KS = 1.45;
/** Return trips are mirrored around this x, so the stop-and-pounce still lands in the open gap. */
const MIRROR = 1470;

interface Blade {
  x: number;
  y: number;
  h: number;
  lean: number;
  phase: number;
  w: number;
  color: string;
  tip: string;
}
interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  s: number;
  p: number;
  c: string;
}
interface Cloud {
  canvas: HTMLCanvasElement;
  x: number;
  y: number;
  w: number;
  speed: number;
}

interface Scene {
  theme: GardenTheme;
  stage: Stage;
  sky: HTMLCanvasElement;
  land: HTMLCanvasElement;
  back: Sprite[];
  front: Sprite[];
  clouds: Cloud[];
  branch: HTMLCanvasElement;
  bladesBack: Blade[];
  bladesMid: Blade[];
  bladesFront: Blade[];
  particles: Particle[];
  fog: { x: number; y: number; w: number; speed: number; a: number; front: boolean }[];
  kitten: HTMLCanvasElement;
}

function blades(theme: GardenTheme, r: Rand, n: number, y0: number, y1: number, h0: number, h1: number): Blade[] {
  return Array.from({ length: n }, () => {
    const y = lerp(y0, y1, r());
    return {
      x: r() * (W + 80) - 40,
      y,
      h: lerp(h0, h1, r()),
      lean: (r() - 0.5) * 0.5,
      phase: r() * TAU,
      w: lerp(1.6, 3.4, r()),
      color: mix(theme.leaf[0], theme.leaf[1], r() * 0.8),
      tip: mix(theme.leaf[1], theme.light, 0.2 + r() * 0.3),
    };
  });
}

function particlesFor(theme: GardenTheme, r: Rand): Particle[] {
  const make = (n: number, f: () => Particle) => Array.from({ length: n }, f);
  switch (theme.weather) {
    case "rain":
    case "storm":
      return make(theme.weather === "storm" ? 420 : 260, () => ({ x: r() * W, y: r() * H, vx: theme.weather === "storm" ? -260 : -90, vy: 1250 + r() * 500, s: 10 + r() * 16, p: r(), c: "" }));
    case "fireflies":
      return make(46, () => ({ x: r() * W, y: lerp(HORIZON + 30, H - 40, r()), vx: 0, vy: 0, s: 1.4 + r() * 1.8, p: r() * TAU, c: "#e9ff9a" }));
    case "butterflies":
      return make(5, () => ({ x: r() * W, y: lerp(560, 760, r()), vx: 0, vy: 0, s: 7 + r() * 4, p: r() * TAU, c: theme.flowers?.[Math.floor(r() * 3)] ?? "#ffd34d" }));
    case "petals":
      return make(60, () => ({ x: r() * W, y: r() * H, vx: 20 + r() * 30, vy: 30 + r() * 40, s: 3 + r() * 3, p: r() * TAU, c: r() > 0.5 ? "#ffc2d1" : "#fff0f4" }));
    case "wind":
      return make(34, () => ({ x: r() * W, y: lerp(380, H, r()), vx: 260 + r() * 220, vy: (r() - 0.5) * 40, s: 5 + r() * 4, p: r() * TAU, c: mix(theme.leaf[1], theme.light, r() * 0.4) }));
    case "dust":
      return make(70, () => ({ x: r() * W, y: lerp(200, H, r()), vx: 6 + r() * 10, vy: -4 - r() * 6, s: 0.8 + r() * 1.6, p: r() * TAU, c: theme.light }));
    case "fog":
      return make(30, () => ({ x: r() * W, y: lerp(300, H, r()), vx: 4 + r() * 6, vy: -2, s: 0.8 + r() * 1.2, p: r() * TAU, c: "#ffffff" }));
  }
}

function buildScene(mood: Emotion, cw: number, ch: number): Scene {
  const theme = GARDEN_THEMES[mood];
  const k = Math.max(cw / W, ch / H);
  const stage: Stage = { k, ox: (cw - W * k) / 2, oy: (ch - H * k) / 2 };
  const r = rng(11);

  // Bushes behind the kitten's path and in front of it (with gaps to run through).
  const backSpec = [
    [70, 708, 300, 170],
    [360, 702, 250, 150],
    [880, 704, 280, 160],
    [1170, 710, 330, 185],
    [1490, 703, 280, 165],
  ];
  const frontSpec = [
    [140, 930, 400, 300],
    [1110, 945, 380, 295],
    [1560, 925, 420, 320],
  ];
  const flowers = Boolean(theme.flowers);
  const back: Sprite[] = backSpec.map(([x, y, w, h], i) => ({ ...makeBush(theme, w, h, k, r, flowers && i % 2 === 0), x, y, phase: r() * TAU, sway: 0.5 }));
  const front: Sprite[] = frontSpec.map(([x, y, w, h], i) => ({ ...makeBush(theme, w, h, k, r, flowers && i === 1), x, y, phase: r() * TAU, sway: 0.8 }));

  const sky = makeCanvas(cw, ch);
  paintSky(ctx2d(sky), theme, stage, rng(3));
  const land = makeCanvas(cw, ch);
  paintLand(ctx2d(land), theme, stage, rng(5), [...backSpec, ...frontSpec].map(([x, y, w]) => ({ x, y: y - 2, w })));

  const clouds: Cloud[] = Array.from({ length: theme.clouds }, () => {
    const w = lerp(220, 460, r());
    return { canvas: makeCloud(theme, w, k, r), x: r() * (W + 400) - 200, y: lerp(30, HORIZON - 230, Math.pow(r(), 1.3)), w, speed: lerp(5, 16, r()) * theme.wind };
  });

  return {
    theme,
    stage,
    sky,
    land,
    back,
    front,
    clouds,
    branch: makeBranch(theme, k, r),
    bladesBack: blades(theme, r, 90, GROUND - 32, GROUND - 14, 10, 22),
    bladesMid: blades(theme, r, 70, GROUND + 4, GROUND + 22, 9, 20),
    bladesFront: blades(theme, r, 160, H - 60, H + 10, 34, 86),
    particles: particlesFor(theme, r),
    fog:
      theme.weather === "fog" || theme.weather === "rain"
        ? Array.from({ length: 6 }, (_, i) => ({ x: r() * W, y: lerp(560, 840, r()), w: lerp(500, 900, r()), speed: lerp(6, 14, r()), a: theme.weather === "fog" ? 0.32 : 0.14, front: i % 3 === 0 }))
        : [],
    kitten: makeCanvas(300 * k * KS, 220 * k * KS),
  };
}

function drawBlades(c: CanvasRenderingContext2D, list: Blade[], t: number, wind: number) {
  for (const b of list) {
    const sway = Math.sin(t * 1.7 + b.phase + b.x * 0.004) * 0.18 * wind + wind * 0.1;
    const tx = b.x + (b.lean + sway) * b.h;
    const ty = b.y - b.h;
    const g = c.createLinearGradient(0, b.y, 0, ty);
    g.addColorStop(0, b.color);
    g.addColorStop(1, b.tip);
    c.fillStyle = g;
    c.beginPath();
    c.moveTo(b.x - b.w, b.y);
    c.quadraticCurveTo(b.x - b.w * 0.3 + (tx - b.x) * 0.3, b.y - b.h * 0.55, tx, ty);
    c.quadraticCurveTo(b.x + b.w * 0.3 + (tx - b.x) * 0.3, b.y - b.h * 0.5, b.x + b.w, b.y);
    c.fill();
  }
}

function drawSprite(c: CanvasRenderingContext2D, s: Stage, sp: Sprite, t: number, wind: number) {
  const skew = (Math.sin(t * 0.9 + sp.phase) * 0.035 + Math.sin(t * 2.3 + sp.phase * 2) * 0.01) * wind * sp.sway - wind * 0.012 * sp.sway;
  c.setTransform(s.k, 0, 0, s.k, s.ox, s.oy);
  c.translate(sp.x, sp.y);
  c.transform(1, 0, skew, 1, 0, 0);
  c.drawImage(sp.canvas, -sp.ax / s.k, -sp.ay / s.k, sp.canvas.width / s.k, sp.canvas.height / s.k);
}

interface Live {
  scene: Scene | null;
  prev: HTMLCanvasElement | null;
  fadeFrom: number;
  phase: number;
  last: number;
  level: number;
  flash: number;
  nextBolt: number;
  bolt: [number, number][] | null;
  grain: HTMLCanvasElement | null;
}

function render(c: CanvasRenderingContext2D, canvas: HTMLCanvasElement, L: Live, now: number) {
  const S = L.scene;
  if (!S) return;
  const t = now / 1000;
  const dt = Math.min(0.05, Math.max(0, t - L.last));
  L.last = t;
  const { theme, stage: s } = S;
  const level = L.level;
  const wind = theme.wind * (1 + level * 0.8);
  const world = () => c.setTransform(s.k, 0, 0, s.k, s.ox, s.oy);

  c.setTransform(1, 0, 0, 1, 0, 0);
  c.globalAlpha = 1;
  c.drawImage(S.sky, 0, 0);

  world();
  // twinkling stars and a breathing sun/moon
  if (theme.stars) {
    for (let i = 0; i < 26; i++) {
      const x = (i * 613) % W;
      const y = ((i * 211) % 300) + 20;
      c.fillStyle = `rgba(255,255,255,${0.35 + 0.35 * Math.sin(t * (1 + (i % 5) * 0.4) + i)})`;
      c.beginPath();
      c.arc(x, y, 1.1, 0, TAU);
      c.fill();
    }
  }
  if (theme.orb) {
    const [ox, oy] = theme.orbPos;
    const rr = theme.orbRadius * (3 + level * 1.5);
    const g = c.createRadialGradient(ox, oy, 0, ox, oy, rr);
    g.addColorStop(0, rgba(theme.orbColor, 0.18 + level * 0.18));
    g.addColorStop(1, rgba(theme.orbColor, 0));
    c.globalCompositeOperation = "lighter";
    c.fillStyle = g;
    c.fillRect(ox - rr, oy - rr, rr * 2, rr * 2);
    c.globalCompositeOperation = "source-over";
  }

  for (const cl of S.clouds) {
    cl.x += cl.speed * dt;
    if (cl.x > W + 260) cl.x = -cl.w - 260;
    world();
    c.globalAlpha = theme.orb === "moon" ? 0.55 : 0.9;
    c.drawImage(cl.canvas, cl.x - 30, cl.y - 30, cl.canvas.width / s.k, cl.canvas.height / s.k);
  }
  c.globalAlpha = 1;

  c.setTransform(1, 0, 0, 1, 0, 0);
  c.drawImage(S.land, 0, 0);

  world();
  // god rays from a low sun
  if (theme.rays && theme.orb) {
    const [ox, oy] = theme.orbPos;
    c.globalCompositeOperation = "lighter";
    for (let i = 0; i < 7; i++) {
      const a = Math.PI / 2 + (i - 3) * 0.2 + Math.sin(t * 0.08 + i) * 0.04 + (ox > W / 2 ? 0.35 : -0.35);
      const len = 1300;
      const spread = 0.045 + (i % 3) * 0.015;
      const g = c.createLinearGradient(ox, oy, ox + Math.cos(a) * len, oy + Math.sin(a) * len);
      g.addColorStop(0, rgba(theme.light, 0.035 + level * 0.04));
      g.addColorStop(1, rgba(theme.light, 0));
      c.fillStyle = g;
      c.beginPath();
      c.moveTo(ox, oy);
      c.lineTo(ox + Math.cos(a - spread) * len, oy + Math.sin(a - spread) * len);
      c.lineTo(ox + Math.cos(a + spread) * len, oy + Math.sin(a + spread) * len);
      c.fill();
    }
    c.globalCompositeOperation = "source-over";
  }

  const drawFog = (front: boolean) => {
    for (const f of S.fog) {
      if (f.front !== front) continue;
      f.x += f.speed * dt * (front ? 1.4 : 1);
      if (f.x > W + f.w) f.x = -f.w;
      world();
      c.save();
      c.translate(f.x, f.y);
      c.scale(1, 0.18);
      const g = c.createRadialGradient(0, 0, 0, 0, 0, f.w / 2);
      g.addColorStop(0, rgba(theme.haze, f.a));
      g.addColorStop(1, rgba(theme.haze, 0));
      c.fillStyle = g;
      c.fillRect(-f.w / 2, -f.w / 2, f.w, f.w);
      c.restore();
    }
  };
  drawFog(false);

  for (const sp of S.back) drawSprite(c, s, sp, t, wind);
  world();
  drawBlades(c, S.bladesBack, t, wind);

  // The kitten.
  const loop = Math.floor(t / ROUTINE);
  const k = routine(t - loop * ROUTINE);
  const dir = loop % 2 === 0 ? 1 : -1;
  if (k.visible) {
    L.phase = (L.phase + dt * k.cadence) % 1;
    const wx = dir === 1 ? k.x : MIRROR - k.x;
    world();
    // contact shadow, shrinking as it leaves the ground
    c.save();
    c.translate(wx, GROUND + 1);
    c.scale(1, 0.14);
    const sh = c.createRadialGradient(0, 0, 0, 0, 0, 58 * KS);
    sh.addColorStop(0, `rgba(0,0,0,${0.42 * (1 - k.air / 140)})`);
    sh.addColorStop(1, "rgba(0,0,0,0)");
    c.fillStyle = sh;
    c.beginPath();
    c.arc(0, 0, 58 * KS * (1 - k.air / 260), 0, TAU);
    c.fill();
    c.restore();

    const kc = ctx2d(S.kitten);
    const kk = s.k * KS;
    kc.setTransform(1, 0, 0, 1, 0, 0);
    kc.clearRect(0, 0, S.kitten.width, S.kitten.height);
    kc.setTransform(kk, 0, 0, kk, 150 * kk, 190 * kk);
    drawKitten(kc, { ...k.pose, phase: L.phase, time: t }, rgba(theme.light, 0.28));
    if (theme.shade > 0) {
      kc.setTransform(1, 0, 0, 1, 0, 0);
      kc.globalCompositeOperation = "source-atop";
      kc.fillStyle = rgba(theme.sky[0], Math.min(0.62, theme.shade * 1.35));
      kc.fillRect(0, 0, S.kitten.width, S.kitten.height);
      kc.globalCompositeOperation = "source-over";
    }
    world();
    c.translate(wx, GROUND - k.air);
    c.scale(dir, 1);
    c.drawImage(S.kitten, -150 * KS, -190 * KS, S.kitten.width / s.k, S.kitten.height / s.k);
  } else {
    L.phase = 0;
  }

  world();
  drawBlades(c, S.bladesMid, t, wind);
  drawFog(true);
  for (const sp of S.front) drawSprite(c, s, sp, t, wind);
  world();
  drawBlades(c, S.bladesFront, t, wind);

  // Weather and little lives.
  world();
  const w = theme.weather;
  if (w === "rain" || w === "storm") {
    c.strokeStyle = w === "storm" ? "rgba(225,215,230,0.38)" : "rgba(210,225,255,0.34)";
    c.lineWidth = 1.1;
    c.beginPath();
    for (const p of S.particles) {
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      if (p.y > H + 20) {
        p.y = -20 - p.p * 200;
        p.x = Math.random() * (W + 300);
      }
      const k2 = p.s / p.vy;
      c.moveTo(p.x, p.y);
      c.lineTo(p.x - p.vx * k2, p.y - p.s);
    }
    c.stroke();
  } else if (w === "fireflies") {
    c.globalCompositeOperation = "lighter";
    for (const p of S.particles) {
      p.p += dt;
      const x = p.x + Math.sin(p.p * 0.6 + p.s) * 40 + Math.sin(p.p * 1.7) * 8;
      const y = p.y + Math.cos(p.p * 0.5 + p.s * 2) * 24;
      const on = clamp(Math.sin(p.p * 1.3 + p.s * 3) * 1.4 + 0.2) * (0.7 + level * 0.6);
      if (on <= 0.02) continue;
      const g = c.createRadialGradient(x, y, 0, x, y, 16 * p.s);
      g.addColorStop(0, `rgba(233,255,154,${0.85 * on})`);
      g.addColorStop(0.2, `rgba(200,255,120,${0.3 * on})`);
      g.addColorStop(1, "rgba(200,255,120,0)");
      c.fillStyle = g;
      c.fillRect(x - 16 * p.s, y - 16 * p.s, 32 * p.s, 32 * p.s);
    }
    c.globalCompositeOperation = "source-over";
  } else if (w === "butterflies") {
    for (const p of S.particles) {
      p.p += dt;
      const x = (p.x + p.p * 26) % (W + 100) - 50 + Math.sin(p.p * 0.9) * 60;
      const y = p.y + Math.sin(p.p * 1.6) * 30 + Math.sin(p.p * 4.3) * 6;
      const flap = Math.abs(Math.sin(p.p * 15));
      c.save();
      c.translate(x, y);
      c.fillStyle = p.c;
      c.globalAlpha = 0.95;
      for (const sgn of [-1, 1]) {
        c.beginPath();
        c.ellipse(sgn * p.s * 0.55 * flap, -p.s * 0.2, p.s * 0.6 * flap + 0.6, p.s * 0.75, sgn * 0.4, 0, TAU);
        c.fill();
        c.beginPath();
        c.ellipse(sgn * p.s * 0.4 * flap, p.s * 0.45, p.s * 0.4 * flap + 0.4, p.s * 0.45, sgn * -0.3, 0, TAU);
        c.fill();
      }
      c.fillStyle = "#3a2a1a";
      c.fillRect(-0.8, -p.s * 0.6, 1.6, p.s * 1.3);
      c.restore();
    }
  } else if (w === "petals" || w === "wind") {
    for (const p of S.particles) {
      p.p += dt * (w === "wind" ? 5 : 2);
      p.x += (p.vx + Math.sin(p.p) * 30) * dt * (w === "wind" ? 1 + level : 1);
      p.y += (p.vy + Math.cos(p.p * 0.7) * 20) * dt;
      if (p.x > W + 40) p.x = -40;
      if (p.y > H + 20) p.y = -20;
      if (p.y < -30) p.y = H;
      if (w === "wind") {
        c.save();
        c.translate(p.x, p.y);
        c.rotate(p.p);
        c.fillStyle = p.c;
        c.beginPath();
        c.ellipse(0, 0, p.s, p.s * 0.45, 0, 0, TAU);
        c.fill();
        c.restore();
      } else {
        c.save();
        c.translate(p.x, p.y);
        c.rotate(p.p * 0.8);
        c.scale(1, Math.abs(Math.sin(p.p)) * 0.8 + 0.2);
        c.fillStyle = p.c;
        c.globalAlpha = 0.9;
        c.beginPath();
        c.ellipse(0, 0, p.s, p.s * 0.6, 0, 0, TAU);
        c.fill();
        c.restore();
      }
    }
  } else {
    // dust / fog motes drifting in the light
    c.globalCompositeOperation = "lighter";
    for (const p of S.particles) {
      p.p += dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt + Math.sin(p.p) * 0.2;
      if (p.x > W + 10) p.x = -10;
      if (p.y < 150) p.y = H;
      c.fillStyle = rgba(p.c, 0.25 + 0.25 * Math.sin(p.p * 2));
      c.beginPath();
      c.arc(p.x, p.y, p.s, 0, TAU);
      c.fill();
    }
    c.globalCompositeOperation = "source-over";
  }

  // An out-of-focus branch swaying in the corner, for depth.
  world();
  c.translate(-40, -30);
  c.rotate(Math.sin(t * 0.7) * 0.015 * wind + 0.02);
  c.globalAlpha = 0.92;
  c.drawImage(S.branch, 0, 0, S.branch.width / s.k, S.branch.height / s.k);
  c.globalAlpha = 1;

  // Storm lightning.
  if (w === "storm") {
    if (t > L.nextBolt) {
      L.flash = 1;
      L.nextBolt = t + 5 + Math.random() * 8;
      const pts: [number, number][] = [[200 + Math.random() * 1200, -20]];
      while (pts[pts.length - 1][1] < HORIZON - 60) {
        const [x, y] = pts[pts.length - 1];
        pts.push([x + (Math.random() - 0.5) * 70, y + 30 + Math.random() * 40]);
      }
      L.bolt = pts;
    }
    if (L.flash > 0.01) {
      world();
      if (L.bolt && L.flash > 0.6) {
        c.strokeStyle = `rgba(255,250,255,${L.flash})`;
        c.lineWidth = 2.5;
        c.beginPath();
        L.bolt.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
        c.stroke();
      }
      c.setTransform(1, 0, 0, 1, 0, 0);
      c.fillStyle = `rgba(220,215,255,${L.flash * 0.35})`;
      c.fillRect(0, 0, canvas.width, canvas.height);
      L.flash *= Math.pow(0.02, dt);
    }
  }

  // Grade: vignette and film grain.
  c.setTransform(1, 0, 0, 1, 0, 0);
  const vg = c.createRadialGradient(canvas.width / 2, canvas.height * 0.45, canvas.height * 0.35, canvas.width / 2, canvas.height * 0.45, Math.max(canvas.width, canvas.height) * 0.75);
  vg.addColorStop(0, "rgba(0,0,0,0)");
  vg.addColorStop(1, "rgba(0,0,0,0.45)");
  c.fillStyle = vg;
  c.fillRect(0, 0, canvas.width, canvas.height);
  if (L.grain) {
    const pat = c.createPattern(L.grain, "repeat");
    if (pat) {
      c.globalAlpha = 0.045;
      c.globalCompositeOperation = "overlay";
      c.translate(Math.floor(Math.random() * 160), Math.floor(Math.random() * 160));
      c.fillStyle = pat;
      c.fillRect(-160, -160, canvas.width + 160, canvas.height + 160);
      c.globalCompositeOperation = "source-over";
      c.globalAlpha = 1;
      c.setTransform(1, 0, 0, 1, 0, 0);
    }
  }

  // Cross-fade from the previous mood's garden.
  if (L.prev) {
    const a = 1 - (now - L.fadeFrom) / 1200;
    if (a <= 0) L.prev = null;
    else {
      c.globalAlpha = a;
      c.drawImage(L.prev, 0, 0);
      c.globalAlpha = 1;
    }
  }
}

/**
 * Sonora's listening room: a painted garden where a small tabby kitten dashes
 * between the bushes, stops to look around, stalks, pounces and bounds away.
 * Time of day, light and weather follow the mood reading; wind, fireflies and
 * the sun's glow breathe with the music's real loudness.
 */
export function GardenScene({ mood, className = "" }: { mood: Emotion; className?: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const reduced = useReducedMotion();
  const live = useRef<Live>({ scene: null, prev: null, fadeFrom: 0, phase: 0, last: 0, level: 0, flash: 0, nextBolt: 4, bolt: null, grain: null });
  const moodRef = useRef(mood);

  useSpectrum(({ level }) => {
    live.current.level = level;
  }, !reduced);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const c = canvas.getContext("2d");
    if (!c) return;
    const L = live.current;
    L.grain ??= makeGrain();
    let raf = 0;
    let visible = true;

    const rebuild = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const cssW = canvas.clientWidth;
      const cssH = canvas.clientHeight;
      if (!cssW || !cssH) return;
      // Cap the pixel count so big screens stay smooth.
      const scale = Math.min(dpr, Math.sqrt(2_400_000 / (cssW * cssH)));
      const w = Math.round(cssW * scale);
      const h = Math.round(cssH * scale);
      if (canvas.width !== w || canvas.height !== h || !L.scene) {
        canvas.width = w;
        canvas.height = h;
        L.scene = buildScene(moodRef.current, w, h);
        L.prev = null;
      }
      if (reduced) render(c, canvas, L, 4600);
    };

    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      if (!visible || document.visibilityState !== "visible") {
        L.last = now / 1000;
        return;
      }
      render(c, canvas, L, now);
    };

    rebuild();
    const ro = new ResizeObserver(rebuild);
    ro.observe(canvas);
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
    });
    io.observe(canvas);
    if (!reduced) raf = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
    };
  }, [reduced]);

  // Mood change: snapshot the current frame and cross-fade into the new garden.
  useEffect(() => {
    if (moodRef.current === mood) return;
    moodRef.current = mood;
    const canvas = canvasRef.current;
    const L = live.current;
    if (!canvas || !L.scene) return;
    const snap = makeCanvas(canvas.width, canvas.height);
    ctx2d(snap).drawImage(canvas, 0, 0);
    L.scene = buildScene(mood, canvas.width, canvas.height);
    L.prev = snap;
    L.fadeFrom = performance.now();
    if (reduced) {
      L.prev = null;
      const c = canvas.getContext("2d");
      if (c) render(c, canvas, L, 4600);
    }
  }, [mood, reduced]);

  return (
    <canvas
      ref={canvasRef}
      role="img"
      aria-label="An animated garden: a small tabby kitten runs between the bushes, stops to look around, then pounces and bounds away. The light and weather follow your mood."
      className={className}
    />
  );
}
