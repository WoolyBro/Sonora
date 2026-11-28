import type { Emotion } from "@/lib/emotion/taxonomy";

/**
 * How the garden looks for each mood: time of day, light, palette and
 * weather. Colours are hex so they can be mixed at render time.
 */
export type Weather = "rain" | "storm" | "fog" | "fireflies" | "butterflies" | "petals" | "wind" | "dust";

export interface GardenTheme {
  /** Sky gradient: top, middle, horizon. */
  sky: [string, string, string];
  orb: "sun" | "moon" | null;
  orbPos: [number, number];
  orbColor: string;
  orbRadius: number;
  stars: boolean;
  /** Far and near hills. */
  hills: [string, string];
  treeLine: string;
  /** Ground at the horizon and at the front. */
  ground: [string, string];
  /** Leaves: shadow, mid, lit. */
  leaf: [string, string, string];
  /** Colour of the key light (sun, moon, sky). */
  light: string;
  /** Atmospheric haze colour and strength. */
  haze: string;
  hazeAmount: number;
  /** How much the night darkens the near objects (0–1). */
  shade: number;
  weather: Weather;
  clouds: number;
  cloudColor: string;
  wind: number;
  flowers?: string[];
  rays?: boolean;
}

export const GARDEN_THEMES: Record<Emotion, GardenTheme> = {
  LOW_SAD: {
    sky: ["#18213b", "#2f3d63", "#55618a"],
    orb: null,
    orbPos: [1200, 220],
    orbColor: "#cfd8ff",
    orbRadius: 0,
    stars: false,
    hills: ["#3e4b6c", "#2d3954"],
    treeLine: "#1d2839",
    ground: ["#2a3a44", "#121b22"],
    leaf: ["#0f1f1a", "#223b2e", "#3b5a46"],
    light: "#a9bcec",
    haze: "#7e8cb6",
    hazeAmount: 0.45,
    shade: 0.32,
    weather: "rain",
    clouds: 7,
    cloudColor: "#39456a",
    wind: 0.7,
  },
  ANXIOUS_WORRIED: {
    sky: ["#272150", "#5a4a86", "#c58fa3"],
    orb: "sun",
    orbPos: [1180, 505],
    orbColor: "#ffc6a6",
    orbRadius: 38,
    stars: false,
    hills: ["#5d4c7c", "#433a63"],
    treeLine: "#2b2544",
    ground: ["#3c3a50", "#1a1a27"],
    leaf: ["#16211f", "#2b3e35", "#4d6650"],
    light: "#f0b9cc",
    haze: "#c79ab7",
    hazeAmount: 0.4,
    shade: 0.22,
    weather: "wind",
    clouds: 6,
    cloudColor: "#6c5b90",
    wind: 1.35,
  },
  ANGRY_FRUSTRATED: {
    sky: ["#170d15", "#3c1d28", "#7a3a32"],
    orb: null,
    orbPos: [800, 200],
    orbColor: "#ffd2c0",
    orbRadius: 0,
    stars: false,
    hills: ["#4a2a30", "#321c23"],
    treeLine: "#1c1115",
    ground: ["#2c201f", "#120c0d"],
    leaf: ["#11170f", "#253122", "#3f4c36"],
    light: "#ffb48e",
    haze: "#9a4c44",
    hazeAmount: 0.38,
    shade: 0.4,
    weather: "storm",
    clouds: 9,
    cloudColor: "#2c1820",
    wind: 1.6,
  },
  STRESSED_OVERWHELMED: {
    sky: ["#372b3c", "#7a5958", "#dc9f70"],
    orb: "sun",
    orbPos: [420, 500],
    orbColor: "#ffd2a0",
    orbRadius: 46,
    stars: false,
    hills: ["#7c5b5a", "#5a4248"],
    treeLine: "#32252b",
    ground: ["#4c3d34", "#1f1815"],
    leaf: ["#1a2119", "#32422e", "#586d47"],
    light: "#ffc98e",
    haze: "#e0a37a",
    hazeAmount: 0.5,
    shade: 0.16,
    weather: "dust",
    clouds: 8,
    cloudColor: "#8c6b6a",
    wind: 0.9,
  },
  NUMB_DISCONNECTED: {
    sky: ["#868c9c", "#a8aebb", "#c9cdd5"],
    orb: "sun",
    orbPos: [1020, 270],
    orbColor: "#f6f6f2",
    orbRadius: 44,
    stars: false,
    hills: ["#a9aeb9", "#959ba8"],
    treeLine: "#7a808e",
    ground: ["#7d8a84", "#4a5550"],
    leaf: ["#33413a", "#4f6055", "#76877a"],
    light: "#eef0f4",
    haze: "#d4d8e0",
    hazeAmount: 0.7,
    shade: 0.04,
    weather: "fog",
    clouds: 0,
    cloudColor: "#c4c8d0",
    wind: 0.35,
  },
  POSITIVE_JOYFUL: {
    sky: ["#3f86cc", "#8cc0e8", "#f7dcab"],
    orb: "sun",
    orbPos: [1260, 230],
    orbColor: "#fff3c8",
    orbRadius: 58,
    stars: false,
    hills: ["#8fb68a", "#6c9a67"],
    treeLine: "#477546",
    ground: ["#82b05b", "#3a6a2b"],
    leaf: ["#285524", "#4b8738", "#94c964"],
    light: "#fff1b4",
    haze: "#fbe7c0",
    hazeAmount: 0.35,
    shade: 0,
    weather: "butterflies",
    clouds: 5,
    cloudColor: "#ffffff",
    wind: 0.8,
    flowers: ["#ffd34d", "#ff8fa3", "#ffffff"],
    rays: true,
  },
  AFFECTIONATE_CONNECTED: {
    sky: ["#55387a", "#c56f99", "#ffc49b"],
    orb: "sun",
    orbPos: [360, 470],
    orbColor: "#ffdcb4",
    orbRadius: 66,
    stars: false,
    hills: ["#a2718f", "#7d5473"],
    treeLine: "#482f46",
    ground: ["#6a6748", "#2f2c26"],
    leaf: ["#202d26", "#3c573b", "#71915a"],
    light: "#ffcaa8",
    haze: "#ffbdb8",
    hazeAmount: 0.42,
    shade: 0.08,
    weather: "petals",
    clouds: 6,
    cloudColor: "#ffb6c6",
    wind: 0.7,
    flowers: ["#ffb3c7", "#fff0f4"],
    rays: true,
  },
  CALM_PEACEFUL: {
    sky: ["#060f1e", "#122744", "#28496b"],
    orb: "moon",
    orbPos: [1230, 185],
    orbColor: "#eef7ff",
    orbRadius: 32,
    stars: true,
    hills: ["#1e3450", "#172a40"],
    treeLine: "#0d1929",
    ground: ["#173027", "#081410"],
    leaf: ["#0a1915", "#153029", "#285249"],
    light: "#c2e4ff",
    haze: "#4f7aa0",
    hazeAmount: 0.32,
    shade: 0.42,
    weather: "fireflies",
    clouds: 3,
    cloudColor: "#28426a",
    wind: 0.45,
  },
};
