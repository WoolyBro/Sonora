"use client";

import { useEffect, useRef } from "react";

import { useReducedMotion } from "@/hooks/useMedia";

/**
 * The listening room's scene: a hand-built Blender loop (blender/kitten-bushes/build_cozy.py)
 * of a fluffy ginger kitten asleep on a cushion by the fire, breathing and purring, with one
 * big stretch and yawn. Twelve seconds, made to repeat seamlessly.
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
      src="/room/cozy-nap.mp4"
      poster="/room/cozy-nap.jpg"
      muted
      loop
      playsInline
      preload="auto"
      disablePictureInPicture
      aria-label="A fluffy ginger kitten sleeps curled on a cushion by a crackling fire, breathing slowly as little z's drift up; now and then it stretches and yawns, then settles back down."
      className={`object-cover ${className}`}
    />
  );
}
