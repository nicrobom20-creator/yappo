import { callWav, watchCallFrames } from "./callFrames";
import { ContinuousVoice } from "./continuousVoice";
import { holdMusic } from "./music";
import { CallMic, micError, resumeSharedAudio, sharedAudio, uploadClip, voiceInactive,
  type RecordingResult, type TurnContext } from "./speech";

export type ContinuousState = "opening" | "ready" | "speaking" | "waiting" | "queued" | "paused" | "repeat";
type CallOptions = {
  language: string;
  context: () => TurnContext;
  status: (state: ContinuousState) => void;
  meter: (level: number) => void;
  interrupt: () => void;
  result: (data: RecordingResult, audible: boolean) => void;
  failed: (message: string) => void;
};

const unavailable = "Микрофон прервался. Попробуй режим «По очереди» или ответь текстом.";

// One microphone per opt-in. The capture, in-flight request and playback
// have separate lifetimes: stopping a reply must never close the new input.
export function continuousCall(options: CallOptions) {
  const life = new AbortController();
  const stopped = () => life.signal.aborted;
  const mic = new CallMic();
  const restore = holdMusic();
  let detector = new ContinuousVoice();
  let stream: MediaStream | undefined;
  let request: AbortController | undefined;
  let queued: Blob | undefined;
  let playing = false, paused = false, frames = 0;
  let idle = 0;
  let lastActive = performance.now();

  function close() {
    if (stopped()) return;
    life.abort();
    clearInterval(idle);
    request?.abort();
    queued = undefined;
    detector = new ContinuousVoice();
    mic.close();
    restore();
  }

  function fail(message: string) {
    if (stopped()) return;
    close();
    options.failed(message);
  }

  function foreground() {
    if (voiceInactive()) fail("Микрофон выключен.");
    return !stopped();
  }

  // At most one request in flight and one follow-up awaiting its history.
  // Never replay an upload after a timeout or speak over a new sentence.
  async function send(blob: Blob) {
    if (!foreground() || paused) return;
    if (request) {
      queued = blob;
      options.status("queued");
      return;
    }
    const controller = new AbortController();
    request = controller;
    options.status("waiting");
    try {
      const data = await uploadClip(blob, options.language, controller, options.context());
      request = undefined;
      if (!foreground()) { data.audio?.cancel(); return; }
      const audible = !paused && !detector.capturing && !queued;
      if (!audible) data.audio?.cancel();
      if (data.error || data.turn || data.text) {
        if (audible) options.status("ready");
        options.result(data, audible);
      } else if (audible) {
        options.status("repeat");
      }
      if (!stopped() && queued) {
        const next = queued;
        queued = undefined;
        void send(next);
      }
    } catch (error) {
      fail(error instanceof Error && error.message !== "abort" ? error.message : "Разговор прерван.");
    }
  }

  function receive(samples: Float32Array) {
    if (!foreground() || paused || queued) return;
    const event = detector.push(samples, playing);
    if (++frames % 4 === 0 && detector.capturing) options.meter(Math.min(1, Math.sqrt(detector.level * 8)));
    if (!event) return;
    if (event.kind === "start") {
      options.interrupt();
      options.status("speaking");
    } else if (event.kind === "send") {
      lastActive = performance.now();
      void send(callWav(event.frames));
    } else {
      options.status(request ? "waiting" : "ready");
    }
  }

  async function start() {
    if (!foreground()) return;
    resumeSharedAudio();
    const context = sharedAudio();
    if (!context || !navigator.mediaDevices?.getUserMedia) return fail(unavailable);
    const timeout = window.setTimeout(() => fail("Микрофон не включился. Проверь разрешения Telegram."), 15000);
    try {
      stream = await mic.open(() => stopped() || voiceInactive());
      if (!foreground()) return;
      await watchCallFrames(context, stream, receive, () => fail(unavailable), life.signal);
      if (!foreground()) return;
      lastActive = performance.now();
      options.status("ready");
      idle = window.setInterval(() => {
        if (!foreground()) return;
        if (performance.now() - lastActive >= 60000 && !request && !playing && !detector.capturing) {
          fail("Минута тишины. Микрофон выключен.");
        }
      }, 1000);
    } catch (error) {
      fail(stream ? unavailable : micError(error));
    } finally { clearTimeout(timeout); }
  }

  return {
    start, close,
    output(active: boolean) {
      playing = active;
      if (active) lastActive = performance.now();
    },
    pause(value: boolean) {
      if (!foreground() || !stream) return;
      paused = value;
      stream.getAudioTracks().forEach(track => { track.enabled = !paused; });
      detector = new ContinuousVoice();
      queued = undefined;
      lastActive = performance.now();
      if (paused) options.interrupt();
      options.status(paused ? "paused" : request ? "waiting" : "ready");
    },
  };
}
