"use client";

import { useEffect, useRef } from "react";

import { useReducedMotion } from "@/hooks/useMedia";

/**
 * The listening room's scene: a hand-built Blender loop (blender/kitten-bushes) of a fluffy
 * ginger kitten in a golden-hour meadow. Seven seconds, made to repeat seamlessly.
 *
 * Muted and inline so browsers allow it to play on its own. It pauses while off screen or in a
 * background tab, and stays on its first frame for people who prefer reduced motion.
 */
export function RoomVideo({ className = "" }: { className?: string }) {
  const ref = useRef<HTMLVideoElement>(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const video = ref.current;
    if (!video) return;
    if (reduced) {
      video.pause();
      return;
    }
    let onScreen = true;
    const sync = () => {
      if (onScreen && document.visibilityState === "visible") video.play().catch(() => {});
      else video.pause();
    };
    const io = new IntersectionObserver(([entry]) => {
      onScreen = entry.isIntersecting;
      sync();
    });
    io.observe(video);
    document.addEventListener("visibilitychange", sync);
    sync();
    return () => {
      io.disconnect();
      document.removeEventListener("visibilitychange", sync);
    };
  }, [reduced]);

  return (
    <video
      ref={ref}
      src="/room/kitten-meadow.mp4"
      poster="/room/kitten-meadow.jpg"
      muted
      loop
      playsInline
      preload="auto"
      disablePictureInPicture
      aria-label="A fluffy ginger kitten runs along a path through a calm golden-hour meadow, stops to look at you, then bounds away."
      className={`object-cover ${className}`}
    />
  );
}
