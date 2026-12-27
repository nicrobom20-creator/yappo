import { useState, type CSSProperties, type ReactNode } from "react";
import type { MascotId, Pose } from "../types";
import { Outfit, pins } from "./Outfit";
import { LondonWingsPin } from "./LondonWings";
import pieces from "./wardrobePieces.json";
import { anchors } from "./studioAnchors";
import joints from "./joints.json";

const rows = { wave: 0, speak: 1, idle: 2, sad: 2, listen: 3, joy: 4 };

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
      if (item === "pin-london-trip") return <LondonWingsPin key={item} />;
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

type State = keyof typeof rows;
type Socket = typeof joints.yappo;

function Wardrobe({ mascot, items, head, socket }: Pick<Props, "mascot" | "items"> & { head: boolean; socket: Socket }) {
  if (!items.length) return null;
  const [x, y, angle] = head ? socket.eyes : socket.chest;
  const bird = mascot === "parrot";
  const scale = head ? mascot === "bunny" ? ".92" : "1" : bird ? ".84 .81" : ".78 .71";
  return <svg className="studio-items" viewBox="0 0 256 256" focusable="false">
    <g transform={`translate(${x*2.56} ${y*2.56}) rotate(${angle || 0}) scale(${scale})`}>
      <Clothes items={items} bird={bird} head={head} />
    </g>
  </svg>;
}

function Poster({ mascot, items, state, onError }: Pick<Props, "mascot" | "items"> & { state: State; onError: () => void }) {
  const rig = mascot === "parrot" ? "yappo" : mascot === "bunny" ? "bunny" : "cat";
  const [x, y, angle, cx, cy] = anchors[rig][rows[state]][0];
  const socket = { ...joints[rig], eyes: [x/2.56, y/2.56, angle], chest: [cx/2.56, cy/2.56] };
  const still = state === "wave" ? "point" : state === "joy" ? "celebrate" : "idle";
  return <span className="studio-box loaded">
    <span className={`studio-frame studio-still studio-${state}`}>
      <img src={`/mascots/${mascot}-${still}.webp?v=2`} alt="" draggable={false} onError={onError} />
      <Wardrobe mascot={mascot} items={items} head={false} socket={socket}/>
      <Wardrobe mascot={mascot} items={items} head socket={socket}/>
    </span>
  </span>;
}

const pivot = ([x, y]: number[]) => `${x}% ${y}%`;

// Keep the expression attached to the face, under glasses and other accessories.
function SadFace({ socket, bird, speaking }: { socket: Socket; bird: boolean; speaking: boolean }) {
  const [x, y, angle] = socket.eyes;
  const [mx, my] = socket.mouth;
  return <svg className="sad-face" viewBox="0 0 100 100" focusable="false" strokeLinecap="round" fill="none">
    <path transform={`translate(${x} ${y}) rotate(${angle})`} stroke="currentColor" strokeWidth="1.5"
      d="M-11 -7.1 Q-8 -7.1 -5 -9.7 M13 -7.9 Q10 -7.9 7 -10.4" />
    {!bird && !speaking && <path transform={`translate(${mx} ${my}) rotate(${angle})`}
      stroke="#532237" strokeWidth="1.1" d="M-3.1 1.25 Q0-1.6 3.1 1.25" />}
  </svg>;
}

// One decoded image. The shoulders and head turn about the projected Blender
// joints. Keeping the elements mounted across poses lets CSS retarget mid-turn.
function Puppet({ mascot, items, state, talking, src, animated }: Pick<Props, "mascot" | "items" | "talking" | "animated"> & { state: State; src: string }) {
  const socket = joints[mascot === "parrot" ? "yappo" : mascot];
  const style = {
    "--parts": `url("${src}")`, "--neck": pivot(socket.head),
    "--left": pivot(socket.left), "--right": pivot(socket.right),
    "--mouth": pivot(socket.mouth), "--eyes": pivot(socket.eyes),
    "--chin": `${socket.mouth[1] - 1.6}%`,
    "--eye-line": `${socket.eyes[2]}deg`,
  } as CSSProperties;
  return <span className="studio-box loaded">
    <span className={`studio-frame studio-parts ${animated ? "studio-motion" : "studio-still"} studio-${state}${animated && talking ? " studio-speak" : ""}`} style={style}>
      <span className="actor-pose">
        <span className="part feet" />
        <span className="actor-breath">
          <span className="part torso" />
          {mascot === "parrot" && items.every(item => face.includes(item) || hats.includes(item)) &&
            <span className="cafe-apron" />}
          <Wardrobe mascot={mascot} items={items} head={false} socket={socket} />
          <span className="arm-left"><span className="part paw-left" /></span>
          <span className="arm-right"><span className="part paw-right" /></span>
          <span className="actor-neck">
            <span className="actor-head">
              <span className="part face" />
              <span className="part eyes" />
              <span className="part lids" />
              <span className="actor-jaw"><span className="part mouth" /></span>
              <span className="part muzzle" />
              {state === "sad" && <SadFace socket={socket} bird={mascot === "parrot"} speaking={animated && talking} />}
              <Wardrobe mascot={mascot} items={items} head socket={socket} />
            </span>
          </span>
        </span>
      </span>
    </span>
  </span>;
}

export function StudioCharacter({ mascot, pose, talking, fallback, items, animated: studio }: Props) {
  const [atlas, setAtlas] = useState<"loading" | "ready" | "failed">("loading");
  const [brokenStill, setBrokenStill] = useState("");
  // Speech runs over the current gesture. Starting or stopping a clip must
  // neither interrupt the reaction to an answer nor replay the greeting.
  const state = pose === "jump" || pose === "celebrate" ? "joy"
    : pose === "sad" ? "sad"
    : pose === "wave" || pose === "point" || pose === "run" ? "wave"
    : pose === "listen" || pose === "think" ? "listen" : "idle";
  const src = `/mascots/${mascot === "parrot" ? "yappo" : mascot}-joints.webp`;
  // A static sad pose uses the same joints without transitions or loops.
  // If the atlas fails the poster and any clothing tilt together instead.
  const useParts = (studio || state === "sad") && atlas !== "failed";
  const poster = state === "sad" || state === "joy" || (state === "wave" && !useParts) ? state : "idle";
  // Keep the poster on screen until the first frame can actually be painted.
  async function showParts(image: HTMLImageElement) {
    try {
      await image.decode?.();
      if (image.isConnected) setAtlas("ready");
    } catch {
      if (image.isConnected) setAtlas("failed");
    }
  }
  return <>
    {useParts && <img className="actor-preload" alt="" src={src} decoding="async"
      onLoad={event => void showParts(event.currentTarget)} onError={() => setAtlas("failed")} />}
    {useParts && atlas === "ready" ? <Puppet mascot={mascot} items={items} state={state} talking={talking} src={src} animated={studio}/>
      : brokenStill === poster ? fallback
      : <Poster mascot={mascot} items={items} state={poster} onError={() => setBrokenStill(poster)} />}
  </>;
}
