const KEY = "yappo_muted";

export function isMuted() {
  return localStorage.getItem(KEY) === "1";
}

export function setMuted(muted: boolean) {
  localStorage.setItem(KEY, muted ? "1" : "0");
  window.dispatchEvent(new Event("yappo-sound"));
}

export function sfx(kind: "ok" | "bad" | "win" | "level") {
  if (isMuted()) return;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return;
  const ctx = new AudioCtx();
  const notes = kind === "level" ? [523, 659, 784, 1046] : kind === "win" ? [523, 659, 784] : kind === "ok" ? [660, 880] : [196, 164];
  notes.forEach((freq, index) => {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = kind === "bad" ? "triangle" : "sine";
    osc.frequency.value = freq;
    gain.gain.value = 0.045;
    osc.connect(gain);
    gain.connect(ctx.destination);
    const start = ctx.currentTime + index * 0.08;
    osc.start(start);
    osc.stop(start + 0.16);
  });
  window.setTimeout(() => void ctx.close(), 900);
}

declare global {
  interface Window {
    webkitAudioContext?: typeof AudioContext;
  }
}
