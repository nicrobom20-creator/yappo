import { useState, type ReactNode } from "react";
import type { Pose } from "../types";

// One atlas shared between states. Keep the existing vector bird if loading fails.
export function StudioBird({ pose, talking, fallback }: { pose: Pose; talking: boolean; fallback: ReactNode }) {
  const [loaded, setLoaded] = useState(false);
  const state = talking ? "speak" : pose === "jump" || pose === "celebrate" ? "joy"
    : pose === "wave" || pose === "point" ? "wave"
    : pose === "listen" || pose === "think" ? "listen" : "idle";
  return <>
    {!loaded && fallback}
    <span className={`studio-box ${loaded ? "loaded" : ""}`}>
      <span className={`studio-frame studio-${state}`}>
        <img src="/mascots/yappo-studio.webp" alt="" draggable={false}
          onLoad={() => setLoaded(true)} onError={() => setLoaded(false)} />
      </span>
    </span>
  </>;
}
