import { lazy, Suspense, useEffect, useState } from "react";
import { motion } from "framer-motion";
import type { MascotId, Pose } from "../types";
import { Character } from "./Character";
import { useMotionPreference } from "../lib/motion";
import { useMinimal } from "../lib/presentation";

const RiveCompanion = lazy(() => import("./RiveCompanion").then((module) => ({ default: module.RiveCompanion })));

const cache = new Map<string, boolean>();

export function Companion({
  studio = false,
  mascot,
  pose = "idle",
  className = "",
  rivSrc,
  outfit = "",
  outfits,
  pet = "sprout",
  tint = "",
}: {
  mascot: MascotId;
  studio?: boolean;
  pose?: Pose;
  className?: string;
  rivSrc?: string;
  outfit?: string;
  /** Several worn pieces at once (one per wardrobe slot). Overrides `outfit`. */
  outfits?: string[];
  pet?: string;
  tint?: string;
}) {
  const { reduced } = useMotionPreference();
  const still = useMinimal() || reduced;
  const src = still ? "" : rivSrc || "";
  const [mode, setMode] = useState<"art" | "rive">(src && cache.get(src) ? "rive" : "art");

  useEffect(() => {
    if (!src) {
      setMode("art");
      return;
    }
    if (cache.has(src)) {
      setMode(cache.get(src) ? "rive" : "art");
      return;
    }
    let cancelled = false;
    fetch(src, { method: "HEAD" })
      .then((response) => {
        const type = response.headers.get("content-type") || "";
        const ok = response.ok && !type.includes("text/html");
        cache.set(src, ok);
        if (!cancelled && ok) setMode("rive");
      })
      .catch(() => {
        cache.set(src, false);
      });
    return () => {
      cancelled = true;
    };
  }, [src]);

  const painted = <Painted studio={studio} still={still} mascot={mascot} pose={pose} className={className} outfit={outfit} outfits={outfits} pet={pet} tint={tint} />;
  if (src && mode === "rive") {
    return (
      <Suspense fallback={painted}>
        <RiveCompanion
          src={src}
          pose={pose}
          className={className}
          onError={() => {
            cache.set(src, false);
            setMode("art");
          }}
        />
      </Suspense>
    );
  }
  return painted;
}

const PET_SCALE: Record<string, number> = { sprout: 0.82, cub: 0.92, grown: 1, elder: 1.08 };

const TINT: Record<string, string> = {
  gold: "sepia(0.45) saturate(1.5)",
  rose: "hue-rotate(-25deg) saturate(1.25)",
  sea: "hue-rotate(150deg) saturate(0.85)",
};

function Painted({ studio, still, mascot, pose, className, outfit = "", outfits, pet = "sprout", tint = "" }: { studio: boolean; still: boolean; mascot: MascotId; pose: Pose; className: string; outfit?: string; outfits?: string[]; pet?: string; tint?: string }) {
  const celebrate = pose === "celebrate" || pose === "jump";
  const leading = pose === "point" || pose === "run";
  return (
    <div className={`relative h-full w-full ${className}`} style={{ transform: `scale(${PET_SCALE[pet] || 1})`, transformOrigin: "center bottom" }}>
    <motion.div
      className="h-full w-full drop-shadow-[0_8px_12px_rgba(0,0,0,0.3)]"
      style={tint && TINT[tint] ? { filter: TINT[tint] } : undefined}
      initial={still ? false : leading ? { x: 28, opacity: 0 } : celebrate && !studio ? { y: 16 } : false}
      animate={{ x: 0, y: 0, opacity: 1 }}
      transition={{ duration: 0.4, ease: "easeOut" }}
    >
      <Character studio={studio} outfits={outfits || [outfit]} mascot={mascot} pose={pose} className="h-full w-full" />
    </motion.div>
    </div>
  );
}
