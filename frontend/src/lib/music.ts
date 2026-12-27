import { holdEffects, isMuted, primeEffects, setEffectsActive } from "./sound";

// The music clock is independent of the microphone analyser and lesson audio.
// Keep an allow-list so a new exercise, payment screen or call starts in silence.
const scenes = new Set(["/", "/profile", "/shop", "/settings", "/quests", "/board",
  "/league", "/friends", "/creator", "/chest", "/pet", "/games", "/postcard"]);
const MUSIC = "yappo_music";
const LEVEL = "yappo_music_level";
const MAP = "/music/night-walk.mp3";
const LESSON = "/music/window-seat.mp3";
let track = "";
let loaded = "";
let practice = false;
let gesture = false;
let active = true;
let inPage = true;
let holds = 0;
let engine: AudioContext | undefined;
let output: GainNode | undefined;
let loading: AbortController | undefined;
let unload = 0;
let retryAfter = 0;

export function musicEnabled() {
  return localStorage.getItem(MUSIC) !== "0";
}

export function musicLevel() {
  const value = Number(localStorage.getItem(LEVEL));
  return value >= 1 && value <= 100 ? value : 35;
}

export function configureMusic(enabled: boolean, level = musicLevel()) {
  localStorage.setItem(MUSIC, enabled ? "1" : "0");
  localStorage.setItem(LEVEL, String(Math.max(1, Math.min(100, Math.round(level)))));
  window.dispatchEvent(new Event("yappo-sound"));
}

function audible() {
  return track && gesture && active && inPage && !document.hidden &&
    holds === 0 && !isMuted() && musicEnabled();
}

function dispose() {
  window.clearTimeout(unload);
  loading?.abort();
  loading = undefined;
  const previous = engine;
  loaded = "";
  engine = output = undefined;
  if (previous && previous.state !== "closed") void previous.close().catch(() => {});
}

async function start(ctx: AudioContext, request: AbortController, url: string) {
  try {
    const response = await fetch(url, { signal: request.signal });
    if (!response.ok) throw new Error("Missing audio");
    const buffer = await ctx.decodeAudioData(await response.arrayBuffer());
    if (engine !== ctx || request.signal.aborted) return;
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.loop = true;
    output = ctx.createGain();
    output.gain.value = 0;
    source.connect(output).connect(ctx.destination);
    source.start();
    loading = undefined;
    sync();
  } catch {
    // Network failures and WebViews with no decoder must leave speech and effects usable.
    if (engine === ctx) {
      dispose();
      retryAfter = Date.now() + 15000;
    }
  }
}

function sync() {
  setEffectsActive(active && inPage && !document.hidden);
  if (track && loaded && loaded !== track) dispose();
  if (!audible()) {
    if (!engine) return;
    if ((loading && !track) || !musicEnabled() || isMuted()) {
      dispose();
      return;
    }
    // Stop immediately, before a mic or a spoken phrase takes the audio session.
    output?.gain.cancelScheduledValues(engine.currentTime);
    output?.gain.setValueAtTime(0, engine.currentTime);
    void engine.suspend().catch(() => {});
    window.clearTimeout(unload);
    unload = window.setTimeout(dispose, 45000);
    return;
  }
  window.clearTimeout(unload);
  if (!engine || engine.state === "closed") {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context || Date.now() < retryAfter) return;
    try {
      engine = new Context({ sampleRate: 32000 });
    } catch {
      return;
    }
    loaded = track;
    loading = new AbortController();
    void start(engine, loading, loaded);
  }
  // Also resume on a tap after an iOS audio interruption. Never await it on the voice path.
  if (engine.state !== "running") void engine.resume().catch(() => {});
  if (output) {
    output.gain.setTargetAtTime(musicLevel() * (track === LESSON ? .0024 : .005), engine.currentTime, .18);
  }
}

export function setMusicScene(path: string) {
  const lesson = path === "/trip" || path.startsWith("/trial/") || path.startsWith("/story/");
  practice = lesson || path === "/daily";
  track = lesson ? LESSON : scenes.has(path) || path.startsWith("/postcard/") ? MAP : "";
  sync();
}

// Each utterance/recording owns its pause, including overlapping aborts.
export function holdMusic(mode: "speech" | "capture" = "capture") {
  const releaseEffects = holdEffects(mode);
  holds++;
  sync();
  let released = false;
  return () => {
    if (released) return;
    released = true;
    releaseEffects();
    holds--;
    if (!holds) sync();
  };
}

export function connectMusic() {
  const webApp = window.Telegram?.WebApp;
  const wake = () => {
    gesture = true;
    if (practice) primeEffects();
    if (!engine || engine.state !== "running") sync();
  };
  const show = () => { inPage = true; sync(); };
  const hide = () => { inPage = false; sync(); };
  const activate = () => { active = true; sync(); };
  const deactivate = () => { active = false; sync(); };
  window.addEventListener("click", wake, true);
  window.addEventListener("keydown", wake, true);
  window.addEventListener("yappo-sound", sync);
  document.addEventListener("visibilitychange", sync);
  window.addEventListener("pageshow", show);
  window.addEventListener("pagehide", hide);
  webApp?.onEvent?.("activated", activate);
  webApp?.onEvent?.("deactivated", deactivate);
  return () => {
    window.removeEventListener("click", wake, true);
    window.removeEventListener("keydown", wake, true);
    window.removeEventListener("yappo-sound", sync);
    document.removeEventListener("visibilitychange", sync);
    window.removeEventListener("pageshow", show);
    window.removeEventListener("pagehide", hide);
    webApp?.offEvent?.("activated", activate);
    webApp?.offEvent?.("deactivated", deactivate);
    setEffectsActive(false);
    dispose();
  };
}
