import { showNotice } from "../api";
import { phraseHit, normalizePhrase } from "./phrase";
import { sfx } from "./sound";

export { phraseHit, normalizePhrase };

const VOICE_LANG: Record<string, string> = {
  en: "en-US",
  fr: "fr-FR",
  es: "es-ES",
  de: "de-DE",
  zh: "zh-CN",
  ru: "ru-RU",
};

function languageTag(lang: string): string {
  const raw = (lang || "en").trim().toLowerCase().replace("_", "-");
  const prefix = raw.split("-")[0] === "cmn" ? "zh" : raw.split("-")[0];
  return VOICE_LANG[prefix] || raw;
}

function speechUrl(text: string, lang: string, attempt = 0): string {
  const base = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
  const query = new URLSearchParams({ text, lang: languageTag(lang) });
  if (attempt) query.set("try", String(attempt));
  return `${base}/api/tts?${query.toString()}`;
}

let player: HTMLAudioElement | null = null;
let primed = false;

function sharedPlayer(): HTMLAudioElement {
  if (!player) {
    player = new Audio();
    player.setAttribute("playsinline", "true");
    player.preload = "auto";
  }
  return player;
}

/** iOS Telegram only allows audio after a tap. Reuse one element after that tap. */
export function primeLessonAudio() {
  if (primed) return;
  primed = true;
  const audio = sharedPlayer();
  const silent = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";
  const previous = audio.src;
  audio.src = silent;
  void audio.play().then(() => {
    audio.pause();
    if (previous) audio.src = previous;
  }).catch(() => undefined);
}

let sharedCtx: AudioContext | null = null;

function sharedAudio(): AudioContext | null {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  if (!sharedCtx || sharedCtx.state === "closed") sharedCtx = new Ctx();
  return sharedCtx;
}

/** iOS Telegram unlocks sound only inside a tap. Keep one context and resume it there. */
export function resumeSharedAudio() {
  const ctx = sharedAudio();
  if (!ctx) return;
  if (ctx.state === "suspended") void ctx.resume();
  try {
    const buffer = ctx.createBuffer(1, 1, 22050);
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(ctx.destination);
    source.start(0);
  } catch {
    /* already running */
  }
}

type Meter = { release: () => void; level: () => number; trusted: () => boolean };

const NO_METER: Meter = { release: () => undefined, level: () => 0, trusted: () => false };

/** Keeps the mic stream alive on iOS and measures how loud the learner is (0 to 1). */
function holdMic(stream: MediaStream): Meter {
  const ctx = sharedAudio();
  if (!ctx) return NO_METER;
  try {
    const source = ctx.createMediaStreamSource(stream);
    const gain = ctx.createGain();
    gain.gain.value = 0;
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    const samples = new Uint8Array(analyser.fftSize);
    source.connect(gain);
    source.connect(analyser);
    gain.connect(ctx.destination);
    return {
      release: () => {
        try { source.disconnect(); } catch { /* already disconnected */ }
        try { gain.disconnect(); } catch { /* already disconnected */ }
      },
      level: () => {
        analyser.getByteTimeDomainData(samples);
        let peak = 0;
        for (const value of samples) peak = Math.max(peak, Math.abs(value - 128));
        return peak / 128;
      },
      // A suspended context reads as silence, so then the meter must not decide anything.
      trusted: () => ctx.state === "running",
    };
  } catch {
    return NO_METER;
  }
}

function openMic(): Promise<MediaStream> {
  const audio: MediaTrackConstraints = {
    echoCancellation: true,
    noiseSuppression: true,
    autoGainControl: true,
    channelCount: 1,
  };
  return navigator.mediaDevices.getUserMedia({ audio }).catch((error: unknown) => {
    const name = error instanceof DOMException ? error.name : "";
    if (name === "OverconstrainedError" || name === "ConstraintNotSatisfiedError") {
      return navigator.mediaDevices.getUserMedia({ audio: true });
    }
    throw error;
  });
}

if (typeof window !== "undefined") {
  window.addEventListener("pointerdown", () => {
    primeLessonAudio();
    resumeSharedAudio();
  }, { capture: true });
}

export function stopSpeech() {
  if (player) {
    player.pause();
    player.currentTime = 0;
  }
  window.speechSynthesis?.cancel();
}

export function preloadSpeech(text: string, lang: string) {
  const clean = (text || "").trim();
  if (!clean) return;
  const ahead = new Audio();
  ahead.preload = "auto";
  ahead.src = speechUrl(clean, lang);
}

function voiceFor(lang: string): SpeechSynthesisVoice | null {
  const voices = window.speechSynthesis?.getVoices?.() || [];
  const wanted = languageTag(lang).toLowerCase();
  const prefix = wanted.slice(0, 2);
  const same = voices.filter((voice) => voice.lang.toLowerCase().replace("_", "-").startsWith(prefix));
  if (!same.length) return null;
  return same.find((voice) => voice.lang.toLowerCase().replace("_", "-") === wanted) || same[0];
}

function speakDevice(text: string, lang: string, rate: number): Promise<void> {
  return new Promise((resolve) => {
    if (!("speechSynthesis" in window) || !text) {
      resolve();
      return;
    }
    let settled = false;
    const finish = () => {
      if (settled) return;
      settled = true;
      resolve();
    };
    const speak = () => {
      const voice = voiceFor(lang);
      if (!voice) {
        finish();
        return;
      }
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = voice.lang;
      utterance.voice = voice;
      utterance.rate = rate;
      utterance.onend = finish;
      utterance.onerror = finish;
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utterance);
      window.setTimeout(finish, Math.min(12000, 900 + text.length * 90));
    };
    if (window.speechSynthesis.getVoices().length) {
      speak();
      return;
    }
    const ready = () => {
      window.speechSynthesis.removeEventListener("voiceschanged", ready);
      speak();
    };
    window.speechSynthesis.addEventListener("voiceschanged", ready);
    window.speechSynthesis.getVoices();
    window.setTimeout(speak, 400);
  });
}

class SpeechError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function playOnce(text: string, lang: string, rate: number, attempt: number): Promise<void> {
  const response = await fetch(speechUrl(text, lang, attempt));
  if (!response.ok) {
    let message = "Озвучка недоступна";
    if (response.status === 429) {
      const data = await response.json().catch(() => ({}));
      message = typeof data.detail === "string" ? data.detail : "Озвучку сейчас просят слишком часто. Подожди минуту.";
      showNotice(message);
    }
    throw new SpeechError(response.status, message);
  }
  const blob = await response.blob();
  const audio = sharedPlayer();
  audio.pause();
  const objectUrl = URL.createObjectURL(blob);
  audio.src = objectUrl;
  audio.playbackRate = rate;
  return new Promise((resolve, reject) => {
    const finish = (error?: Error) => {
      URL.revokeObjectURL(objectUrl);
      if (error) reject(error);
      else resolve();
    };
    audio.onended = () => finish();
    audio.onerror = () => finish(new Error("audio"));
    void audio.play().catch((error: Error) => finish(error));
  });
}

async function playNeural(text: string, lang: string, rate: number): Promise<void> {
  try {
    await playOnce(text, lang, rate, 0);
  } catch (error) {
    if (error instanceof SpeechError && error.status === 429) throw error;
    await playOnce(text, lang, rate, 1);
  }
}

export function speakAloud(text: string, lang: string, rate = 1): Promise<void> {
  const clean = (text || "").trim();
  if (!clean) return Promise.resolve();
  const playback = rate > 0 && rate < 1 ? rate : 1;
  return playNeural(clean, lang, playback).catch(() => speakDevice(clean, lang, playback === 1 ? 0.9 : playback));
}

/** A whole sentence fits. The recorder also stops by itself after the learner goes quiet. */
const RECORD_MS = 10000;
/** Peak loudness (0 to 1) that counts as the learner talking, and the level below which nothing was said. */
const SPEECH_LEVEL = 0.06;
const DEAD_LEVEL = 0.02;
const QUIET_AFTER_SPEECH_MS = 1600;
/** Keep recording a moment after the stop tap so the last word is not cut off. */
const STOP_TAIL_MS = 350;

export function inTelegram(): boolean {
  const app = window.Telegram?.WebApp;
  if (!app) return false;
  if ((app.initData || "").trim()) return true;
  const platform = (app.platform || "").toLowerCase();
  return platform !== "" && platform !== "unknown";
}

function prefersAac(): boolean {
  const platform = (window.Telegram?.WebApp?.platform || "").toLowerCase();
  if (platform === "ios") return true;
  if (platform === "android") return false;
  const ua = navigator.userAgent || "";
  if (/android/i.test(ua)) return false;
  const touch = navigator.maxTouchPoints || 0;
  return /iPad|iPhone|iPod/i.test(ua) || ((navigator.platform || "") === "MacIntel" && touch > 1);
}

function pickMime(): string {
  const ios = ["audio/mp4", "audio/aac", "audio/webm;codecs=opus", "audio/webm"];
  const android = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/aac"];
  const types = prefersAac() ? ios : android;
  return types.find((type) => window.MediaRecorder?.isTypeSupported?.(type)) || "";
}

function fileExt(type: string): string {
  if (type.includes("mp4") || type.includes("m4a") || type.includes("aac")) return "m4a";
  if (type.includes("wav")) return "wav";
  return "webm";
}

export function clock(ms: number): string {
  const seconds = Math.min(RECORD_MS / 1000, Math.max(0, Math.floor(ms / 1000)));
  return `0:${String(seconds).padStart(2, "0")}`;
}

type Recorder = { stop: () => void; blob: Promise<Blob> };

function recordClip(onTick: (ms: number) => void): Recorder {
  let halt = false;
  let stopRec = () => {
    halt = true;
  };
  resumeSharedAudio();
  const blob = new Promise<Blob>((resolve, reject) => {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      reject(new Error("В этом окне нет записи с микрофона. Разреши доступ в Telegram или открой Yappo в Chrome."));
      return;
    }
    openMic().then((stream) => {
      const meter = holdMic(stream);
      const stopTracks = () => {
        meter.release();
        stream.getTracks().forEach((track) => track.stop());
      };
      if (halt) {
        stopTracks();
        reject(new Error("abort"));
        return;
      }
      const mime = pickMime();
      let rec: MediaRecorder;
      try {
        rec = new MediaRecorder(stream, mime ? { mimeType: mime, audioBitsPerSecond: 64000 } : { audioBitsPerSecond: 64000 });
      } catch {
        stopTracks();
        reject(new Error("Это окно не умеет записывать звук. Открой Yappo в Chrome."));
        return;
      }
      const chunks: Blob[] = [];
      rec.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data);
      };
      let tick = 0;
      let cap = 0;
      let meterTick = 0;
      let heardVoice = false;
      let loudest = 0;
      let lastVoice = 0;
      let stopping = false;
      const clearTimers = () => {
        window.clearInterval(tick);
        window.clearInterval(meterTick);
        window.clearTimeout(cap);
      };
      const finish = () => {
        clearTimers();
        stopTracks();
      };
      const endRec = (delay: number) => {
        if (stopping) return;
        stopping = true;
        halt = true;
        window.clearInterval(meterTick);
        const stopNow = () => {
          if (rec.state !== "inactive") rec.stop();
          else finish();
        };
        if (delay > 0) window.setTimeout(stopNow, delay);
        else stopNow();
      };
      rec.onerror = () => {
        finish();
        reject(new Error("Запись оборвалась. Попробуй ещё раз."));
      };
      rec.onstop = () => {
        finish();
        const type = rec.mimeType || mime || "audio/webm";
        const out = new Blob(chunks, { type });
        if (out.size < 200) reject(new Error("Запись слишком тихая. Скажи чуть громче и ещё раз."));
        else if (meter.trusted() && !heardVoice && loudest < DEAD_LEVEL) {
          reject(new Error("Не слышу голос. Поднеси телефон ближе и скажи ещё раз."));
        } else resolve(out);
      };
      const started = Date.now();
      onTick(0);
      tick = window.setInterval(() => onTick(Date.now() - started), 200);
      meterTick = window.setInterval(() => {
        if (!meter.trusted()) return;
        const level = meter.level();
        const now = Date.now();
        loudest = Math.max(loudest, level);
        if (level >= SPEECH_LEVEL) {
          heardVoice = true;
          lastVoice = now;
        } else if (heardVoice && now - lastVoice > QUIET_AFTER_SPEECH_MS) {
          endRec(0);
        }
      }, 100);
      cap = window.setTimeout(() => endRec(0), RECORD_MS);
      stopRec = () => endRec(STOP_TAIL_MS);
      try {
        rec.start(250);
      } catch {
        finish();
        reject(new Error("Это окно не умеет записывать звук. Открой Yappo в Chrome."));
      }
    }).catch(() => reject(new Error("Нет доступа к микрофону. Разреши его в Telegram.")));
  });
  return {
    stop: () => stopRec(),
    blob,
  };
}

const UPLOAD_TRY_MS = 40000;
const RETRY_STATUS = new Set([502, 503, 504]);

async function uploadClip(blob: Blob, lang: string): Promise<string> {
  const type = blob.type || "audio/webm";
  const body = new FormData();
  body.append("audio", blob, `phrase.${fileExt(type)}`);
  body.append("lang", languageTag(lang));
  const token = localStorage.getItem("yappo_token");
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const base = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
  let message = "Не получилось распознать фразу. Проверь интернет и скажи ещё раз.";
  // Render may be waking up and the speech service may be busy, so one more try is cheap.
  for (let attempt = 0; attempt < 2; attempt += 1) {
    const control = new AbortController();
    const timer = window.setTimeout(() => control.abort(), UPLOAD_TRY_MS);
    let retry = true;
    try {
      const response = await fetch(`${base}/api/speech`, { method: "POST", headers, body, signal: control.signal });
      const data = await response.json().catch(() => ({}));
      if (response.ok) return String(data.text || "").trim();
      const detail = data?.detail;
      if (typeof detail === "string") message = detail;
      retry = RETRY_STATUS.has(response.status);
    } catch {
      retry = true;
    } finally {
      window.clearTimeout(timer);
    }
    if (!retry) break;
  }
  throw new Error(message);
}

export type Capture = { stop: () => void; result: Promise<string> };

function uploadRecording(lang: string, onTick: (ms: number) => void): Capture {
  const clip = recordClip(onTick);
  return {
    stop: () => clip.stop(),
    result: clip.blob.then((blob) => uploadClip(blob, lang)),
  };
}

/** Telegram records immediately. A normal Chrome tab may use the browser speech engine. */
export function startCapture(lang: string, onTick: (ms: number) => void = () => undefined): Capture {
  const tag = languageTag(lang);
  if (!inTelegram() && (window.SpeechRecognition || window.webkitSpeechRecognition)) {
    let halt = false;
    let stopRec = () => {
      halt = true;
    };
    const result = new Promise<string>((resolve, reject) => {
      const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Recognition) {
        reject(new Error("listen"));
        return;
      }
      const rec = new Recognition();
      rec.lang = tag || "en-GB";
      rec.interimResults = false;
      rec.continuous = false;
      let text = "";
      const started = Date.now();
      onTick(0);
      const tick = window.setInterval(() => onTick(Date.now() - started), 200);
      const timer = window.setTimeout(() => {
        try { rec.stop(); } catch { /* already stopped */ }
      }, RECORD_MS);
      const clear = () => {
        window.clearInterval(tick);
        window.clearTimeout(timer);
      };
      stopRec = () => {
        halt = true;
        clear();
        try { rec.stop(); } catch { /* already stopped */ }
      };
      rec.onresult = (event) => {
        text = event.results?.[0]?.[0]?.transcript || "";
      };
      rec.onerror = () => {
        clear();
        reject(new Error("Не получилось распознать фразу. Скажи ещё раз."));
      };
      rec.onend = () => {
        clear();
        if (halt && !text.trim()) reject(new Error("abort"));
        else resolve(text.trim());
      };
      try {
        rec.start();
      } catch {
        clear();
        reject(new Error("Не получилось включить распознавание. Скажи ещё раз."));
      }
    });
    return { stop: () => stopRec(), result };
  }
  return uploadRecording(tag, onTick);
}

export function capturePhrase(lang: string): Promise<string> {
  const capture = startCapture(lang);
  const timer = window.setTimeout(() => capture.stop(), RECORD_MS);
  return capture.result.finally(() => window.clearTimeout(timer));
}

type Rec = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
};

/** Browser speech engine. Inside Telegram the mic records and uploads instead. */
export function canListen(): boolean {
  return !inTelegram() && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
}

function deliverRecording(
  lang: string,
  onText: (text: string) => void,
  onProblem: (problem: MicProblem) => void,
): { stop: () => void } {
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
    onProblem("unsupported");
    return { stop() {} };
  }
  let settled = false;
  const capture = uploadRecording(languageTag(lang), () => undefined);
  const fail = (problem: MicProblem) => {
    if (settled) return;
    settled = true;
    onProblem(problem);
  };
  capture.result.then((text) => {
    if (settled) return;
    settled = true;
    if (text.trim()) onText(text);
    else onProblem("error");
  }).catch((error: Error) => {
    if (error.message === "abort") {
      settled = true;
      return;
    }
    if (/доступ|разреши/i.test(error.message)) fail("denied");
    else if (/нет записи|не умеет|этом окне/i.test(error.message)) fail("unsupported");
    else fail("error");
  });
  return {
    stop() {
      settled = true;
      capture.stop();
    },
  };
}

declare global {
  interface Window {
    SpeechRecognition?: new () => Rec;
    webkitSpeechRecognition?: new () => Rec;
  }
}

export type MicProblem = "denied" | "unsupported" | "error";

export function openInBrowser() {
  const url = window.location.href;
  const opener = window.Telegram?.WebApp?.openLink;
  if (opener) opener(url);
  else window.open(url, "_blank", "noopener");
}

export async function beginSpeech(
  lang: string,
  onText: (text: string) => void,
  onProblem: (problem: MicProblem) => void,
): Promise<{ stop: () => void }> {
  resumeSharedAudio();
  const Ctor = !inTelegram() ? (window.SpeechRecognition || window.webkitSpeechRecognition) : undefined;
  if (!Ctor) return deliverRecording(lang, onText, onProblem);
  if (!navigator.mediaDevices?.getUserMedia) {
    onProblem("unsupported");
    return { stop() {} };
  }
  let stream: MediaStream;
  try {
    stream = await openMic();
  } catch {
    onProblem("denied");
    return { stop() {} };
  }
  const rec = new Ctor();
  rec.lang = lang || "en-GB";
  rec.interimResults = false;
  rec.continuous = false;
  let heard = false;
  let closed = false;
  const finish = () => {
    if (closed) return;
    closed = true;
    stream.getTracks().forEach((track) => track.stop());
  };
  rec.onresult = (event) => {
    const text = event.results?.[0]?.[0]?.transcript || "";
    if (text) {
      heard = true;
      onText(text);
    }
  };
  const report = (problem: MicProblem) => {
    if (heard || closed) return;
    finish();
    onProblem(problem);
  };
  rec.onerror = () => report("error");
  rec.onend = () => {
    if (!heard) report("error");
    else finish();
  };
  try {
    rec.start();
  } catch {
    finish();
    onProblem("error");
    return { stop() {} };
  }
  return {
    stop() {
      try { rec.stop(); } catch { /* already stopped */ }
      finish();
    },
  };
}

export function listenOnce(lang: string, onText: (text: string) => void, onEnd: () => void) {
  resumeSharedAudio();
  const Ctor = !inTelegram() ? (window.SpeechRecognition || window.webkitSpeechRecognition) : undefined;
  if (!Ctor) {
    const capture = startCapture(lang);
    capture.result.then((text) => {
      if (text.trim()) onText(text);
    }).catch(() => undefined).finally(onEnd);
    return { stop: () => capture.stop() };
  }
  const rec = new Ctor();
  rec.lang = lang || "en-GB";
  rec.interimResults = false;
  rec.continuous = false;
  rec.onresult = (event) => {
    const text = event.results?.[0]?.[0]?.transcript || "";
    if (text) onText(text);
  };
  rec.onerror = () => onEnd();
  rec.onend = () => onEnd();
  rec.start();
  return { stop: () => rec.stop() };
}

export function chime(kind: "ok" | "bad" | "win" | "level") {
  sfx(kind);
}

declare global {
  interface Window {
    webkitAudioContext?: typeof AudioContext;
  }
}
