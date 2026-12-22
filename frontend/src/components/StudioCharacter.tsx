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
      const scale = bird && ["glasses", "shades"].includes(item) ? .85 : 1;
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

export function StudioCharacter({ mascot, pose, talking, fallback, items, animated: studio }: Props) {
  const staticMode = useSyncExternalStore(subscribe, () => reduced.matches);
  const animated = studio && !staticMode;
  const [loaded, setLoaded] = useState("");
  const state = talking ? "speak" : pose === "jump" || pose === "celebrate" ? "joy"
    : pose === "wave" || pose === "point" || pose === "run" ? "wave"
    : pose === "listen" || pose === "think" ? "listen" : "idle";
  const still = state === "wave" ? "point" : state === "joy" ? "celebrate" : "idle";
  const source = animated ? (mascot === "parrot" ? "yappo" : mascot) + "-studio" : mascot + "-" + still;
  const row = animated ? rows[state] : still === "point" ? 0 : still === "celebrate" ? 4 : 2;
  return <>
    {loaded !== source && fallback}
    <span className={`studio-box ${loaded === source ? "loaded" : ""}`}>
      <span key={items.length ? "dressed" : "plain"} className={`studio-frame studio-${state} ${animated ? "studio-motion" : "studio-still"}`}>
        <img key={source} src={`/mascots/${source}.webp`} alt="" draggable={false}
          onLoad={() => setLoaded(source)} onError={() => setLoaded("")} />
        {items.length > 0 && <Wardrobe items={items} mascot={mascot} row={row} animated={animated} />}
      </span>
    </span>
  </>;
}
