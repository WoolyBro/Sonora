/**
 * A small tabby kitten, drawn as a rig: a flexible spine, four two-bone legs
 * solved with inverse kinematics so paws plant on the ground, a tail that
 * trails behind, and a head that blinks and twitches an ear.
 *
 * Local units: facing +x, origin on the ground under the middle of the body.
 */
import { TAU, clamp, lerp, smooth } from "./paint";

export interface Pose {
  /** Gait phase, 0–1 per stride. */
  phase: number;
  /** 0 standing … 1 full bounding run. */
  gait: number;
  crouch: number;
  /** Hind-end wiggle before a pounce, -1…1. */
  wiggle: number;
  /** 0…1 stretched out mid-leap. */
  stretch: number;
  headLift: number;
  ear: number;
  time: number;
}

export interface KittenState {
  visible: boolean;
  /** World x of the body, before mirroring. */
  x: number;
  /** Height above the ground (leaps). */
  air: number;
  pose: Omit<Pose, "phase" | "time">;
  /** Strides per second while running. */
  cadence: number;
}

const FUR = "#e39a55";
const FUR_D = "#b4622d";
const FUR_DD = "#7e3f1c";
const CREAM = "#f8eee1";
const PINK = "#eea39b";

/** Length of one routine, in seconds. */
export const ROUTINE = 19;

/**
 * The kitten's routine: dash in, skid to a stop, look about, stalk, pounce,
 * then bound off, partly behind the front bushes. Then the garden rests.
 */
export function routine(lt: number): KittenState {
  const base = { gait: 0, crouch: 0, wiggle: 0, stretch: 0, headLift: 0, ear: 0 };
  if (lt < 2.7) return { visible: true, x: lerp(-170, 560, lt / 2.7), air: 0, pose: { ...base, gait: 1 }, cadence: 3.3 };
  if (lt < 3.5) {
    const u = (lt - 2.7) / 0.8;
    return { visible: true, x: 560 + 62 * Math.sin((u * Math.PI) / 2), air: 0, pose: { ...base, gait: 1 - smooth(u), headLift: smooth(u) * 0.5 }, cadence: lerp(3.3, 2.2, u) };
  }
  if (lt < 5.8) {
    const u = lt - 3.5;
    const look = Math.sin(clamp(u / 2.3) * Math.PI);
    const ear = lt > 4.3 && lt < 4.5 ? Math.sin(((lt - 4.3) / 0.2) * Math.PI) : 0;
    return { visible: true, x: 622, air: 0, pose: { ...base, headLift: 0.5 + look * 0.5, ear }, cadence: 0 };
  }
  if (lt < 7.0) {
    const u = (lt - 5.8) / 1.2;
    const wig = u > 0.45 ? Math.sin(lt * 26) * smooth((u - 0.45) * 3) : 0;
    return { visible: true, x: 622, air: 0, pose: { ...base, crouch: smooth(u * 1.8), wiggle: wig, headLift: -0.3 * smooth(u * 2) }, cadence: 0 };
  }
  if (lt < 7.65) {
    const u = (lt - 7.0) / 0.65;
    return {
      visible: true,
      x: lerp(622, 840, u),
      air: Math.sin(u * Math.PI) * 92,
      pose: { ...base, stretch: Math.sin(u * Math.PI), crouch: (1 - smooth(u * 4)) * 0.8 + smooth((u - 0.8) * 5) * 0.5 },
      cadence: 0,
    };
  }
  if (lt < 8.15) {
    const u = (lt - 7.65) / 0.5;
    return { visible: true, x: 840 + 8 * u, air: 0, pose: { ...base, crouch: 0.55 * (1 - smooth(u)), headLift: 0.3 * smooth(u) }, cadence: 0 };
  }
  if (lt < 11.2) {
    const u = (lt - 8.15) / 3.05;
    const g = smooth((lt - 8.15) / 0.35);
    return { visible: true, x: lerp(848, 1790, u * u * 0.25 + u * 0.75), air: 0, pose: { ...base, gait: g }, cadence: 3.4 };
  }
  return { visible: false, x: -400, air: 0, pose: base, cadence: 0 };
}

function ik(jx: number, jy: number, px: number, py: number, l1: number, l2: number, bend: number) {
  let dx = px - jx;
  let dy = py - jy;
  let d = Math.hypot(dx, dy);
  const max = l1 + l2 - 0.4;
  if (d > max) {
    dx *= max / d;
    dy *= max / d;
    d = max;
  }
  const a = Math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * Math.max(d, 0.001)), -1, 1));
  const ang = Math.atan2(dy, dx) + bend * a;
  return { kx: jx + Math.cos(ang) * l1, ky: jy + Math.sin(ang) * l1, px: jx + dx, py: jy + dy };
}

/** Closed Catmull-Rom curve through points. */
function blob(c: CanvasRenderingContext2D, pts: [number, number][]) {
  const n = pts.length;
  c.beginPath();
  c.moveTo(pts[0][0], pts[0][1]);
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n];
    const p1 = pts[i];
    const p2 = pts[(i + 1) % n];
    const p3 = pts[(i + 2) % n];
    c.bezierCurveTo(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6, p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, p2[0], p2[1]);
  }
  c.closePath();
}

/** Paw target relative to its joint for the bounding gait. */
function gaitPaw(u: number, front: boolean, ext: number): [number, number] {
  const [s0, s1] = front ? [0.15, 0.5] : [0.55, 0.9];
  const R = 13;
  const span = s1 - s0;
  const w = (u - s0 + 1) % 1;
  let x: number;
  let y: number;
  if (w < span) {
    x = lerp(R, -R, w / span);
    y = 0;
  } else {
    const s = (w - span) / (1 - span);
    x = lerp(-R, R, smooth(s)) + (front ? 1 : -1) * 12 * Math.sin(s * Math.PI);
    y = -12 * Math.sin(s * Math.PI);
  }
  x += (front ? 9 : -9) * Math.max(0, ext);
  return [x, y];
}

export function drawKitten(c: CanvasRenderingContext2D, p: Pose, light: string) {
  const ph = p.phase * TAU;
  const ext = Math.cos(ph);
  const g = p.gait;
  const cr = p.crouch;
  const st = p.stretch;
  const lift = g * 8 * Math.max(0, ext);

  const shX = 20 + 7 * ext * g + 7 * st;
  const hipX = -21 - 7 * ext * g - 7 * st + p.wiggle * 2.5;
  const shY = -38 - lift + cr * 15;
  const hipY = -37 - lift + cr * 9 - st * 3;
  const arch = g * (1 - ext) * 4.5 + cr * 1.5 - st * 3;
  const midX = (shX + hipX) / 2;
  const midY = (shY + hipY) / 2;

  // Paw targets: ground for stance, gait curve while running, reach in a leap.
  const legs = [
    { front: true, far: true, off: 0.07 },
    { front: false, far: true, off: 0.07 },
    { front: true, far: false, off: 0 },
    { front: false, far: false, off: 0 },
  ].map((L) => {
    const jx = L.front ? shX + 3 : hipX - 1;
    const jy = (L.front ? shY : hipY) + 7;
    const l1 = L.front ? 15 : 17;
    const l2 = L.front ? 18 : 19;
    let [tx, ty] = [L.front ? 3 : -2, 0];
    if (g > 0) {
      const [gx, gy] = gaitPaw((p.phase + L.off) % 1, L.front, ext);
      tx = lerp(tx, gx, g);
      ty = lerp(ty, gy, g);
    }
    if (st > 0) {
      const reach: [number, number] = L.front ? [30, -16 + (L.far ? 3 : 0)] : [-30, -12 + (L.far ? 3 : 0)];
      tx = lerp(tx, jx + reach[0] - (L.front ? shX : hipX), st);
      ty = lerp(ty, jy + reach[1] - 0 + 20, st);
    }
    const px = (L.front ? shX : hipX) + tx + (L.far ? 3 : 0);
    const py = ty;
    return { ...L, ...ik(jx, jy, px, py, l1, l2, 1) };
  });

  const drawLeg = (L: (typeof legs)[number]) => {
    const col = L.far ? FUR_D : FUR;
    c.lineCap = "round";
    c.lineJoin = "round";
    c.strokeStyle = col;
    c.lineWidth = L.front ? 8.5 : 11;
    c.beginPath();
    c.moveTo(L.front ? shX + 3 : hipX - 1, (L.front ? shY : hipY) + 4);
    c.lineTo(L.kx, L.ky);
    c.stroke();
    c.lineWidth = 6.5;
    c.beginPath();
    c.moveTo(L.kx, L.ky);
    c.lineTo(L.px, L.py - 2);
    c.stroke();
    c.fillStyle = L.far ? "#d9cbbb" : CREAM;
    c.beginPath();
    c.ellipse(L.px + 1.5, L.py - 2.2, 4.6, 3.2, 0, 0, TAU);
    c.fill();
  };

  // Tail: a chain that streams back while running and curls up when still.
  const tailBase: [number, number] = [hipX - 15, hipY - 5];
  const still = 1 - g;
  const t = p.time;
  const baseAng = Math.PI + lerp(0.38 - 0.12 * ext, 1.2, still * (1 - cr)) - cr * 0.85 * still + st * -0.2;
  const pts: [number, number][] = [tailBase];
  let ang = baseAng;
  for (let i = 0; i < 9; i++) {
    const wave = g * 0.13 * Math.sin(t * 9 - i * 0.7) + still * (1 - cr) * 0.09 * Math.sin(t * 2.1 - i * 0.55) + cr * 0.2 * Math.sin(t * 11 - i * 0.9);
    ang += lerp(0.05, -0.13, still * (1 - cr)) + wave;
    const prev = pts[pts.length - 1];
    pts.push([prev[0] + Math.cos(ang) * 5.6, prev[1] + Math.sin(ang) * 5.6]);
  }

  const drawTail = () => {
    const left: [number, number][] = [];
    const right: [number, number][] = [];
    pts.forEach((q, i) => {
      const nxt = pts[Math.min(pts.length - 1, i + 1)];
      const prv = pts[Math.max(0, i - 1)];
      const a = Math.atan2(nxt[1] - prv[1], nxt[0] - prv[0]) + Math.PI / 2;
      const wdt = lerp(5.2, 2.6, i / (pts.length - 1));
      left.push([q[0] + Math.cos(a) * wdt, q[1] + Math.sin(a) * wdt]);
      right.push([q[0] - Math.cos(a) * wdt, q[1] - Math.sin(a) * wdt]);
    });
    c.fillStyle = FUR;
    c.beginPath();
    c.moveTo(left[0][0], left[0][1]);
    left.forEach((q) => c.lineTo(q[0], q[1]));
    const tip = pts[pts.length - 1];
    c.arc(tip[0], tip[1], 2.6, 0, TAU);
    [...right].reverse().forEach((q) => c.lineTo(q[0], q[1]));
    c.closePath();
    c.fill();
    c.strokeStyle = FUR_D;
    c.lineWidth = 2.6;
    for (let i = 2; i < pts.length - 1; i += 2) {
      c.beginPath();
      c.moveTo(left[i][0], left[i][1]);
      c.lineTo(right[i][0], right[i][1]);
      c.stroke();
    }
    c.fillStyle = FUR_DD;
    c.beginPath();
    c.arc(tip[0], tip[1], 2.8, 0, TAU);
    c.fill();
  };

  // ── draw, back to front ──
  drawLeg(legs[0]);
  drawLeg(legs[1]);
  drawTail();

  const body: [number, number][] = [
    [shX + 15, shY - 2],
    [shX + 9, shY + 11],
    [midX + 4, midY + 13 - cr * 2],
    [hipX + 2, hipY + 13],
    [hipX - 15, hipY + 4],
    [hipX - 13, hipY - 11],
    [midX - 6, midY - 15 - arch],
    [shX + 2, shY - 15],
  ];
  blob(c, body);
  c.fillStyle = FUR;
  c.fill();
  c.save();
  blob(c, body);
  c.clip();
  c.fillStyle = CREAM;
  c.beginPath();
  c.ellipse(midX + 6, midY + 15, 20, 7, 0, 0, TAU);
  c.fill();
  c.strokeStyle = FUR_D;
  c.lineWidth = 4.2;
  c.lineCap = "round";
  for (let i = 0; i < 6; i++) {
    const x = lerp(hipX - 8, shX + 4, i / 5);
    const topY = lerp(hipY, shY, i / 5) - 14 - arch * Math.sin((i / 5) * Math.PI);
    c.beginPath();
    c.moveTo(x - 2, topY - 2);
    c.quadraticCurveTo(x + 3, topY + 6, x + 1, topY + 13);
    c.stroke();
  }
  c.restore();

  drawLeg(legs[2]);
  drawLeg(legs[3]);

  // Chest ruff.
  c.fillStyle = CREAM;
  c.beginPath();
  c.ellipse(shX + 12, shY + 4, 7, 9, -0.3, 0, TAU);
  c.fill();

  // Head.
  const hx = shX + 24 + st * 5;
  const hy = shY - 15 - p.headLift * 6 + cr * 7 + g * 2 * ext;
  const tilt = -0.14 * st + 0.1 * cr + g * 0.06 * ext - p.headLift * 0.08;
  c.save();
  c.translate(hx, hy);
  c.rotate(tilt);
  c.fillStyle = FUR_D;
  c.beginPath();
  c.moveTo(-11, -9);
  c.lineTo(-5, -27);
  c.lineTo(3, -11);
  c.fill();
  c.fillStyle = FUR;
  c.beginPath();
  c.ellipse(0, 0, 17.5, 15, 0, 0, TAU);
  c.fill();
  c.beginPath();
  c.ellipse(3, 6, 14, 9.5, 0, 0, TAU);
  c.fill();
  // near ear, twitching
  c.save();
  c.translate(9, -10);
  c.rotate(-p.ear * 0.45);
  c.fillStyle = FUR;
  c.beginPath();
  c.moveTo(-8, 0);
  c.lineTo(1, -18);
  c.lineTo(8, 1);
  c.fill();
  c.fillStyle = PINK;
  c.beginPath();
  c.moveTo(-4, -1);
  c.lineTo(1, -12);
  c.lineTo(5, 0);
  c.fill();
  c.restore();
  // forehead stripes
  c.strokeStyle = FUR_D;
  c.lineWidth = 2.2;
  c.lineCap = "round";
  for (const [x1, y1, x2, y2] of [
    [-3, -14, -1, -7],
    [2, -14.5, 3, -8],
    [-8, -11, -5, -5],
    [-14, -2, -9, -1],
    [-14, 3, -9, 3],
  ]) {
    c.beginPath();
    c.moveTo(x1, y1);
    c.lineTo(x2, y2);
    c.stroke();
  }
  // muzzle and chin
  c.fillStyle = CREAM;
  c.beginPath();
  c.ellipse(12, 5, 7.5, 5.6, 0.1, 0, TAU);
  c.fill();
  c.beginPath();
  c.ellipse(9, 9.5, 5.5, 3.6, 0, 0, TAU);
  c.fill();
  c.fillStyle = PINK;
  c.beginPath();
  c.moveTo(16.5, 0.5);
  c.lineTo(19.5, 1.5);
  c.lineTo(17.2, 3.6);
  c.closePath();
  c.fill();
  // eye, with a blink every few seconds
  const blink = p.time % 4.4 < 0.13;
  if (blink) {
    c.strokeStyle = FUR_DD;
    c.lineWidth = 1.6;
    c.beginPath();
    c.moveTo(3.5, -3);
    c.quadraticCurveTo(7, -1.4, 10.5, -3);
    c.stroke();
  } else {
    c.fillStyle = "#cdd56a";
    c.beginPath();
    c.ellipse(7, -3.2, 4.1, 3.6, 0.15, 0, TAU);
    c.fill();
    c.fillStyle = "#1b1610";
    c.beginPath();
    c.ellipse(7.6, -3.1, 1.7, 3.1, 0.1, 0, TAU);
    c.fill();
    c.fillStyle = "#ffffff";
    c.beginPath();
    c.arc(8.6, -4.4, 1, 0, TAU);
    c.fill();
    c.strokeStyle = FUR_DD;
    c.lineWidth = 1.1;
    c.beginPath();
    c.ellipse(7, -3.2, 4.1, 3.6, 0.15, Math.PI * 1.05, Math.PI * 1.95);
    c.stroke();
  }
  // whiskers
  c.strokeStyle = "rgba(255,255,255,0.75)";
  c.lineWidth = 0.6;
  for (const dy of [-1.5, 2, 5.5]) {
    c.beginPath();
    c.moveTo(14, 4);
    c.quadraticCurveTo(22, 2 + dy * 0.6, 31, 1 + dy);
    c.stroke();
  }
  c.restore();

  // Light from above, shade beneath.
  c.globalCompositeOperation = "source-atop";
  const shadeG = c.createLinearGradient(0, -80, 0, 2);
  shadeG.addColorStop(0, light);
  shadeG.addColorStop(0.45, "rgba(0,0,0,0)");
  shadeG.addColorStop(1, "rgba(0,0,0,0.32)");
  c.fillStyle = shadeG;
  c.fillRect(-120, -120, 260, 140);
  c.globalCompositeOperation = "source-over";
}
