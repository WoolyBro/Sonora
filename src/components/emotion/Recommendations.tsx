"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { ListeningRoom, type Chip, type RoomGroup } from "@/components/room/ListeningRoom";
import { useLibrary } from "@/hooks/useLibrary";
import { catalog, getTrack, type Track } from "@/lib/catalog";
import { AnalysisError, analyzeFeeling } from "@/lib/emotion/client";
import { EMOTION_INFO, type Emotion } from "@/lib/emotion/taxonomy";
import type { EmotionProfile } from "@/lib/emotion/types";
import { library } from "@/lib/library/store";
import { recommend, type ShiftDirection } from "@/lib/recommendations/engine";
import { blendProfile, describeRefinement, parseRefinement, type VocalChoice } from "@/lib/recommendations/refine";

interface Item {
  track: Track;
  reason: string;
}
interface Groups {
  meet: Item[];
  shift: Item[];
  explore: Item[];
  shiftDirection: ShiftDirection;
  preferenceRelaxed: boolean;
}

const collectionTitles = new Map(catalog.collections.map((c) => [c.id, c.title]));

/**
 * Results of a check-in: fetches the picks (or computes them on-device if the
 * API can't be reached) and lays them out as a listening room. The room's
 * refine box and chips adjust the request; new feelings typed there are read
 * by Sonora's own emotion model and blended into the reading.
 */
export function Recommendations({ profile: initial, onAdjust, onRestart }: { profile: EmotionProfile; onAdjust: () => void; onRestart: () => void }) {
  const { prefs } = useLibrary();
  const [profile, setProfile] = useState(initial);
  const [added, setAdded] = useState<Emotion | null>(null);
  const [shift, setShift] = useState<ShiftDirection | null>(null);
  const [vocals, setVocals] = useState<VocalChoice | null>(null);
  const [groups, setGroups] = useState<Groups | null>(null);
  const [offline, setOffline] = useState(false);
  const [refining, setRefining] = useState(false);
  const [note, setNote] = useState<{ text: string; tone: "ok" | "error" } | null>(null);
  // Snapshot listening context once per check-in, so the list doesn't reshuffle
  // while you're listening to it (each play updates history).
  const [context] = useState(() => {
    const { favourites, history } = library.getState();
    return { favouriteIds: favourites.slice(0, 200), recentIds: history.slice(0, 50).map((h) => h.trackId) };
  });

  const request = useMemo(
    () => ({
      profile,
      shift: shift ?? undefined,
      preferences: { vocals: vocals ?? prefs.vocals, genres: prefs.genres },
      ...context,
    }),
    [profile, shift, vocals, prefs.vocals, prefs.genres, context],
  );

  const localFallback = useCallback(() => {
    const r = recommend(profile, catalog.tracks, request, collectionTitles);
    const strip = (g: typeof r.meet) => g.map(({ track, reason }) => ({ track, reason }));
    return { meet: strip(r.meet), shift: strip(r.shift), explore: strip(r.explore), shiftDirection: r.shiftDirection, preferenceRelaxed: r.preferenceRelaxed };
  }, [profile, request]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch("/api/recommendations", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(request),
        });
        if (!res.ok) throw new Error(String(res.status));
        const body = await res.json();
        const map = (g: { trackId: string; reason: string }[]) =>
          g.map((x) => ({ track: getTrack(x.trackId), reason: x.reason })).filter((x): x is Item => Boolean(x.track));
        if (!cancelled) {
          setOffline(false);
          setGroups({ meet: map(body.meet), shift: map(body.shift), explore: map(body.explore), shiftDirection: body.shiftDirection, preferenceRelaxed: body.preferenceRelaxed });
        }
      } catch {
        // Same engine, run locally: works offline and if the API is down.
        if (!cancelled) {
          setOffline(true);
          setGroups(localFallback());
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [request, localFallback]);

  const direction = groups?.shiftDirection ?? shift ?? "calmer";

  const roomGroups = useMemo<RoomGroup[]>(() => {
    if (!groups) return [];
    const seen = new Set<string>();
    const unique = (items: Item[]) => items.filter((i) => (seen.has(i.track.id) ? false : (seen.add(i.track.id), true)));
    return [
      { title: "Meets your mood", items: unique(groups.meet) },
      { title: direction === "calmer" ? "Then, a calmer room" : "Then, a little lift", items: unique(groups.shift) },
      { title: "Something different", items: unique(groups.explore) },
    ];
  }, [groups, direction]);

  const refine = async (text: string) => {
    const plain = parseRefinement(text);
    if (plain) {
      if (plain.shift) setShift(plain.shift);
      if (plain.vocals) setVocals(plain.vocals);
      setNote({ text: `Got it: ${describeRefinement(plain)}.`, tone: "ok" });
      return;
    }
    // Not a plain request, so read it as a feeling with Sonora's own model.
    setRefining(true);
    setNote({ text: "Reading that…", tone: "ok" });
    try {
      const a = await analyzeFeeling(text);
      setProfile((p) => blendProfile(p, a, 0.4));
      setAdded(a.primaryEmotion);
      setNote({
        text: a.supportSuggested
          ? "That sounds heavy. If you need someone to talk to, findahelpline.com lists free, confidential helplines."
          : `Added “${EMOTION_INFO[a.primaryEmotion].short}” to the mix.`,
        tone: "ok",
      });
    } catch (err) {
      setNote({ text: err instanceof AnalysisError ? err.message : "Couldn't read that. Try one of the chips instead.", tone: "error" });
    } finally {
      setRefining(false);
    }
  };

  const chips: Chip[] = [
    { id: "calmer", label: "Calmer", active: shift === "calmer", onToggle: () => setShift((s) => (s === "calmer" ? null : "calmer")) },
    { id: "brighter", label: "Brighter", active: shift === "brighter", onToggle: () => setShift((s) => (s === "brighter" ? null : "brighter")) },
    { id: "instrumental", label: "No vocals", active: vocals === "instrumental", onToggle: () => setVocals((v) => (v === "instrumental" ? null : "instrumental")) },
    { id: "vocal", label: "With vocals", active: vocals === "vocal", onToggle: () => setVocals((v) => (v === "vocal" ? null : "vocal")) },
  ];
  if (added) {
    chips.push({
      id: "undo",
      label: `Remove “${EMOTION_INFO[added].short}” ×`,
      active: false,
      onToggle: () => {
        setProfile(initial);
        setAdded(null);
        setNote(null);
      },
    });
  }

  const notices: string[] = [];
  if (groups?.preferenceRelaxed) notices.push(`There aren't enough ${vocals ?? prefs.vocals} tracks yet, so everything is included.`);
  if (offline) notices.push("Working offline: this playlist was put together on this device.");

  return (
    <ListeningRoom
      profile={profile}
      groups={roomGroups}
      loading={!groups}
      chips={chips}
      onRefine={refine}
      refining={refining}
      note={note}
      notices={notices}
      onAdjust={onAdjust}
      onRestart={onRestart}
    />
  );
}
