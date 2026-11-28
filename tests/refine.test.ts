import { describe, expect, it } from "vitest";

import { emptyScores } from "@/lib/emotion/taxonomy";
import { blendProfile, describeRefinement, parseRefinement } from "@/lib/recommendations/refine";

import { profile } from "./helpers";

describe("parseRefinement", () => {
  it("reads plain direction requests", () => {
    expect(parseRefinement("make it calmer")).toEqual({ shift: "calmer" });
    expect(parseRefinement("something more upbeat")).toEqual({ shift: "brighter" });
    expect(parseRefinement("a bit of hope")).toEqual({ shift: "brighter" });
  });

  it("treats negated energy as calmer", () => {
    expect(parseRefinement("less upbeat please")).toEqual({ shift: "calmer" });
    expect(parseRefinement("not so fast")).toEqual({ shift: "calmer" });
  });

  it("reads vocal preferences, including 'no vocals'", () => {
    expect(parseRefinement("no vocals")).toEqual({ vocals: "instrumental" });
    expect(parseRefinement("instrumental and slower")).toEqual({ shift: "calmer", vocals: "instrumental" });
    expect(parseRefinement("songs with singing")).toEqual({ vocals: "vocal" });
  });

  it("returns null for feelings, which go to the emotion model instead", () => {
    expect(parseRefinement("I also feel a bit lonely")).toBeNull();
    expect(parseRefinement("   ")).toBeNull();
  });

  it("describes what changed", () => {
    expect(describeRefinement({ shift: "calmer", vocals: "instrumental" })).toBe("calmer · instrumental");
    expect(describeRefinement({ vocals: "vocal" })).toBe("with vocals");
  });
});

describe("blendProfile", () => {
  it("mixes scores and re-picks the primary mood", () => {
    const base = profile("CALM_PEACEFUL", 0.4);
    const scores = { ...emptyScores(), LOW_SAD: 1 };
    const heavy = blendProfile(base, { scores, intensity: 0.8 }, 0.8);
    expect(heavy.primaryEmotion).toBe("LOW_SAD");
    expect(heavy.intensity).toBeCloseTo(0.72);

    const light = blendProfile(base, { scores, intensity: 0.8 }, 0.2);
    expect(light.primaryEmotion).toBe("CALM_PEACEFUL");
    expect(light.secondaryEmotions).toContain("LOW_SAD");
  });
});
