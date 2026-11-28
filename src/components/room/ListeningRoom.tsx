"use client";

import { ArrowUp, LoaderCircle, Maximize2, Minimize2, Play, RotateCcw, SlidersHorizontal, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { MoodOrb } from "@/components/emotion/MoodPicker";
import { Cover } from "@/components/music/Cover";
import { FavouriteButton } from "@/components/music/FavouriteButton";
import { Equaliser } from "@/components/music/TrackItems";
import { TimeLabel, TransportControls, VolumeControl } from "@/components/player/Controls";
import { usePlayer } from "@/components/player/PlayerProvider";
import { WaveSeek } from "@/components/player/WaveSeek";
import { cn } from "@/components/ui/styles";
import { formatTime } from "@/lib/audio/format";
import type { Track } from "@/lib/catalog";
import { EMOTION_INFO } from "@/lib/emotion/taxonomy";
import type { EmotionProfile } from "@/lib/emotion/types";

import { LofiScene } from "./LofiScene";

export const ROOM_LABEL = "Your check-in playlist";

export interface RoomItem {
  track: Track;
  reason: string;
}
export interface RoomGroup {
  title: string;
  items: RoomItem[];
}

export interface Chip {
  id: string;
  label: string;
  active: boolean;
  onToggle: () => void;
}

/* ───────────── Refine bar ───────────── */

function RefineBar({
  chips,
  onSubmit,
  busy,
  note,
}: {
  chips: Chip[];
  onSubmit: (text: string) => void;
  busy: boolean;
  note: { text: string; tone: "ok" | "error" } | null;
}) {
  const [value, setValue] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!value.trim() || busy) return;
    onSubmit(value);
    setValue("");
  };
  return (
    <div className="rounded-xl bg-[var(--panel)] p-2 sm:p-2.5">
      <form onSubmit={submit} className="flex items-center gap-2 rounded-lg bg-white/[0.06] py-1 pl-4 pr-1 ring-1 ring-transparent transition focus-within:bg-white/[0.08] focus-within:ring-white/20">
        <label htmlFor="room-refine" className="sr-only">
          Tell Sonora what to add
        </label>
        <input
          id="room-refine"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Tell Sonora what to add…"
          maxLength={400}
          autoComplete="off"
          className="min-w-0 flex-1 bg-transparent py-2 text-[15px] text-ink outline-none placeholder:text-faint"
        />
        <button
          type="submit"
          disabled={!value.trim() || busy}
          aria-label="Update playlist"
          className="play-fab h-9 w-9 shrink-0 disabled:pointer-events-none disabled:opacity-35"
        >
          {busy ? <LoaderCircle size={17} className="animate-spin" /> : <ArrowUp size={17} strokeWidth={2.4} />}
        </button>
      </form>
      <div className="mt-2 flex flex-wrap items-center gap-1.5 px-1">
        {chips.map((c) => (
          <button
            key={c.id}
            type="button"
            aria-pressed={c.active}
            onClick={c.onToggle}
            className={cn(
              "rounded-full px-3 py-1.5 text-[13px] transition",
              c.active ? "bg-ink text-bg" : "bg-white/[0.07] text-ink hover:bg-white/[0.13]",
            )}
          >
            {c.label}
          </button>
        ))}
        <p role="status" aria-live="polite" className={cn("ml-1 text-[13px]", note?.tone === "error" ? "text-danger" : "text-muted")}>
          {note?.text}
        </p>
      </div>
    </div>
  );
}

/* ───────────── Playlist ───────────── */

function Playlist({ groups, all }: { groups: RoomGroup[]; all: RoomItem[] }) {
  const player = usePlayer();
  const inRoom = player.sourceLabel === ROOM_LABEL;
  const total = all.reduce((s, i) => s + (i.track.duration ?? 0), 0);
  const tracks = all.map((i) => i.track);
  const starts = groups.map((_, gi) => groups.slice(0, gi).reduce((n, g) => n + g.items.length, 0));

  return (
    <section aria-labelledby="room-playlist" className="flex min-h-0 flex-col rounded-xl bg-[var(--panel)] lg:absolute lg:inset-0">
      <div className="flex items-center justify-between gap-3 px-4 pb-3 pt-4">
        <div className="min-w-0">
          <h2 id="room-playlist" className="text-[17px] font-semibold">
            Your playlist
          </h2>
          <p className="text-[13px] text-muted">
            {all.length} songs · about {Math.max(1, Math.round(total / 60))} min
          </p>
        </div>
        <button type="button" className="play-fab h-11 w-11 shrink-0" aria-label="Play your playlist" onClick={() => player.playTracks(tracks, 0, ROOM_LABEL)}>
          <Play size={18} fill="currentColor" className="ml-0.5" />
        </button>
      </div>

      <div className="no-scrollbar min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {groups.map((g, gi) => {
          const start = starts[gi];
          if (!g.items.length) return null;
          return (
            <div key={g.title} className="mt-2 first:mt-0">
              <h3 className="px-2 pb-1 pt-2 text-[12px] font-medium uppercase tracking-[0.08em] text-faint">{g.title}</h3>
              <ol>
                {g.items.map((item, k) => {
                  const i = start + k;
                  const current = inRoom && player.track?.id === item.track.id;
                  return (
                    <li
                      key={item.track.id}
                      className={cn("group relative flex items-center gap-3 rounded-md px-2 py-1.5 transition hover:bg-white/[0.06]", current && "bg-white/[0.08]")}
                    >
                      <span className="flex w-5 shrink-0 justify-center text-[13px] tabular-nums text-muted">
                        {current ? <Equaliser paused={player.status !== "playing"} className="text-[var(--atmo-ink)]" /> : i + 1}
                      </span>
                      <span className="h-10 w-10 shrink-0 overflow-hidden rounded">
                        <Cover seed={item.track.id} mood={item.track.primaryMood} artwork={item.track.artwork} rounded="rounded" />
                      </span>
                      <button
                        type="button"
                        onClick={() => (current ? player.toggle() : player.playTracks(tracks, i, ROOM_LABEL))}
                        aria-current={current ? "true" : undefined}
                        aria-label={`${current && player.status === "playing" ? "Pause" : "Play"} ${item.track.title} by ${item.track.artist}`}
                        className="min-w-0 flex-1 text-left after:absolute after:inset-0 after:rounded-md"
                      >
                        <span className={cn("block truncate text-[15px]", current ? "text-[var(--atmo-ink)]" : "text-ink")}>{item.track.title}</span>
                        <span className="block truncate text-[13px] text-muted">
                          {item.track.artist}
                          <span className="text-faint"> · {item.reason}</span>
                        </span>
                      </button>
                      <FavouriteButton trackId={item.track.id} title={item.track.title} size={16} className="relative z-10 opacity-100 md:opacity-0 md:group-hover:opacity-100 md:focus-visible:opacity-100" />
                      <span className="w-10 shrink-0 text-right text-[13px] tabular-nums text-muted">{formatTime(item.track.duration ?? 0)}</span>
                    </li>
                  );
                })}
              </ol>
            </div>
          );
        })}
      </div>
    </section>
  );
}

/* ───────────── Stage: scene + controls ───────────── */

type FullMode = "none" | "native" | "overlay";

function Stage({ profile, all }: { profile: EmotionProfile; all: RoomItem[] }) {
  const player = usePlayer();
  const stageRef = useRef<HTMLDivElement>(null);
  const [full, setFull] = useState<FullMode>("none");
  // The room's own playlist, or whatever is already playing (the bottom
  // player bar is hidden here, so the room must always offer its controls).
  const inRoom = player.sourceLabel === ROOM_LABEL && Boolean(player.track);
  const track = player.track;
  const reason = track ? all.find((i) => i.track.id === track.id)?.reason : null;
  const playing = player.status === "playing";
  const tracks = all.map((i) => i.track);

  useEffect(() => {
    const onChange = () => setFull((f) => (document.fullscreenElement === stageRef.current ? "native" : f === "native" ? "none" : f));
    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, []);

  // The overlay fallback (phones without element fullscreen) closes on Escape.
  useEffect(() => {
    if (full !== "overlay") return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setFull("none");
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [full]);

  const toggleFull = async () => {
    if (full === "native") return void document.exitFullscreen().catch(() => setFull("none"));
    if (full === "overlay") return setFull("none");
    const el = stageRef.current;
    if (el && typeof el.requestFullscreen === "function" && document.fullscreenEnabled) {
      try {
        // Some embedded browsers neither enter fullscreen nor reject, so give
        // it a moment and check before falling back.
        await Promise.race([el.requestFullscreen(), new Promise((r) => setTimeout(r, 600))]);
        if (document.fullscreenElement === el) return;
      } catch {
        // fall through to the overlay
      }
    }
    setFull("overlay");
  };

  const isFull = full !== "none";
  const info = EMOTION_INFO[profile.primaryEmotion];

  return (
    <div
      ref={stageRef}
      className={cn(
        "flex flex-col overflow-hidden bg-[var(--panel)]",
        isFull ? "h-full w-full" : "rounded-xl",
        full === "overlay" && "fixed inset-0 z-[80]",
      )}
    >
      <div className={cn("relative overflow-hidden bg-black", isFull ? "min-h-0 flex-1" : "aspect-video")}>
        <LofiScene mood={profile.primaryEmotion} bpm={track?.bpm ?? null} playing={playing} className="absolute inset-0 h-full w-full" />

        {/* Stream-style overlays */}
        <div className="pointer-events-none absolute left-3 top-3 flex items-center gap-2 rounded-full bg-black/45 py-1 pl-1.5 pr-3 text-[12px] text-white/85 backdrop-blur-sm">
          <MoodOrb mood={profile.primaryEmotion} className="h-4 w-4" />
          {info.short} · {Math.round(profile.intensity * 100)}%
        </div>
        <button
          type="button"
          onClick={toggleFull}
          aria-label={isFull ? "Exit full screen" : "Full screen"}
          className="absolute right-3 top-3 z-10 flex h-9 w-9 items-center justify-center rounded-full bg-black/45 text-white/90 backdrop-blur-sm transition hover:scale-105 hover:bg-black/65"
        >
          {full === "overlay" ? <X size={17} /> : isFull ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
        </button>
        {!inRoom && (
          <button
            type="button"
            onClick={() => player.playTracks(tracks, 0, ROOM_LABEL)}
            className="group absolute inset-0 flex items-end justify-center pb-6 sm:pb-8"
            aria-label="Play your playlist"
          >
            <span className="flex items-center gap-3 rounded-full bg-black/50 py-2 pl-2 pr-5 text-[15px] font-semibold text-white backdrop-blur-sm transition group-hover:bg-black/65">
              <span className="play-fab h-10 w-10">
                <Play size={17} fill="currentColor" className="ml-0.5" />
              </span>
              {track ? "Play your check-in playlist" : "Press play to start the room"}
            </span>
          </button>
        )}
      </div>

      <div className={cn("px-4 pb-4 pt-3 sm:px-5", isFull && "mx-auto w-full max-w-3xl")}>
        <div className="flex items-center gap-3">
          {track ? (
            <>
              <span className="h-11 w-11 shrink-0 overflow-hidden rounded">
                <Cover seed={track.id} mood={track.primaryMood} artwork={track.artwork} rounded="rounded" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[15px] font-semibold">{track.title}</p>
                <p className="truncate text-[13px] text-muted">
                  {track.artist}
                  {reason && <span className="text-faint"> · {reason}</span>}
                </p>
              </div>
              <FavouriteButton trackId={track.id} title={track.title} size={18} />
            </>
          ) : (
            <div className="min-w-0 flex-1">
              <p className="text-[15px] font-semibold">Your room is ready</p>
              <p className="text-[13px] text-muted">{all.length} songs picked for feeling {info.short}. Press play, or pick one from the list.</p>
            </div>
          )}
        </div>

        <div className="mt-3 flex items-center gap-3">
          {track ? <TimeLabel which="current" /> : <span className="w-10 text-right text-xs tabular-nums text-muted">0:00</span>}
          {track ? (
            <WaveSeek peaks={track.peaks} rest="rgb(255 255 255 / 0.16)" className="flex-1" />
          ) : (
            <div className="h-[30px] flex-1" aria-hidden="true">
              <div className="mt-[14px] h-[2px] rounded-full bg-white/15" />
            </div>
          )}
          {track ? <TimeLabel which="total" /> : <span className="w-10 text-xs tabular-nums text-muted">{formatTime(all[0]?.track.duration ?? 0)}</span>}
        </div>

        <div className="mt-2 grid grid-cols-[1fr_auto_1fr] items-center">
          <span />
          {track ? (
            <TransportControls />
          ) : (
            <button type="button" onClick={() => player.playTracks(tracks, 0, ROOM_LABEL)} aria-label="Play your playlist" className="play-fab h-11 w-11">
              <Play size={18} fill="currentColor" className="ml-0.5" />
            </button>
          )}
          <div className="hidden justify-end md:flex">{track && <VolumeControl />}</div>
        </div>
      </div>
    </div>
  );
}

/* ───────────── Room ───────────── */

export function ListeningRoom({
  profile,
  groups,
  loading,
  chips,
  onRefine,
  refining,
  note,
  notices,
  onAdjust,
  onRestart,
}: {
  profile: EmotionProfile;
  groups: RoomGroup[];
  loading: boolean;
  chips: Chip[];
  onRefine: (text: string) => void;
  refining: boolean;
  note: { text: string; tone: "ok" | "error" } | null;
  notices: string[];
  onAdjust: () => void;
  onRestart: () => void;
}) {
  const all = groups.flatMap((g) => g.items);
  const info = EMOTION_INFO[profile.primaryEmotion];

  return (
    <div data-room="" className="mx-auto w-full max-w-[1400px] pb-8">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-3 px-1">
        <div>
          <p className="text-[13px] text-muted">Listening for</p>
          <h1 className="font-headline text-[clamp(1.6rem,3.4vw,2.4rem)] leading-tight">
            {info.label}
            <span className="text-muted"> · {Math.round(profile.intensity * 100)}%</span>
          </h1>
          {profile.secondaryEmotions.length > 0 && (
            <p className="text-[13px] text-muted">with a little {profile.secondaryEmotions.map((s) => EMOTION_INFO[s].short).join(" & ")}</p>
          )}
        </div>
        <div className="flex gap-1">
          <button type="button" onClick={onAdjust} className="inline-flex items-center gap-2 rounded-full px-3 py-2 text-sm text-muted transition hover:bg-white/[0.07] hover:text-ink">
            <SlidersHorizontal size={15} /> Adjust reading
          </button>
          <button type="button" onClick={onRestart} className="inline-flex items-center gap-2 rounded-full px-3 py-2 text-sm text-muted transition hover:bg-white/[0.07] hover:text-ink">
            <RotateCcw size={15} /> New check-in
          </button>
        </div>
      </div>

      <RefineBar chips={chips} onSubmit={onRefine} busy={refining} note={note} />

      {notices.map((n) => (
        <p key={n} className="mt-2 px-1 text-[13px] text-faint">
          {n}
        </p>
      ))}

      <div className="mt-2 flex flex-col gap-2 lg:grid lg:grid-cols-[minmax(0,5fr)_minmax(0,8fr)]">
        <div className="order-2 lg:relative lg:order-1">
          {loading ? (
            <div className="space-y-2 rounded-xl bg-[var(--panel)] p-4" aria-busy="true" aria-label="Loading your playlist">
              {Array.from({ length: 7 }, (_, i) => (
                <div key={i} className="flex items-center gap-3">
                  <div className="h-10 w-10 animate-pulse rounded bg-white/[0.07]" />
                  <div className="h-4 flex-1 animate-pulse rounded bg-white/[0.07]" />
                </div>
              ))}
            </div>
          ) : (
            <Playlist groups={groups} all={all} />
          )}
        </div>
        <div className="order-1 lg:order-2">
          <Stage profile={profile} all={all} />
        </div>
      </div>
    </div>
  );
}
