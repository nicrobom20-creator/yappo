import type { MascotId } from "../types";
import { Character } from "./Character";

export function CallFace({ mascot, talking, listening }: {
  mascot: MascotId; talking: boolean; listening: boolean;
}) {
  return (
    <div className={`call-face ${talking ? "is-talking" : listening ? "is-happy" : ""}`} aria-hidden>
      <Character mascot={mascot} pose={listening ? "think" : "idle"} talking={talking} className="call-face-art" />
    </div>
  );
}
