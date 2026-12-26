const RATE = 16000;
const FRAME = RATE / 50;

// Each incoming sample spans RATE ticks, each outgoing sample spans inputRate
// ticks. Carry partial samples across render blocks, including at 44.1 kHz.
function frameSink(inputRate: number, send: (frame: Float32Array) => void) {
  let frame = new Float32Array(FRAME);
  let index = 0, sum = 0, weight = 0;
  return (input: Float32Array) => {
    for (let i = 0; i < input.length; i++) {
      let left = RATE;
      while (left > 0) {
        const part = Math.min(left, inputRate - weight);
        sum += input[i] * part;
        weight += part;
        left -= part;
        if (weight === inputRate) {
          frame[index++] = sum / inputRate;
          weight = sum = 0;
          if (index === FRAME) {
            send(frame);
            frame = new Float32Array(FRAME);
            index = 0;
          }
        }
      }
    }
  };
}

const modules = new WeakMap<AudioContext, Promise<void>>();

function install(context: AudioContext) {
  let task = modules.get(context);
  if (!task) {
    const url = new URL("./callFrames.worklet.js?no-inline", import.meta.url);
    task = context.audioWorklet.addModule(url.href);
    modules.set(context, task);
    task.catch(() => modules.delete(context));
  }
  return task;
}

// WebKit can leave resume() pending. Also bound the wait for the local module
// so that a stalled fetch can fall back to ScriptProcessor without another tap.
function opening(task: Promise<void>, signal: AbortSignal) {
  let abort: () => void;
  let timer: ReturnType<typeof setTimeout>;
  return new Promise<void>((resolve, reject) => {
    abort = () => reject(new Error("abort"));
    timer = setTimeout(() => reject(new Error("Нет ответа от аудиосистемы.")), 1500);
    signal.addEventListener("abort", abort, {once:true});
    task.then(resolve, reject);
  }).finally(() => {
    clearTimeout(timer);
    signal.removeEventListener("abort", abort);
  });
}

/** Watch an already authorised microphone. The caller owns the stream and context. */
export async function watchCallFrames(context: AudioContext, stream: MediaStream,
  onFrame: (samples: Float32Array) => void, failed: () => void, signal: AbortSignal): Promise<void> {
  if (signal.aborted) throw new Error("abort");
  if (context.state !== "running") await opening(context.resume(), signal);
  let worklet: AudioWorkletNode | undefined;
  if (!signal.aborted && context.audioWorklet && typeof AudioWorkletNode !== "undefined") {
    try {
      await opening(install(context), signal);
      if (!signal.aborted) worklet = new AudioWorkletNode(context, "yappo-call-input", {
        channelCount: 1, channelCountMode: "explicit", outputChannelCount: [1],
      });
    } catch { /* Older WebViews may expose the API but reject worklet loading. */ }
  }
  if (signal.aborted) throw new Error("abort");

  let source: MediaStreamAudioSourceNode | undefined;
  let filter: BiquadFilterNode | undefined;
  let script: ScriptProcessorNode | undefined;
  let closed = false, last = performance.now();
  let watchdog: ReturnType<typeof setInterval> | undefined;
  const tracks = stream.getAudioTracks();
  function close() {
    if (closed) return;
    closed = true;
    clearInterval(watchdog);
    signal.removeEventListener("abort", close);
    context.removeEventListener("statechange", check);
    for (const track of tracks) track.removeEventListener("ended", lost);
    if (worklet) {
      worklet.onprocessorerror = worklet.port.onmessage = null;
      worklet.port.postMessage("stop");
      worklet.port.close();
    }
    if (script) script.onaudioprocess = null;
    for (const node of [source, filter, script, worklet]) node?.disconnect();
  }
  function lost() {
    if (closed) return;
    close();
    if (!signal.aborted) failed();
  }
  function check() {
    if (context.state !== "running" || performance.now() - last > 2500) lost();
  }
  const receive = frameSink(context.sampleRate, samples => {
    if (closed) return;
    last = performance.now();
    onFrame(samples);
  });
  try {
    if (context.state !== "running" || !tracks.some(track => track.readyState === "live")) {
      throw new Error("Микрофон недоступен.");
    }
    source = context.createMediaStreamSource(stream);
    // Suppress high-frequency aliases before downsampling. Both paths use
    // the same filter and leave the output channel silent (no mic feedback).
    filter = context.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = Math.min(7200, context.sampleRate * .45);
    filter.Q.value = -3;
    source.connect(filter);
    if (worklet) {
      worklet.onprocessorerror = lost;
      worklet.port.onmessage = event => receive(event.data);
      filter.connect(worklet);
      worklet.connect(context.destination);
    } else {
      script = context.createScriptProcessor(1024, 1, 1);
      script.onaudioprocess = event => receive(event.inputBuffer.getChannelData(0));
      filter.connect(script);
      script.connect(context.destination);
    }
    signal.addEventListener("abort", close, {once:true});
    context.addEventListener("statechange", check);
    for (const track of tracks) track.addEventListener("ended", lost);
    watchdog = setInterval(check, 1000);
  } catch (error) {
    close();
    throw error;
  }
}

/** A single mono PCM16 utterance, without device or account metadata. */
export function callWav(frames: readonly Float32Array[]): Blob {
  const bytes = 2 * frames.reduce((n, frame) => n + frame.length, 0);
  const view = new DataView(new ArrayBuffer(44 + bytes));
  view.setUint32(0, 0x52494646);  // RIFF
  view.setUint32(4, bytes + 36, true);
  view.setUint32(8, 0x57415645);  // WAVE
  view.setUint32(12, 0x666d7420); // fmt
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, RATE, true);
  view.setUint32(28, RATE * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  view.setUint32(36, 0x64617461); // data
  view.setUint32(40, bytes, true);
  let offset = 44;
  for (const frame of frames) {
    for (const value of frame) {
      const sample = Math.max(-1, Math.min(1, value));
      view.setInt16(offset, Math.round(sample * (sample < 0 ? 32768 : 32767)), true);
      offset += 2;
    }
  }
  return new Blob([view.buffer], {type:"audio/wav"});
}
