import { StudioCharacter } from "./StudioCharacter";
import type { MascotId, Pose } from "../types";
import { useMinimal } from "../lib/presentation";
import { useMotionPreference } from "../lib/motion";
import { Parrot } from "./Parrot";
import "./character.css";
import { Outfit } from "./Outfit";

type Friend = Exclude<MascotId, "parrot">;
const fur = { lumi: "#ffd979", bear: "#be7952", cat: "#a6a2ff", fox: "#ff9153", bunny: "#fff3df" };

function Ear({ id }: { id: Friend }) {
  if (id === "bunny") return <><ellipse cx="92" cy="70" rx="26" ry="66" /><ellipse cx="92" cy="64" rx="12" ry="44" stroke="none" fill="#ffa8aa" /></>;
  if (id === "bear") return <><circle cx="60" cy="93" r="30" /><circle cx="60" cy="93" r="14" fill="#ffb38d" /></>;
  return <><path d="M37 134 Q20 31 42 46 L116 94" /><path fill="#ffa8aa" stroke="none" d="M49 105 L46 68 L78 99Z" /></>;
}

// The same shapes as the WebP illustrations, with joints at the ears, neck and shoulders.
function FriendArt({ id, raised, both, sad, items }: { items: string[]; id: Friend; raised: boolean; both: boolean; sad: boolean }) {
  const sides = [undefined, "translate(280 0) scale(-1 1)"];
  return <svg viewBox="-12 -8 304 306" focusable="false" fill={fur[id]} stroke="#171c40" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round">
    {sides.map((transform, i) => <g key={i} transform={transform}>
      <ellipse cx="99" cy="252" rx="33" ry="17" />
      <g className={both || (i && raised) ? "rig-hand" : ""}>
        <ellipse cx="65" cy={sad ? 214 : 207} rx="19" ry="35" transform={`rotate(${both ? 130 : i && raised ? 105 : sad ? 4 : 28} 65 193)`} />
      </g>
    </g>)}
    <ellipse cx="140" cy="207" rx="62" ry="51" />
    <ellipse cx="140" cy="215" rx="38" ry="35" fill="#fffaf0" stroke="none" />
    {items.length > 0 && <Outfit items={items} bird={false} head={false} />}
    <g className="rig-head">
      {sides.map((transform, i) => <g key={i} transform={transform}><g className="rig-ear"><Ear id={id} /></g></g>)}
      <ellipse cx="140" cy="141" rx="105" ry="72" />
      <ellipse cx="140" cy="170" rx="41" ry="28" fill="#fffaf0" stroke="none" />
      {sides.map((transform, i) => <g key={i} transform={transform}>
        <ellipse cx="68" cy="161" rx="13" ry="8" fill="#ff9195" stroke="none" />
        {sad && <path d="M76 121q14 1 24-10" fill="none" strokeWidth="5" />}
        {both ? <path d="M78 142q14-26 28 0" fill="none" /> : <g className="rig-eye">
          <ellipse cx="92" cy={sad ? 145 : 140} rx="10" ry={sad ? 12 : 15} fill="#171c40" />
          <circle cx="95" cy={sad ? 141 : 136} r="5" stroke="none" fill="white" />
        </g>}
      </g>)}
      <path d="M132 156h16l-8 7Z" fill="#171c40" />
      <ellipse className="rig-mouth" cx="140" cy="180" rx="11" ry="10" fill="#e67683" strokeWidth="4" />
      <path d={sad ? "M126 182q14-10 28 0" : "M119 171q10 14 21-4q11 18 21 4"} fill="none" />
      {items.length > 0 && <Outfit items={items} bird={false} head />}
    </g>
  </svg>;
}

export function Character({ mascot, pose = "idle", studio = false, talking = false, className = "", outfits = [] }: {
  studio?: boolean; outfits?: string[]; mascot: MascotId; pose?: Pose; talking?: boolean; className?: string;
}) {
  const items = outfits.filter(Boolean);
  const { reduced } = useMotionPreference();
  const still = useMinimal() || reduced;
  const both = pose === "jump" || pose === "celebrate";
  const raised = pose === "wave" || pose === "point" || pose === "run";
  const fallback = mascot === "parrot"
      ? <span className={`relative block h-full w-full ${items.length ? "dressed-bird" : ""}`}><Parrot pose={both ? "celebrate" : raised ? "point" : "idle"} className="h-full w-full" />
        {items.length > 0 && <svg viewBox="-16 8 280 282" className="absolute inset-0 h-full w-full">
          <Outfit items={items} bird head={false} /><Outfit items={items} bird head />
        </svg>}</span>
      : <FriendArt items={items} id={mascot} both={both} raised={raised} sad={pose === "sad"} />;
  return <span aria-hidden className={`rig rig-${mascot} rig-${pose} ${still ? "rig-static" : ""} ${talking ? "rig-speaking" : ""} ${className}`}>
    {globalThis.CSS?.supports?.("width", "1cqh")
      ? <StudioCharacter key={mascot} mascot={mascot} pose={pose} talking={talking}
          animated={studio && !still} items={items} fallback={fallback} />
      : fallback}
  </span>;
}
