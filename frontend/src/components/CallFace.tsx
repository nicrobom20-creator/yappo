import type { MascotId } from "../types";
import { Character } from "./Character";

export function CallFace({ mascot, talking, listening, outfits }: {
  outfits?: string[]; mascot: MascotId; talking: boolean; listening: boolean;
}) {
  return (
    <div className={`call-face ${talking ? "is-talking" : listening ? "is-happy" : ""}`} aria-hidden>
      <Character studio outfits={outfits} mascot={mascot} pose={listening ? "listen" : "idle"} talking={talking} className="call-face-art" />
    </div>
  );
}
