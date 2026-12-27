const KEY = "yappo_muted";

export function isMuted() {
  return localStorage.getItem(KEY) === "1";
}

export function setMuted(muted: boolean) {
  localStorage.setItem(KEY, muted ? "1" : "0");
  window.dispatchEvent(new Event("yappo-sound"));
}

type Cue = "ok" | "bad" | "win" | "level";
// Original short mallet cues. Start in seconds, MIDI pitch, strength, tail.
const cues: Record<Cue, [number, number, number, number][]> = {
  ok: [[0, 72, .068, .18], [.078, 81, .058, .29]],
  bad: [[0, 65, .056, .19], [.105, 62, .047, .23]],
  win: [[0, 53, .048, .64], [0, 69, .06, .35], [.115, 72, .064, .43],
    [.23, 79, .052, .5], [.36, 77, .05, .6]],
  level: [[0, 50, .045, .78], [0, 65, .062, .37], [.1, 69, .06, .45],
    [.24, 76, .048, .43], [.34, 77, .054, .45], [.53, 60, .04, .63],
    [.53, 81, .049, .68], [.54, 72, .044, .68]],
};

let engine: AudioContext | undefined;
let output: GainNode | undefined;
let envelope: GainNode | undefined;
let cleanup = 0;
let inactive = false;
let recording = 0;
let speech = 0;

function dispose() {
  window.clearTimeout(cleanup);
  const old = engine;
  engine = output = envelope = undefined;
  if (old && old.state !== "closed") void old.close().catch(() => {});
}

export function setEffectsActive(active: boolean) {
  inactive = !active;
  if (inactive || isMuted()) dispose();
}

function duck() {
  if (!output || !engine) return;
  output.gain.setTargetAtTime(speech ? .2 : 1, engine.currentTime, .02);
}

// A recording takes exclusive priority. A softly playing answer cue may
// accompany a spoken response, but must never mask the first syllable.
export function holdEffects(mode: "speech" | "capture") {
  if (mode === "capture") {
    recording++;
    // Keep the gesture-unlocked context for the asynchronous recognition
    // result. Retire the entire old output so no note can leak into the mic.
    window.clearTimeout(cleanup);
    output?.disconnect();
    output = envelope = undefined;
    return () => {
      recording--;
      if (!recording && engine) cleanup = window.setTimeout(dispose, 15000);
    };
  }
  speech++;
  duck();
  return () => { speech--; duck(); };
}

// Prime on a gesture so an asynchronous server result can play on iOS too.
export function primeEffects() {
  if (inactive || document.hidden || recording || isMuted()) return;
  const Context = window.AudioContext || window.webkitAudioContext;
  if (!Context) return;
  try {
    if (!engine || engine.state === "closed") {
      engine = new Context();
      output = envelope = undefined;
    }
    if (!output) {
      output = engine.createGain();
      output.gain.value = speech ? .2 : 1;
      output.connect(engine.destination);
    }
    if (engine.state !== "running") void engine.resume().catch(() => {});
    window.clearTimeout(cleanup);
    cleanup = window.setTimeout(dispose, 15000);
    return engine;
  } catch {
    // A WebView may deny audio even after a tap. Answers still work.
    dispose();
  }
}

export function sfx(kind: Cue) {
  const ctx = primeEffects();
  if (!ctx || !output) return;
  try {
    const start = ctx.currentTime;
    // Fade a preceding cue if the learner retries immediately.
    envelope?.gain.setTargetAtTime(0, start, .01);
    const voice = envelope = ctx.createGain();
    voice.connect(output);
    for (const [at, pitch, strength, tail] of cues[kind]) {
      const t = start + at;
      for (const partial of [1, 2.01]) {
        const osc = ctx.createOscillator();
        const amp = ctx.createGain();
        osc.frequency.value = 440 * 2 ** ((pitch - 69) / 12) * partial;
        amp.gain.setValueAtTime(0, t);
        amp.gain.linearRampToValueAtTime(partial === 1 ? strength : strength * .14, t + .008);
        amp.gain.exponentialRampToValueAtTime(.0001, t + (partial === 1 ? tail : tail * .55));
        osc.connect(amp).connect(voice);
        osc.onended = () => { osc.disconnect(); amp.disconnect(); };
        osc.start(t);
        osc.stop(t + tail);
      }
    }
  } catch {
    dispose();
  }
}

declare global {
  interface Window {
    webkitAudioContext?: typeof AudioContext;
  }
}
