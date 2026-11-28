/**
 * The listening room's "tell Sonora what to add" box.
 *
 * Plain requests ("calmer", "no vocals") are read with simple keyword rules.
 * Anything else is treated as a feeling: it goes through Sonora's own emotion
 * model (the caller does that) and is blended into the current reading with
 * `blendProfile`. No language model is involved anywhere.
 */
import { EMOTIONS, emptyScores, type Emotion } from "@/lib/emotion/taxonomy";
import type { EmotionAnalysis, EmotionProfile } from "@/lib/emotion/types";

import type { ShiftDirection } from "./engine";

export type VocalChoice = "instrumental" | "vocal";

export interface Refinement {
  shift?: ShiftDirection;
  vocals?: VocalChoice;
}

const CALMER = /\b(calm(er)?|slow(er)?|soft(er)?|quiet(er)?|gentle|sleep(y)?|relax(ing)?|chill(er)?|mellow|wind down|less energy)\b/i;
const BRIGHTER = /\b(bright(er)?|upbeat|happ(y|ier)|energ(y|etic)|fast(er)?|lift|hope(ful)?|uplifting|more energy|livel(y|ier)|dance)\b/i;
const NO_VOCALS = /\b(instrumental|no (vocals?|voices?|words|lyrics|singing)|without (vocals?|voices?|words|lyrics|singing))\b/i;
const VOCALS = /\b(vocals?|voices?|singing|lyrics|sung|songs with words)\b/i;

/** Keyword rules for the plain requests. Returns null when nothing matched. */
export function parseRefinement(text: string): Refinement | null {
  const t = text.trim();
  if (!t) return null;
  const r: Refinement = {};
  // "less upbeat" / "not so fast" mean calmer, so check for negation first.
  const negatedBright = /\b(less|not( so)?|too)\s+(bright|upbeat|happy|energetic|fast|lively)\b/i.test(t);
  if (negatedBright || CALMER.test(t)) r.shift = "calmer";
  else if (BRIGHTER.test(t)) r.shift = "brighter";
  if (NO_VOCALS.test(t)) r.vocals = "instrumental";
  else if (VOCALS.test(t)) r.vocals = "vocal";
  return r.shift || r.vocals ? r : null;
}

/** Short, human summary of what a refinement changed, e.g. "calmer · instrumental". */
export function describeRefinement(r: Refinement): string {
  return [r.shift, r.vocals === "instrumental" ? "instrumental" : r.vocals === "vocal" ? "with vocals" : null].filter(Boolean).join(" · ");
}

/**
 * Folds a new reading into the current one. `weight` is how much the new
 * reading counts (0–1). Scores are mixed, then the primary and secondary
 * moods are re-picked from the mix.
 */
export function blendProfile(base: EmotionProfile, added: Pick<EmotionAnalysis, "scores" | "intensity">, weight = 0.5): EmotionProfile {
  const w = Math.min(1, Math.max(0, weight));
  const scores = emptyScores();
  for (const e of EMOTIONS) scores[e] = (base.scores[e] ?? 0) * (1 - w) + (added.scores[e] ?? 0) * w;
  const ranked = [...EMOTIONS].sort((a, b) => scores[b] - scores[a]);
  const primary: Emotion = ranked[0];
  const secondary = ranked.slice(1, 3).filter((e) => scores[e] >= Math.max(0.15, scores[primary] * 0.25));
  return {
    primaryEmotion: primary,
    secondaryEmotions: secondary,
    scores,
    intensity: Math.round((base.intensity * (1 - w) + added.intensity * w) * 100) / 100,
  };
}
