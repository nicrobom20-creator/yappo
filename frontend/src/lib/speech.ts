import { callAudio, splitTurn, turnType, type ReplyAudio } from "./callAudio";
import { englishVoice, speaker, speechPace } from "./presentation";
import { callVoiceActivity, voiceActivity } from "./voiceActivity";
import { lessonVoice } from "./lessonVoice";
import { ApiError, showNotice } from "../api";
import type { ChatResult } from "../types";
import { phraseHit, normalizePhrase } from "./phrase";
import { holdMusic } from "./music";
import { sfx } from "./sound";

export { phraseHit, normalizePhrase };

const VOICE_LANG: Record<string, string> = {
  en: "en-US",
  fr: "fr-FR",
  es: "es-ES",
  de: "de-DE",
  zh: "zh-CN",
  it: "it-IT",
  ru: "ru-RU",
};

function languageTag(lang: string): string {
  const raw = (lang || "en").trim().toLowerCase().replace("_", "-");
  const prefix = raw.split("-")[0] === "cmn" ? "zh" : raw.split("-")[0];
  return VOICE_LANG[prefix] || raw;
}

// Output voice is a device preference. Do not change the recognition language.
function voiceTag(lang: string) {
  return languageTag(lang) === "en-US" ? englishVoice.get() : languageTag(lang);
}

function speakerProfile() {
  return speaker.get() === "male" ? "male" : "female";
}

function speechUrl(text: string, lang: string): string {
  const base = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
  const query = new URLSearchParams({ text, lang: voiceTag(lang), voice: speakerProfile(), v: "2" });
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
  // An autoplayed greeting may already own the element on first touch.
  // Replacing its source now would suppress the greeting's ended event.
  if (audio.onplaying || !audio.paused) return;
  const silent = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";
  audio.src = silent;
  void audio.play().then(() => {
    if (audio.src !== silent) return;
    audio.pause();
  }).catch(() => undefined);
}

let sharedCtx: AudioContext | null = null;

export function sharedAudio(): AudioContext | null {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  // iOS can run out of Web Audio contexts. MediaRecorder still works then.
  if (!sharedCtx || sharedCtx.state === "closed") {
    try { sharedCtx = new Ctx(); } catch { return null; }
  }
  return sharedCtx;
}

/** iOS Telegram unlocks sound only inside a tap. Keep one context and resume it there. */
export function resumeSharedAudio() {
  const ctx = sharedAudio();
  if (!ctx) return;
  try {
    // WebKit can also return "interrupted" after leaving Telegram or a call.
    if (ctx.state !== "running") void ctx.resume().catch(() => undefined);
    const buffer = ctx.createBuffer(1, 1, 22050);
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(ctx.destination);
    source.start(0);
  } catch {
    /* already running */
  }
}

/** Two short, quiet partials. Reuse the unlocked context, never delay the first word. */
export function doorbell() {
  const ctx = sharedAudio();
  if (!ctx || ctx.state !== "running") return;
  const now = ctx.currentTime;
  for (const [frequency, level] of [[1175, .024], [1747, .011]]) {
    const tone = ctx.createOscillator();
    const volume = ctx.createGain();
    tone.frequency.value = frequency;
    volume.gain.setValueAtTime(0, now);
    volume.gain.linearRampToValueAtTime(level, now + .007);
    volume.gain.exponentialRampToValueAtTime(.0001, now + .36);
    tone.connect(volume).connect(ctx.destination);
    tone.start(now);
    tone.stop(now + .37);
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
    analyser.fftSize = 2048;
    const samples = new Float32Array(analyser.fftSize);
    source.connect(gain);
    source.connect(analyser);
    gain.connect(ctx.destination);
    return {
      release: () => {
        try { source.disconnect(); } catch { /* already disconnected */ }
        try { gain.disconnect(); } catch { /* already disconnected */ }
      },
      level: () => {
        analyser.getFloatTimeDomainData(samples);
        let energy = 0;
        for (const value of samples) energy += value * value;
        return Math.sqrt(energy / samples.length);
      },
      // A suspended context reads as silence, so then the meter must not decide anything.
      trusted: () => ctx.state === "running",
    };
  } catch {
    return NO_METER;
  }
}

function openMic(cancelled: () => boolean): Promise<MediaStream> {
  const audio: MediaTrackConstraints = {
    echoCancellation: true,
    noiseSuppression: true,
    autoGainControl: true,
    channelCount: 1,
  };
  return navigator.mediaDevices.getUserMedia({ audio }).catch((error: unknown) => {
    const name = error instanceof DOMException ? error.name : "";
    if (!cancelled() && (name === "OverconstrainedError" || name === "ConstraintNotSatisfiedError")) {
      return navigator.mediaDevices.getUserMedia({ audio: true });
    }
    throw error;
  });
}

export function voiceInactive() {
  const app = window.Telegram?.WebApp;
  return document.hidden || Boolean(app && "isActive" in app && app.isActive === false);
}

// Minimizing the Telegram Mini App can leave document.visibilityState === "visible".
export function onVoiceInterruption(cancel: () => void) {
  const app = window.Telegram?.WebApp;
  const hide = () => { if (document.hidden) cancel(); };
  document.addEventListener("visibilitychange", hide);
  window.addEventListener("pagehide", cancel);
  app?.onEvent?.("deactivated", cancel);
  return () => {
    document.removeEventListener("visibilitychange", hide);
    window.removeEventListener("pagehide", cancel);
    app?.offEvent?.("deactivated", cancel);
  };
}

if (typeof window !== "undefined") {
  window.addEventListener("pointerdown", () => {
    primeLessonAudio();
    resumeSharedAudio();
  }, { capture: true });
}

let speechSession: AbortController | undefined;

export function stopSpeech() {
  speechSession?.abort();
  speechSession = undefined;
  lessonVoice();
  if (player) {
    player.pause();
    player.currentTime = 0;
  }
  window.speechSynthesis?.cancel();
}

// Keep at most four short, authored exercises in memory until the lesson
// closes. No recordings, replies from the call, or free-form text enter this map.
const clips = new Map<string, Blob>();
let upcoming: { url: string; abort: AbortController; load: Promise<Blob | null> } | undefined;

function remember(url: string, audio: Blob) {
  if (audio.size > 0 && audio.size <= 512 * 1024 && audio.type.startsWith("audio/")) {
    if (clips.size >= 4) clips.delete(clips.keys().next().value!);
    clips.set(url, audio);
  }
  return audio;
}

export function forgetLessonAudio() {
  upcoming?.abort.abort();
  upcoming = undefined;
  clips.clear();
}

export function preloadSpeech(text: string, lang: string) {
  const clean = text.trim();
  if (!clean) return;
  const url = speechUrl(clean, lang);
  if (clips.has(url) || upcoming?.url === url) return;
  upcoming?.abort.abort();
  const abort = new AbortController();
  const timer = window.setTimeout(() => abort.abort(), 6500);
  const load = fetch(url, { signal: abort.signal }).then(async response => {
    if (!response.ok) return null;
    const audio = await response.blob();
    return abort.signal.aborted ? null : remember(url,audio);
  }).catch(() => null).finally(() => {
    clearTimeout(timer);
    if (upcoming?.abort === abort) upcoming = undefined;
  });
  upcoming = { url, abort, load };
}

function enhanced(voice: SpeechSynthesisVoice | null) {
  return !!voice && /premium|natural|enhanced|neural|улучшенн/i.test(voice.name);
}

function voiceFor(lang: string, localOnly = false): SpeechSynthesisVoice | null {
  const voices = window.speechSynthesis?.getVoices?.() || [];
  const wanted = voiceTag(lang).toLowerCase();
  const prefix = wanted.slice(0, 2);
  const same = voices.filter((voice) => (!localOnly || voice.localService) && voice.lang.toLowerCase().replace("_", "-").startsWith(prefix));
  if (!same.length) return null;
  function quality(voice: SpeechSynthesisVoice) {
    const exact = voice.lang.toLowerCase().replace("_", "-") === wanted;
    return (exact ? 10 : 0) + (enhanced(voice) ? 15 : 0)
      + (voice.localService ? 2 : 0) + (voice.default ? 1 : 0);
  }
  return same.sort((a,b) => quality(b) - quality(a))[0];
}

async function speakDevice(text: string, lang: string, rate: number, signal: AbortSignal, playing?: () => void, localOnly = false) {
  const synth = window.speechSynthesis;
  if (!synth?.getVoices || !window.SpeechSynthesisUtterance || signal.aborted) return;
  if (!synth.getVoices().length) {
    await new Promise<void>((resolve) => {
      const ready = () => {
        clearTimeout(timer);
        synth.removeEventListener?.("voiceschanged", ready);
        signal.removeEventListener("abort", ready);
        resolve();
      };
      const timer = window.setTimeout(ready, 400);
      synth.addEventListener?.("voiceschanged", ready);
      signal.addEventListener("abort", ready);
    });
  }
  const voice = voiceFor(lang, localOnly);
  if (!voice || signal.aborted) return;
  await new Promise<void>((resolve) => {
    const finish = () => {
      utterance.onstart = utterance.onend = utterance.onerror = null;
      clearTimeout(timer);
      signal.removeEventListener("abort", finish);
      resolve();
    };
    const timer = window.setTimeout(() => { finish(); synth.cancel(); }, Math.min(20000, 2400 + text.length * 115));
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = voice.lang;
    utterance.voice = voice;
    utterance.rate = rate;
    utterance.onstart = () => { if (!signal.aborted) playing?.(); };
    utterance.onend = finish;
    utterance.onerror = finish;
    signal.addEventListener("abort", finish);
    synth.speak(utterance);
  });
}

async function downloadVoice(url: string, signal: AbortSignal, exercise: boolean): Promise<Blob> {
  const hit = exercise && clips.get(url);
  if (hit) return hit;
  if (exercise && upcoming?.url === url) {
    const pending = upcoming;
    // Playback owns this download now. Preloading the following step must
    // not abort a clip the learner is already waiting to hear.
    upcoming = undefined;
    const cancel = () => pending.abort.abort();
    signal.addEventListener("abort", cancel);
    try {
      const loaded = await pending.load;
      if (!loaded || signal.aborted) throw new Error("audio");
      return loaded;
    } finally { signal.removeEventListener("abort", cancel); }
  }
  const response = await fetch(url, { signal });
  if (!response.ok) {
    let message = "Озвучка недоступна";
    if (response.status === 429) {
      const data = await response.json().catch(() => ({}));
      message = typeof data.detail === "string" ? data.detail : "Озвучку сейчас просят слишком часто. Подожди минуту.";
      showNotice(message);
    }
    throw new Error(message);
  }
  const blob = await response.blob();
  return exercise && !signal.aborted ? remember(url,blob) : blob;
}

async function playOnce(text: string, lang: string, rate: number, signal: AbortSignal,
                        mode: VoiceMode, playing?: () => void, reply?: ReplyAudio): Promise<void> {
  const exercise = mode === "exercise";
  // Keep conversational text out of URLs, HTTP caches and the exercise cache.
  const personal = mode === "call" || mode === "chat" || mode === "preview";
  const url = personal ? "" : speechUrl(text,lang);
  const clip = personal ? await callAudio(text, voiceTag(lang), speakerProfile(), signal, reply)
    : { media: await downloadVoice(url, signal, exercise), close: undefined };
  if (signal.aborted) { clip.close?.(); return; }
  const audio = sharedPlayer();
  audio.pause();
  audio.disableRemotePlayback = "managed" in clip && !!clip.managed;
  const objectUrl = URL.createObjectURL(clip.media);
  audio.src = objectUrl;
  audio.preservesPitch = true;
  audio.playbackRate = rate;
  return new Promise((resolve, reject) => {
    let done = false;
    const abort = () => { audio.pause(); finish(); };
    const finish = (error?: Error) => {
      if (done) return;
      done = true;
      signal.removeEventListener("abort", abort);
      audio.onplaying = audio.onended = audio.onerror = null;
      URL.revokeObjectURL(objectUrl);
      clip.close?.();
      if (error && exercise) clips.delete(url);
      if (error) reject(error);
      else resolve();
    };
    signal.addEventListener("abort", abort);
    audio.onplaying = () => {
      // WebKit can reset playbackRate when loading the blob.
      if (audio.playbackRate !== rate) audio.playbackRate = rate;
      playing?.();
    };
    audio.onended = () => finish();
    audio.onerror = () => finish(new Error("audio"));
    void audio.play().catch((error: Error) => finish(error));
  });
}

// The server handles retries. Bound time to first sound, never the length of a word.
async function playVoice(text: string, lang: string, rate: number, signal: AbortSignal, mode: VoiceMode,
                         playing: (device: boolean) => void, reply?: ReplyAudio) {
  const call = mode === "call" || mode === "chat" || mode === "preview";
  const network = new AbortController();
  const cancel = () => { network.abort(); reply?.cancel(); };
  let started = false;
  const synth = window.speechSynthesis;
  // Auto favours a quick reply. Explicit voice choices get a little longer
  // before the installed device voice takes over.
  const selected = speaker.get() !== "auto";
  const requestedAt = performance.now();
  const localWait = (voice: SpeechSynthesisVoice) => selected ? 2000 : !call ? 1250 : enhanced(voice) ? 450 : 850;
  let local = voiceFor(lang, true);
  let timer = window.setTimeout(cancel, local ? localWait(local) : 6500);
  // Several WebViews populate getVoices() asynchronously on the first utterance.
  // Honour the same first-sound deadline even if a local voice arrives late.
  const voicesChanged = () => {
    if (local || started || network.signal.aborted) return;
    local = voiceFor(lang, true);
    if (!local) return;
    clearTimeout(timer);
    timer = window.setTimeout(cancel, Math.max(0, requestedAt + localWait(local) - performance.now()));
  };
  if (!local) synth?.addEventListener?.("voiceschanged", voicesChanged);
  signal.addEventListener("abort", cancel);
  try {
    await playOnce(text, lang, rate, network.signal, mode, () => {
      if (network.signal.aborted) return;
      clearTimeout(timer);
      started = true;
      playing(false);
    }, reply);
  } catch {
    // A failed download can still be spoken by an installed voice.
  } finally {
    clearTimeout(timer);
    synth?.removeEventListener?.("voiceschanged", voicesChanged);
    signal.removeEventListener("abort", cancel);
  }
  // A sample must never pass a system fallback off as the selected voice.
  if (!signal.aborted && !started && !(mode === "preview" && selected)) {
    await speakDevice(text, lang, call ? rate : rate * .95, signal, () => playing(true), call || !!local);
  }
}

type VoiceMode = "call" | "chat" | "lesson" | "exercise" | "preview";
export async function speakAloud(text: string, lang: string, rate = 1, playing?: (device: boolean) => void,
                                mode: VoiceMode = "lesson", reply?: ReplyAudio): Promise<"spoken" | "cancelled" | "unavailable"> {
  const clean = (text || "").trim();
  if (!clean) return "unavailable";
  stopSpeech();
  if (voiceInactive()) return "cancelled";
  const controller = new AbortController();
  speechSession = controller;
  const unwatch = onVoiceInterruption(() => {
    if (speechSession === controller) stopSpeech();
  });
  const releaseMusic = holdMusic("speech");
  let played = false;
  const playback = rate > 0 && rate < 1 ? rate : Number(speechPace.get());
  const timer = window.setTimeout(() => {
    if (speechSession === controller) stopSpeech();
  }, mode === "call" || mode === "chat" ? 30000 : 15000);
  try {
    await playVoice(clean, lang, playback, controller.signal, mode, device => {
      if (speechSession !== controller || controller.signal.aborted) return;
      played = true;
      if (mode !== "call" && mode !== "preview") lessonVoice(controller.signal);
      playing?.(device);
    }, reply);
  } catch {
    // The written line remains usable in WebViews with partial Web Speech support.
  } finally {
    unwatch();
    releaseMusic();
    clearTimeout(timer);
    if (speechSession === controller) {
      speechSession = undefined;
      lessonVoice();
    }
  }
  return controller.signal.aborted ? "cancelled" : played ? "spoken" : "unavailable";
}

/** A whole sentence fits. The recorder also stops by itself after the learner goes quiet. */
const RECORD_MS = 10000;
// Allow the encoder to capture the end of the last syllable after a stop tap.
const STOP_TAIL_MS = 90;
const SILENT_RMS = .0005;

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

export type Capture<T = string> = { cancel: () => void; stop: () => void; result: Promise<T> };
export type TurnContext = { scene: string; history: { role: "user" | "assistant"; text: string }[] };
export type VoiceReply = Pick<ChatResult, "reply" | "correction" | "hint_ru" | "source">
  & { translation?: string; study?: { front: string; back: string }; call_seconds: number; call_limit: number | null };
export type RecordingResult = { text: string; turn?: VoiceReply; error?: ApiError; audio?: ReplyAudio };
type Tick = (ms: number, level?: number) => void;

export function micError(error: unknown) {
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotReadableError" || name === "AbortError") return "Микрофон занят. Закрой другие звонки и попробуй снова.";
  if (name === "NotFoundError") return "Микрофон не найден. Проверь подключение.";
  return "Нет доступа к микрофону. Проверь разрешения Telegram и браузера.";
}

// One permission prompt per explicitly started hands-free conversation.
// The recorder exists only during a learner's turn. Between turns the
// track stays disabled, so the speaker cannot feed the next transcription.
export class CallMic {
  private stream?: MediaStream;
  private closed = false;
  async open(cancelled: () => boolean) {
    if (this.closed || cancelled()) throw new Error("abort");
    const stream = this.stream ?? await openMic(cancelled);
    if (this.closed || cancelled() || !stream.getAudioTracks().some(t => t.readyState === "live")) {
      stream.getTracks().forEach(t => t.stop());
      throw new DOMException("Microphone unavailable", "NotReadableError");
    }
    this.stream = stream;
    stream.getAudioTracks().forEach(t => { t.enabled = true; });
    return stream;
  }
  close() {
    this.closed = true;
    this.stream?.getTracks().forEach(t => t.stop());
    this.stream = undefined;
  }
}

function recordClip(onTick: Tick, processing: () => void, signal: AbortSignal, call: boolean,
                    limitMs = RECORD_MS, callMic?: CallMic) {
  let stop = () => {};
  const blob = new Promise<Blob>((resolve, reject) => {
    if (signal.aborted || voiceInactive()) return reject(new Error("abort"));
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      reject(new Error("В этом окне нет записи с микрофона. Открой Yappo в браузере или ответь текстом."));
      return;
    }
    let stream: MediaStream | undefined;
    let meter = NO_METER;
    let rec: MediaRecorder | undefined;
    let tick = 0, tail = 0, timeout = 0;
    let done = false, stopping = false, submitted = false;
    const finish = (value: Blob | string) => {
      if (done) return;
      done = true;
      clearTimeout(timeout);
      clearTimeout(tail);
      clearInterval(tick);
      signal.removeEventListener("abort", cancel);
      if (rec) {
        rec.ondataavailable = rec.onstop = rec.onerror = null;
        try { if (rec.state !== "inactive") rec.stop(); } catch { /* release tracks below */ }
      }
      meter.release();
      stream?.getTracks().forEach(track => {
        track.removeEventListener("ended", lost);
        if (callMic && typeof value !== "string") track.enabled = false;
        else track.stop();
      });
      if (typeof value === "string") reject(new Error(value));
      else resolve(value);
    };
    const cancel = () => finish("abort");
    const lost = () => finish("Запись оборвалась. Попробуй ещё раз.");
    signal.addEventListener("abort", cancel);
    stop = cancel;
    timeout = window.setTimeout(() => finish("Не удалось включить микрофон. Проверь разрешения."), 15000);
    const cancelled = () => done || voiceInactive();
    const pending = callMic ? callMic.open(cancelled) : openMic(cancelled);
    pending.then(input => {
      if (done) {
        input.getTracks().forEach(track => track.stop());
        return;
      }
      stream = input;
      clearTimeout(timeout);
      if (voiceInactive()) return cancel();
      input.getAudioTracks().forEach(t => t.addEventListener("ended", lost, { once: true }));
      const mime = pickMime();
      const chunks: Blob[] = [];
      const finishedPhrase = call ? callVoiceActivity() : voiceActivity(950, 750);
      let loudest = 0, samples = 0;
      const started = performance.now();
      let quietSince: number | undefined;
      const end = (delay: number) => {
        if (stopping || done) return;
        stopping = true;
        clearInterval(tick);
        clearTimeout(timeout);
        timeout = window.setTimeout(lost, 3000);
        tail = window.setTimeout(() => {
          if (done) return;
          try { rec?.stop(); processing(); } catch { lost(); }
        }, delay);
      };
      try {
        meter = holdMic(input);
        const audioBitsPerSecond = mime.includes("opus") ? 32000 : 64000;
        try {
          rec = new MediaRecorder(input, { ...(mime && { mimeType: mime }), audioBitsPerSecond });
        } catch {
          // Some Telegram WebViews advertise codecs but reject the bitrate option.
          rec = new MediaRecorder(input);
        }
        rec.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
        rec.onerror = lost;
        rec.onstop = () => {
          if (!stopping) return lost();
          const out = new Blob(chunks, { type: rec?.mimeType || chunks[0]?.type || mime || "audio/webm" });
          if (callMic && !submitted && (!meter.trusted() || !finishedPhrase.heardSpeech())) {
            finish("Не слышу фразу. Микрофон выключен. Можно ответить по кнопке.");
          }
          else if (out.size < 200) finish("Запись слишком короткая. Скажи ещё раз.");
          else if (meter.trusted() && samples >= 6 && loudest < SILENT_RMS) finish("Не слышу голос. Поднеси телефон ближе и скажи ещё раз.");
          else finish(out);
        };
        try { rec.start(250); }
        catch {
          if (rec.state !== "inactive") throw new Error("recording");
          rec.start();
        }
      } catch {
        finish("Не удалось начать запись. Попробуй ответить текстом.");
        return;
      }
      stop = () => {
        if (stopping || done) return;
        submitted = true;
        const elapsed = performance.now() - started;
        const hasTail = quietSince !== undefined && elapsed - quietSince >= STOP_TAIL_MS;
        end(hasTail ? 0 : Math.max(0, Math.min(STOP_TAIL_MS, limitMs - elapsed)));
      };
      onTick(0);
      tick = window.setInterval(() => {
        const elapsed = performance.now() - started;
        const level = meter.trusted() ? meter.level() : undefined;
        // A soft final consonant can be below .002. Only skip the encoder
        // tail on a manual stop when the signal is effectively silent.
        if (level !== undefined && level < SILENT_RMS) quietSince ??= elapsed;
        else quietSince = undefined;
        if (level !== undefined) {
          samples++;
          loudest = Math.max(loudest, level);
        }
        onTick(elapsed, level === undefined ? undefined : Math.min(1, Math.sqrt(level * 8)));
        if (finishedPhrase(elapsed, level)) end(0);
      }, 50);
      timeout = window.setTimeout(() => end(0), limitMs);
    }).catch(error => finish(micError(error)));
  });
  return { stop: () => stop(), blob };
}

// Local loopback only. No recognition engine, network request, or storage.
export function testMicrophone(tick: Tick): Capture<Blob> {
  stopSpeech();
  resumeSharedAudio();
  const controller = new AbortController();
  const releaseMusic = holdMusic();
  const clip = recordClip(tick, () => {}, controller.signal, false, 5000);
  const cancel = () => controller.abort();
  const unwatch = onVoiceInterruption(cancel);
  const result = clip.blob.catch(error => {
    if (error.message === "abort") throw new Error("Запись отменена.");
    throw error;
  }).finally(() => { unwatch(); releaseMusic(); });
  return { stop: clip.stop, cancel, result };
}

export async function uploadClip(blob: Blob, lang: string, controller: AbortController, turn?: TurnContext): Promise<RecordingResult> {
  const { signal } = controller;
  if (signal.aborted || voiceInactive()) throw new Error("abort");
  const body = new FormData();
  body.append("audio", blob, "phrase." + fileExt(blob.type));
  body.append("lang", languageTag(lang));
  if (turn) {
    body.append("mode", "call");
    body.append("turn", JSON.stringify({
      scene: turn.scene,
      history: turn.history.slice(-6).map(({ role, text }) => ({ role, text: text.slice(0, 240) })),
    }));
  }
  const token = localStorage.getItem("yappo_token");
  const headers = new Headers();
  if (token) headers.set("Authorization", "Bearer " + token);
  if (turn && typeof ReadableStream !== "undefined" && typeof TextDecoder !== "undefined" && "body" in Response.prototype) {
    headers.set("Accept", turnType + ", application/json");
    body.append("reply_voice", speakerProfile());
    body.append("reply_accent", englishVoice.get());
  }
  const base = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
  let expired = false;
  const timer = window.setTimeout(() => { expired = true; controller.abort(); }, turn ? 13500 : 15000);
  try {
    // The backend owns provider retries. Never replay a voice upload automatically.
    const response = await fetch(base + "/api/speech", { method: "POST", headers, body, signal });
    const streamed = turn && response.ok && response.body && response.headers.get("content-type")?.startsWith(turnType)
      ? await splitTurn(response, () => controller.abort()) : undefined;
    const data = streamed ? streamed.data : await response.json().catch(() => ({}));
    if (signal.aborted) throw new Error("abort");
    if (typeof data.text === "string") {
      const text = data.text.trim();
      if (!response.ok) return { text, error: new ApiError(response.status, data.detail) };
      if (turn && "turn" in data) {
        const reply = data.turn;
        if (!reply || typeof reply.reply !== "string" || !reply.reply.trim() ||
            !Number.isInteger(reply.call_seconds) ||
            !(reply.call_limit === null || Number.isInteger(reply.call_limit))) {
          streamed?.audio.cancel();
          return { text, error: new ApiError(502, "Не удалось получить ответ. Фраза сохранена в поле ввода.") };
        }
        return { text, turn: reply, audio:streamed?.audio };
      }
      return { text };
    }
    throw new Error(typeof data.detail === "string" ? data.detail : "Не удалось распознать фразу. Повтори или ответь текстом.");
  } catch (error) {
    if (expired) throw new Error("Распознавание заняло слишком много времени. Попробуй ответить текстом.");
    if (signal.aborted) throw new Error("abort");
    if (error instanceof TypeError) throw new Error("Связь прервалась. Проверь интернет и повтори фразу.");
    throw error;
  } finally { clearTimeout(timer); }
}

function browserRecognition(Ctor: new () => Rec, tag: string, tick: Tick, processing: () => void, signal: AbortSignal, preview?: (text:string)=>void) {
  let stop = () => {};
  const result = new Promise<string>((resolve, reject) => {
    if (signal.aborted || voiceInactive()) return reject(new Error("abort"));
    const rec = new Ctor();
    rec.lang = tag;
    rec.interimResults = !!preview;
    rec.continuous = false;
    let text = "", interval = 0, timer = 0, stopping = false, done = false;
    const finish = (error?: string) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      clearInterval(interval);
      signal.removeEventListener("abort", cancel);
      rec.onstart = rec.onend = rec.onresult = rec.onerror = null;
      if (error) {
        try { if (rec.abort) rec.abort(); else rec.stop(); } catch { /* already stopped */ }
        reject(new Error(error));
      } else resolve(text.trim());
    };
    const cancel = () => finish("abort");
    signal.addEventListener("abort", cancel);
    stop = () => {
      if (stopping || done) return;
      stopping = true;
      clearInterval(interval);
      clearTimeout(timer);
      processing();
      timer = window.setTimeout(() => finish(text ? undefined : "Нет ответа от микрофона. Попробуй ещё раз."), 5000);
      try { rec.stop(); } catch { cancel(); }
    };
    timer = window.setTimeout(() => finish("Проверь разрешение на микрофон в браузере."), 15000);
    rec.onstart = () => {
      if (stopping || done) return;
      clearTimeout(timer);
      const started = Date.now();
      tick(0);
      interval = window.setInterval(() => tick(Date.now() - started), 200);
      timer = window.setTimeout(stop, RECORD_MS);
    };
    rec.onresult = event => {
      if (done || signal.aborted) return;
      const rows = Array.from(event.results || []);
      const transcript = (row: typeof rows[number]) => row[0]?.transcript || "";
      // Do not upload a hypothesis if recognition stops without a final result.
      text = rows.filter(row => row.isFinal !== false).map(transcript).join(" ").slice(0,400);
      if (preview) preview(rows.map(transcript).join(" ").slice(0,400));
      // In single-utterance mode a final transcript may precede onend by
      // several seconds, or onend may never fire on a mobile browser.
      if (text.trim() && rows.every(row => row.isFinal === true)) {
        finish();
        if (!stopping) {
          try { rec.stop(); } catch { /* already stopped */ }
        }
      }
    };
    rec.onerror = e => finish(e.error === "not-allowed" ? "Разреши доступ к микрофону в браузере." : "Не получилось распознать фразу. Скажи ещё раз.");
    rec.onend = () => finish();
    try { rec.start(); } catch { finish("Не получилось включить распознавание."); }
  });
  return { stop: () => stop(), result };
}

/** A hidden Mini App must never continue capturing or start a pending upload. */
function captureAudio(lang: string, tick: Tick, processing: () => void, turn?: TurnContext,
                      preview?: (text:string)=>void, callMic?: CallMic): Capture<RecordingResult> {
  stopSpeech();
  resumeSharedAudio();
  const controller = new AbortController();
  const cancel = () => controller.abort();
  const Ctor = !callMic && !inTelegram() && (window.SpeechRecognition || window.webkitSpeechRecognition);
  const tag = languageTag(lang);
  const releaseMusic = holdMusic();
  const clip = Ctor ? browserRecognition(Ctor, tag, tick, processing, controller.signal, preview)
    : recordClip(tick, processing, controller.signal, !!turn, RECORD_MS, callMic);
  const unwatch = onVoiceInterruption(cancel);
  const result = "blob" in clip ? clip.blob.then(blob => uploadClip(blob, tag, controller, turn))
    : clip.result.then(text => {
      if (controller.signal.aborted || voiceInactive()) throw new Error("abort");
      return { text };
    });
  return { stop: clip.stop, cancel, result: result.finally(() => {
    releaseMusic();
    unwatch();
  }) };
}

export function startCallCapture(lang: string, turn: TurnContext, tick: Tick, processing: () => void,
                                 preview?: (text:string)=>void, callMic?: CallMic) {
  return captureAudio(lang, tick, processing, turn, preview, callMic);
}

export function startCapture(lang: string, tick: Tick = () => {}, processing: () => void = () => {}): Capture {
  const capture = captureAudio(lang, tick, processing);
  return { ...capture, result: capture.result.then(({ text, error }) => {
    if (error) throw error;
    return text;
  }) };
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
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?:boolean }> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onstart: (() => void) | null;
  abort?: () => void;
  onend: (() => void) | null;
};

/** Browser speech engine. Inside Telegram the mic records and uploads instead. */
export function canListen(): boolean {
  return !inTelegram() && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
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
  const capture = startCapture(lang);
  capture.result.then(text => text ? onText(text) : onProblem("error"), (error: Error) => {
    if (error.message !== "abort") onProblem(/разреш|доступ/i.test(error.message) ? "denied" :
      /нет записи/i.test(error.message) ? "unsupported" : "error");
  });
  return { stop: capture.cancel };
}

export function listenOnce(lang: string, onText: (text: string) => void, onEnd: () => void) {
  const capture = startCapture(lang);
  capture.result.then(text => { if (text) onText(text); }, () => undefined).finally(onEnd);
  return { stop: capture.stop };
}

export function chime(kind: "ok" | "bad" | "win" | "level") {
  sfx(kind);
}

declare global {
  interface Window {
    webkitAudioContext?: typeof AudioContext;
  }
}
