import { useId, useState, useSyncExternalStore, type ReactNode } from "react";
import type { MascotId, Pose } from "../types";
import { Outfit, pins } from "./Outfit";
import pieces from "./wardrobePieces.json";
import { anchors } from "./studioAnchors";

const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
function subscribe(listener: () => void) {
  reduced.addEventListener?.("change", listener);
  return () => reduced.removeEventListener?.("change", listener);
}

const rows = { wave: 0, speak: 1, idle: 2, listen: 3, joy: 4 };

type Props = {
  mascot: MascotId;
  pose: Pose;
  talking: boolean;
  animated: boolean;
  items: string[];
  fallback: ReactNode;
};

const face = ["glasses", "shades", "blush", "earrings", "bloom"];
const hats = ["beret", "cap", "studiocap", "beanie", "sunhat", "holly", "crown"];
const coats = ["trench", "hoodie", "linen", "wrap", "cape", "nightjacket"];

// One 5×6 WebP for all items. Use the existing vector pieces if the texture fails.
function Clothes({ items, head, bird }: { items: string[]; head: boolean; bird: boolean }) {
  const [failed, setFailed] = useState(false);
  if (failed) return <Outfit items={items} bird={bird} head={head} studio />;
  const worn = items.filter(item => (hats.includes(item) || face.includes(item)) === head);
  const layer = (item: string) => coats.includes(item) ? 0 : ["ribbon", "scarf", "velvet", "bowtie"].includes(item) ? 1 : 2;
  return <g data-worn={worn.join(" ")}>
    {worn.sort((a,b) => layer(a) - layer(b)).map(item => {
      const pin = item.startsWith("pin-") ? pins[item.slice(4)] : "";
      const tile = pieces.indexOf(pin ? "pin" : item);
      if (tile < 0) return null;
      const scale = !bird ? 1 : ["glasses", "shades"].includes(item) ? 1.055
        : ["cap", "studiocap", "sunhat", "beret"].includes(item) ? 1.14 : 1;
      return <g key={item} transform={`scale(${scale})`} data-piece={item}>
        <svg x="-128" y="-128" width="256" height="256" overflow="hidden"
          viewBox={`${tile % 5 * 256} ${Math.floor(tile / 5) * 256} 256 256`}>
          <image href="/mascots/wardrobe.webp" width="1280" height="1536" onError={() => setFailed(true)} />
        </svg>
        {pin && <text x="49" y="29" textAnchor="middle" fill="#fff5ce" fontSize="16" fontWeight="900">{pin}</text>}
      </g>;
    })}
  </g>;
}

// All attachment points are projected from the same Blender frame as the mascot.
function Wardrobe({ mascot, items, row, animated }: Pick<Props, "mascot" | "animated" | "items"> & { row: number }) {
  const id = useId().replace(/:/g, "");
  const bird = mascot === "parrot";
  const rig = bird ? "yappo" : mascot === "bunny" ? "bunny" : "cat";
  const poses = anchors[rig][row];
  return <svg className="studio-items" viewBox={`0 0 ${animated ? 3072 : 256} 256`} focusable="false">
    {(animated ? poses : poses.slice(0, 1)).map(([x, y, angle, cx, cy], index) =>
      <g key={index} transform={`translate(${256 * index} 0)`}>
        <g transform={`translate(${cx} ${cy}) scale(${bird ? ".84 .81" : ".78 .71"})`}>
          {index === 0 ? <g id={id + "body"}><Clothes items={items} bird={bird} head={false} /></g>
            : <use href={`#${id}body`} />}
        </g>
        <g transform={`translate(${x} ${y}) rotate(${angle}) scale(${mascot === "bunny" ? .92 : 1})`}>
          {index === 0 ? <g id={id + "head"}><Clothes items={items} bird={bird} head /></g>
            : <use href={`#${id}head`} />}
        </g>
      </g>
    )}
  </svg>;
}

function Frame({ mascot, source, items, state, animated, onLoad, onError, pending = false }: {
  mascot: MascotId; source: string; items: string[]; state: keyof typeof rows;
  animated: boolean; onLoad?: () => void; onError: () => void; pending?: boolean;
}) {
  return (
    <span className={pending ? "studio-box" : "studio-box loaded"}>
      <span key={items.length ? "dressed" : "plain"} className={pending ? undefined : `studio-frame studio-${state} ${animated ? "studio-motion" : "studio-still"}`}>
        <img src={`/mascots/${source}.webp?v=2`} alt="" draggable={false} onLoad={onLoad} onError={onError} />
        {items.length > 0 && !pending && <Wardrobe items={items} mascot={mascot} row={rows[state]} animated={animated} />}
      </span>
    </span>
  );
}

export function StudioCharacter({ mascot, pose, talking, fallback, items, animated: studio }: Props) {
  const staticMode = useSyncExternalStore(subscribe, () => reduced.matches);
  const [atlas, setAtlas] = useState<"loading" | "ready" | "failed">("loading");
  const [brokenStill, setBrokenStill] = useState("");
  const animated = studio && !staticMode && atlas !== "failed";
  const state = talking ? "speak" : pose === "jump" || pose === "celebrate" ? "joy"
    : pose === "wave" || pose === "point" || pose === "run" ? "wave"
    : pose === "listen" || pose === "think" ? "listen" : "idle";
  const still = state === "wave" ? "point" : state === "joy" ? "celebrate" : "idle";
  const source = mascot + "-" + still;
  // The small matching render doubles as a poster on slow connections. The SVG is
  // only necessary if neither render can be displayed. No atlas in reduced motion.
  return <>
    {(!animated || atlas !== "ready") && (brokenStill === source ? fallback :
      <Frame key={source} mascot={mascot} items={items} source={source} animated={false}
        state={still === "idle" ? "idle" : state} onError={() => setBrokenStill(source)} />)}
    {animated && <Frame key="atlas" mascot={mascot} items={items} state={state} animated
      source={(mascot === "parrot" ? "yappo" : mascot) + "-studio"} pending={atlas !== "ready"}
      onLoad={() => setAtlas("ready")} onError={() => setAtlas("failed")} />}
  </>;
}
