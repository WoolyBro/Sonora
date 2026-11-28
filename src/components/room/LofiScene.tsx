"use client";

import { useRef, type CSSProperties } from "react";

import { useSpectrum } from "@/components/player/Visualizer";
import { useReducedMotion } from "@/hooks/useMedia";
import type { Emotion } from "@/lib/emotion/taxonomy";

/**
 * Sonora's listening room: an original late-night desk scene drawn in SVG.
 * A listener in big headphones writes at a desk by a window; a record turns,
 * the mug steams, and the weather outside follows the mood reading.
 *
 * While music plays the head nods on the beat (from the track's BPM), the
 * record spins and the lamp breathes with the track's real loudness (the same
 * pre-computed spectrum the player uses). Everything else is cheap CSS.
 */

type Weather = "rain" | "drizzle" | "storm" | "fog" | "stars" | "motes";

interface Theme {
  sky: [string, string];
  wall: [string, string];
  city: string;
  cityLight: string;
  lamp: string;
  rim: string;
  weather: Weather;
  orb: "moon" | "sun" | null;
  orbColor: string;
}

const THEMES: Record<Emotion, Theme> = {
  LOW_SAD: { sky: ["#141c3b", "#2c3a6e"], wall: ["#17142a", "#0e0c18"], city: "#0c1126", cityLight: "#f6c46a", lamp: "#ffc978", rim: "#8fa3ff", weather: "rain", orb: null, orbColor: "#cfd6ff" },
  ANXIOUS_WORRIED: { sky: ["#1c1840", "#4b3a7a"], wall: ["#191530", "#0f0c1c"], city: "#120f2a", cityLight: "#ffd28a", lamp: "#ffcf8a", rim: "#b3a6ff", weather: "drizzle", orb: "moon", orbColor: "#e5ddff" },
  ANGRY_FRUSTRATED: { sky: ["#1e0d18", "#5a1f2a"], wall: ["#1c1016", "#100a0d"], city: "#14080e", cityLight: "#ff9f7a", lamp: "#ffb27a", rim: "#ff9f7a", weather: "storm", orb: null, orbColor: "#ffd9c9" },
  STRESSED_OVERWHELMED: { sky: ["#221a38", "#6b3f3a"], wall: ["#1c1522", "#100c14"], city: "#170f1e", cityLight: "#f0b08a", lamp: "#ffc58a", rim: "#f0b08a", weather: "rain", orb: null, orbColor: "#ffe2cc" },
  NUMB_DISCONNECTED: { sky: ["#22253a", "#4a4e63"], wall: ["#17181f", "#0e0f14"], city: "#1a1c29", cityLight: "#c9cbe0", lamp: "#e9e1cf", rim: "#b9bcd6", weather: "fog", orb: "moon", orbColor: "#d7d9e8" },
  POSITIVE_JOYFUL: { sky: ["#5a3a7a", "#ff9a6e"], wall: ["#2a1a22", "#170d12"], city: "#3a1f33", cityLight: "#ffe0a0", lamp: "#ffd08a", rim: "#ffd08a", weather: "motes", orb: "sun", orbColor: "#ffd9a0" },
  AFFECTIONATE_CONNECTED: { sky: ["#6b3f6b", "#f7b3a0"], wall: ["#28171e", "#160c11"], city: "#43203a", cityLight: "#ffe4b8", lamp: "#ffc8a8", rim: "#ffb3c1", weather: "motes", orb: "sun", orbColor: "#ffe1c4" },
  CALM_PEACEFUL: { sky: ["#0c1730", "#1f4250"], wall: ["#10151c", "#0a0d12"], city: "#0a1422", cityLight: "#bfe8dc", lamp: "#ffd9a0", rim: "#9fe3d5", weather: "stars", orb: "moon", orbColor: "#e8fff8" },
};

/** Small deterministic random so the scene renders the same on server and client. */
function rng(seed: number) {
  let a = seed;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// The window pane: x 350–580, y 46–222.
const PANE = { x: 350, y: 46, w: 230, h: 176 };
const r = rng(7);
const BUILDINGS = (() => {
  const out: { x: number; w: number; h: number; lights: { x: number; y: number; d: number }[] }[] = [];
  let x = PANE.x - 6;
  while (x < PANE.x + PANE.w) {
    const w = 18 + Math.round(r() * 22);
    const h = 34 + Math.round(r() * 74);
    const lights: { x: number; y: number; d: number }[] = [];
    for (let ly = PANE.y + PANE.h - h + 6; ly < PANE.y + PANE.h - 6; ly += 9) {
      for (let lx = x + 4; lx < x + w - 5; lx += 7) if (r() < 0.28) lights.push({ x: lx, y: ly, d: r() * 6 });
    }
    out.push({ x, w, h, lights });
    x += w + 2 + Math.round(r() * 4);
  }
  return out;
})();
const DROPS = Array.from({ length: 46 }, () => ({ x: PANE.x + r() * PANE.w, y: PANE.y - 30 - r() * 120, d: 0.55 + r() * 0.45, delay: -r() * 2 }));
const STARS = Array.from({ length: 34 }, () => ({ x: PANE.x + r() * PANE.w, y: PANE.y + 4 + r() * 90, s: 0.5 + r() * 1.1, delay: -r() * 4 }));
const MOTES = Array.from({ length: 16 }, () => ({ x: 60 + r() * 540, y: 150 + r() * 160, s: 0.8 + r() * 1.6, delay: -r() * 9 }));

function WeatherLayer({ theme }: { theme: Theme }) {
  const w = theme.weather;
  if (w === "rain" || w === "drizzle" || w === "storm") {
    const drops = w === "drizzle" ? DROPS.slice(0, 22) : DROPS;
    return (
      <g>
        {drops.map((d, i) => (
          <line
            key={i}
            className="lofi-rain"
            x1={d.x}
            y1={d.y}
            x2={d.x - 3}
            y2={d.y + (w === "drizzle" ? 9 : 14)}
            stroke="#dfe6ff"
            strokeOpacity={w === "drizzle" ? 0.35 : 0.5}
            strokeWidth={0.9}
            strokeLinecap="round"
            style={{ animationDuration: `${d.d * (w === "storm" ? 0.7 : 1)}s`, animationDelay: `${d.delay}s` }}
          />
        ))}
        {w === "storm" && <rect className="lofi-lightning" x={PANE.x} y={PANE.y} width={PANE.w} height={PANE.h} fill="#fff" />}
      </g>
    );
  }
  if (w === "fog") {
    return (
      <g fill="#dfe2f0" filter="url(#lofi-blur)">
        <ellipse className="lofi-fog" cx={420} cy={180} rx={120} ry={18} opacity={0.22} />
        <ellipse className="lofi-fog lofi-fog--slow" cx={520} cy={150} rx={110} ry={14} opacity={0.16} />
        <ellipse className="lofi-fog" cx={470} cy={205} rx={150} ry={16} opacity={0.26} style={{ animationDelay: "-5s" }} />
      </g>
    );
  }
  if (w === "stars") {
    return (
      <g fill="#f4fbff">
        {STARS.map((s, i) => (
          <circle key={i} className="lofi-twinkle" cx={s.x} cy={s.y} r={s.s} style={{ animationDelay: `${s.delay}s` }} />
        ))}
      </g>
    );
  }
  return null;
}

export function LofiScene({ mood, bpm, playing, className = "" }: { mood: Emotion; bpm: number | null; playing: boolean; className?: string }) {
  const theme = THEMES[mood];
  const reduced = useReducedMotion();
  const svgRef = useRef<SVGSVGElement>(null);

  // Lamp and window glow breathe with the music's loudness, written straight
  // to a CSS variable so it never re-renders React.
  useSpectrum(({ level }) => {
    svgRef.current?.style.setProperty("--lvl", level.toFixed(3));
  }, !reduced);

  const beat = 60 / Math.min(160, Math.max(50, bpm ?? 72));
  const style = { "--beat": `${beat.toFixed(3)}s`, "--lamp": theme.lamp } as CSSProperties;
  const t = { transition: "stop-color 1.2s ease, fill 1.2s ease" };

  return (
    <svg
      ref={svgRef}
      viewBox="0 0 640 360"
      preserveAspectRatio="xMidYMid slice"
      role="img"
      aria-label="An animated room: someone in headphones writing at a desk by a window at night, a record turning beside them."
      data-playing={playing ? "true" : "false"}
      className={`lofi ${className}`}
      style={style}
    >
      <defs>
        <linearGradient id="lofi-sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style={{ stopColor: theme.sky[0], ...t }} />
          <stop offset="1" style={{ stopColor: theme.sky[1], ...t }} />
        </linearGradient>
        <linearGradient id="lofi-wall" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style={{ stopColor: theme.wall[0], ...t }} />
          <stop offset="1" style={{ stopColor: theme.wall[1], ...t }} />
        </linearGradient>
        <radialGradient id="lofi-lampglow">
          <stop offset="0" style={{ stopColor: theme.lamp, ...t }} stopOpacity="0.55" />
          <stop offset="0.45" style={{ stopColor: theme.lamp, ...t }} stopOpacity="0.14" />
          <stop offset="1" style={{ stopColor: theme.lamp, ...t }} stopOpacity="0" />
        </radialGradient>
        <linearGradient id="lofi-cone" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style={{ stopColor: theme.lamp, ...t }} stopOpacity="0.55" />
          <stop offset="1" style={{ stopColor: theme.lamp, ...t }} stopOpacity="0.04" />
        </linearGradient>
        <radialGradient id="lofi-windowglow">
          <stop offset="0" style={{ stopColor: theme.sky[1], ...t }} stopOpacity="0.5" />
          <stop offset="1" style={{ stopColor: theme.sky[1], ...t }} stopOpacity="0" />
        </radialGradient>
        <linearGradient id="lofi-phones" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#cfc6ff" />
          <stop offset="1" stopColor="#f2a97f" />
        </linearGradient>
        <radialGradient id="lofi-vignette" cx="0.5" cy="0.45" r="0.75">
          <stop offset="0.55" stopColor="#000" stopOpacity="0" />
          <stop offset="1" stopColor="#000" stopOpacity="0.55" />
        </radialGradient>
        <clipPath id="lofi-pane">
          <rect x={PANE.x} y={PANE.y} width={PANE.w} height={PANE.h} />
        </clipPath>
        <filter id="lofi-blur" x="-20%" y="-50%" width="140%" height="200%">
          <feGaussianBlur stdDeviation="6" />
        </filter>
      </defs>

      {/* Wall */}
      <rect width="640" height="360" fill="url(#lofi-wall)" />
      <circle className="lofi-glow" cx="128" cy="196" r="230" fill="url(#lofi-lampglow)" />
      <ellipse cx="465" cy="140" rx="210" ry="150" fill="url(#lofi-windowglow)" opacity="0.55" />

      {/* Shelf with records and books */}
      <g>
        <rect x="36" y="98" width="158" height="5" rx="1.5" fill="#2a2230" />
        {[
          [44, 64, "#5b4bd8"],
          [53, 70, "#3a3046"],
          [62, 58, "#8a5a4a"],
          [70, 66, "#2f4a5a"],
          [79, 61, "#4a3a5e"],
        ].map(([x, h, c]) => (
          <rect key={x as number} x={x as number} y={98 - (h as number) / 2.2} width="7.5" height={(h as number) / 2.2} rx="1" fill={c as string} opacity="0.85" />
        ))}
        <rect x="92" y="71" width="9" height="27" rx="1" transform="rotate(14 96 98)" fill="#6b4a3a" opacity="0.8" />
        <circle cx="160" cy="84" r="13" fill="#141016" />
        <circle cx="160" cy="84" r="4.5" fill="#f2a97f" opacity="0.8" />
        <path d="M128 98 q4 -16 12 -18 q-2 10 2 18z" fill="#3f6b55" opacity="0.9" />
        <path d="M134 98 q8 -22 18 -22 q-6 12 -8 22z" fill="#4f7d63" opacity="0.9" />
      </g>

      {/* Poster: a sound wave */}
      <g>
        <rect x="214" y="44" width="76" height="62" rx="2" fill="#1e1826" stroke="#3a3044" strokeWidth="2" />
        <path
          d="M222 76 q4 -10 8 0 t8 0 t8 0 q3 -16 6 0 t6 0 t6 0 q3 -7 6 0 t6 0 t6 0"
          fill="none"
          stroke="url(#lofi-phones)"
          strokeWidth="2"
          strokeLinecap="round"
        />
        <rect x="222" y="92" width="26" height="3" rx="1.5" fill="#3a3044" />
      </g>

      {/* Window */}
      <g>
        <rect x="338" y="34" width="254" height="200" rx="4" fill="#1a1520" />
        <g clipPath="url(#lofi-pane)">
          <rect x={PANE.x} y={PANE.y} width={PANE.w} height={PANE.h} fill="url(#lofi-sky)" />
          {theme.orb === "moon" && (
            <g>
              <circle cx="530" cy="82" r="18" style={{ fill: theme.orbColor, ...t }} opacity="0.9" />
              <circle cx="537" cy="77" r="15" style={{ fill: theme.sky[0], ...t }} opacity="0.85" />
            </g>
          )}
          {theme.orb === "sun" && <circle className="lofi-sun" cx="505" cy="150" r="26" style={{ fill: theme.orbColor, ...t }} opacity="0.95" />}
          {theme.weather === "stars" && <WeatherLayer theme={theme} />}
          {BUILDINGS.map((b, i) => (
            <g key={i}>
              <rect x={b.x} y={PANE.y + PANE.h - b.h} width={b.w} height={b.h} style={{ fill: theme.city, ...t }} />
              {b.lights.map((l, j) => (
                <rect
                  key={j}
                  className={j % 3 === 0 ? "lofi-twinkle lofi-twinkle--slow" : undefined}
                  x={l.x}
                  y={l.y}
                  width="3"
                  height="3.5"
                  style={{ fill: theme.cityLight, animationDelay: `${-l.d}s`, ...t }}
                  opacity="0.75"
                />
              ))}
            </g>
          ))}
          {theme.weather !== "stars" && <WeatherLayer theme={theme} />}
          {/* glass reflection */}
          <path d="M352 48 l40 0 l-36 120 l-4 0z" fill="#fff" opacity="0.04" />
        </g>
        {/* frame bars */}
        <rect x="462" y="46" width="6" height="176" fill="#1a1520" />
        <rect x="350" y="131" width="230" height="5" fill="#1a1520" />
        <rect x="330" y="228" width="272" height="9" rx="2" fill="#241d2a" />
        {/* curtain */}
        <path className="lofi-curtain" d="M334 30 C 352 90, 340 160, 356 236 L 330 236 L 326 30 Z" fill="#2c2236" />
        <path className="lofi-curtain lofi-curtain--r" d="M598 30 C 584 100, 596 170, 584 236 L 606 236 L 610 30 Z" fill="#2c2236" />
        <rect x="320" y="26" width="296" height="5" rx="2.5" fill="#3a2e44" />
      </g>

      {/* Plant on the sill */}
      <g>
        <path d="M548 228 l3 -16 h22 l3 16z" fill="#6b4a3a" />
        <g className="lofi-sway">
          <path d="M560 212 q-14 -24 -4 -40 q6 18 6 40z" fill="#3f6b55" />
          <path d="M562 212 q4 -30 20 -38 q-6 20 -16 38z" fill="#4f7d63" />
          <path d="M561 212 q-24 -10 -28 -24 q16 4 28 24z" fill="#5d8f70" />
        </g>
      </g>

      {/* Desk */}
      <rect x="0" y="266" width="640" height="10" fill="#3a2c30" />
      <rect x="0" y="276" width="640" height="84" fill="#231a1f" />
      <rect x="0" y="266" width="640" height="2" fill="#fff" opacity="0.06" />

      {/* Lamp */}
      <g>
        <polygon className="lofi-cone" points="104,194 150,190 214,268 34,268" fill="url(#lofi-cone)" />
        <ellipse cx="112" cy="266" rx="24" ry="4" fill="#15111a" />
        <path d="M112 264 L 138 214 L 124 190" fill="none" stroke="#2f2836" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M98 196 L 116 168 L 150 182 L 152 192 Z" fill="#3a3044" />
        <ellipse cx="126" cy="192" rx="25" ry="3.5" style={{ fill: theme.lamp, ...t }} opacity="0.9" />
      </g>

      {/* Mug + steam */}
      <g>
        <rect x="168" y="244" width="20" height="22" rx="3" fill="#cfc6ff" opacity="0.9" />
        <path d="M188 249 q9 1 0 11" fill="none" stroke="#cfc6ff" strokeWidth="3" opacity="0.9" />
        {[0, 1, 2].map((i) => (
          <path
            key={i}
            className="lofi-steam"
            d={`M${173 + i * 5} 240 q-4 -6 0 -12 t0 -12`}
            fill="none"
            stroke="#fff"
            strokeOpacity="0.5"
            strokeWidth="1.6"
            strokeLinecap="round"
            style={{ animationDelay: `${-i * 1.1}s` }}
          />
        ))}
      </g>

      {/* Record player */}
      <g>
        <rect x="436" y="246" width="128" height="22" rx="3" fill="#2f2428" />
        <rect x="436" y="246" width="128" height="3" rx="1.5" fill="#fff" opacity="0.07" />
        <g transform="translate(492 249) scale(1 0.3)">
          <g className="lofi-spin">
            <circle r="40" fill="#0f0c10" />
            <circle r="33" fill="none" stroke="#2a2430" strokeWidth="1" />
            <circle r="26" fill="none" stroke="#2a2430" strokeWidth="1" />
            <path d="M0 -40 A40 40 0 0 1 28 -28 L 0 0 Z" fill="#fff" opacity="0.07" />
            <circle r="11" fill="url(#lofi-phones)" />
            <circle r="2" fill="#0f0c10" />
          </g>
        </g>
        <circle cx="548" cy="252" r="4" fill="#4a3c44" />
        <path d="M548 252 L 532 242 L 512 248" fill="none" stroke="#b9b0c4" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="554" cy="262" r="2" style={{ fill: theme.lamp, ...t }} className="lofi-led" />
      </g>

      {/* Notebook */}
      <path d="M226 262 L 314 258 L 322 268 L 228 272 Z" fill="#e9e1d4" opacity="0.92" />
      <path d="M232 264 L 300 261 M 234 267 L 290 264.5" stroke="#9a8f9e" strokeWidth="0.8" opacity="0.6" />

      {/* The listener, seen from behind, turned a little toward the window */}
      <g>
        {/* chair back */}
        <rect x="206" y="236" width="104" height="124" rx="16" fill="#18131c" />
        {/* body: hoodie */}
        <path d="M200 360 C 196 300, 204 250, 226 226 Q 258 210, 290 226 C 312 250, 320 300, 318 360 Z" fill="#3b3550" />
        <path d="M232 224 Q 258 238, 286 224 Q 280 246, 258 248 Q 236 246, 232 224 Z" fill="#332d46" />
        {/* writing arm */}
        <path d="M300 238 C 322 250, 330 262, 312 268" fill="none" stroke="#3b3550" strokeWidth="15" strokeLinecap="round" />
        <g className="lofi-write">
          <path d="M308 266 L 324 247" stroke="#f2c46a" strokeWidth="2.4" strokeLinecap="round" />
          <path d="M324 247 l2 -2.4" stroke="#f2a97f" strokeWidth="2.4" strokeLinecap="round" />
          <circle cx="309" cy="265" r="5.5" fill="#c99580" />
        </g>
        {/* other arm */}
        <path d="M214 240 C 196 254, 198 266, 230 268" fill="none" stroke="#3b3550" strokeWidth="15" strokeLinecap="round" />

        {/* head: nods on the beat */}
        <g className="lofi-nod">
          <rect x="249" y="194" width="18" height="20" rx="6" fill="#9c7262" />
          <circle cx="258" cy="172" r="29" fill="#1f171c" />
          <path d="M229 172 a29 29 0 0 1 58 0" fill="none" style={{ stroke: theme.rim, ...t }} strokeOpacity="0.35" strokeWidth="2" />
          {/* bun with a hair tie */}
          <circle cx="263" cy="136" r="13" fill="#1f171c" />
          <path d="M252 144 q11 6 22 0" style={{ stroke: theme.rim, ...t }} strokeOpacity="0.5" strokeWidth="1.5" fill="none" />
          <rect x="255" y="144" width="16" height="2.5" rx="1.25" fill="#b9abff" opacity="0.85" />
          {/* loose strands */}
          <path d="M233 186 q-4 10 2 18 M283 186 q4 10 -2 18" stroke="#1f171c" strokeWidth="3" strokeLinecap="round" fill="none" />
          {/* headphones */}
          <path d="M231 168 C 232 140, 284 140, 285 168" fill="none" stroke="#2a2433" strokeWidth="5" strokeLinecap="round" />
          <rect x="223" y="160" width="14" height="24" rx="6" fill="url(#lofi-phones)" />
          <rect x="279" y="160" width="14" height="24" rx="6" fill="url(#lofi-phones)" />
        </g>
      </g>

      {/* Dust in the lamp light, and warm motes on bright moods */}
      <g fill="#fff">
        {(theme.weather === "motes" ? MOTES : MOTES.slice(0, 6)).map((m, i) => (
          <circle key={i} className="lofi-mote" cx={m.x} cy={m.y} r={m.s} opacity="0.5" style={{ animationDelay: `${m.delay}s` }} />
        ))}
      </g>

      <rect width="640" height="360" fill="url(#lofi-vignette)" pointerEvents="none" />
    </svg>
  );
}
