import assert from "node:assert/strict";
import test from "node:test";
import { callWav, watchCallFrames } from "./callFrames.ts";

function fakeMic(sampleRate = 48000) {
  const track = Object.assign(new EventTarget(), { readyState: "live" });
  const stream = { getAudioTracks: () => [track] } as unknown as MediaStream;
  const node = () => ({ connect() {}, disconnect() { disconnected++; } });
  const script = { ...node(), onaudioprocess: null } as unknown as ScriptProcessorNode;
  let disconnected = 0, failures = 0;
  const context = Object.assign(new EventTarget(), {
    sampleRate, state: "running",
    createMediaStreamSource: node,
    createBiquadFilter: () => ({ ...node(), frequency: {}, Q: {} }),
    createScriptProcessor: () => script,
  });
  const frames: Float32Array[] = [];
  const controller = new AbortController();
  return {
    track, context, controller, script, frames,
    open: () => watchCallFrames(context as unknown as AudioContext, stream,
      samples => frames.push(samples), () => { failures++; }, controller.signal),
    inspect: () => ({ disconnected, failures }),
  };
}

test("mono frames retain their duration across hardware rates and arbitrary render blocks", async () => {
  for (const rate of [44100, 48000, 16000, 96000]) {
    const mic = fakeMic(rate);
    await mic.open();
    const process = mic.script.onaudioprocess!;
    const input = new Float32Array(rate).fill(.25);
    input.fill(-.5, rate / 2);
    for (let i = 0; i < rate; i += 1024) {
      process.call(mic.script, {inputBuffer: {getChannelData: () => input.subarray(i, i + 1024)}} as AudioProcessingEvent);
    }
    mic.controller.abort();
    assert.equal(mic.frames.length, 50);
    assert.equal(new Set(mic.frames).size, 50);
    assert.ok(mic.frames.every((f, i) => f.length === 320 && f.every(x => x === (i < 25 ? .25 : -.5))));
    assert.equal(mic.script.onaudioprocess, null);
    assert.deepEqual(mic.inspect(), { disconnected: 3, failures: 0 });
    assert.equal(callWav(mic.frames).size, 32044);
  }
});

test("call WAV is mono 16 kHz PCM16 with saturation and no extra chunks", async () => {
  const wav = callWav([new Float32Array([-2, -.5]), new Float32Array([0, .5, 2])]);
  const data = new DataView(await wav.arrayBuffer());
  assert.equal(wav.type, "audio/wav");
  assert.equal(wav.size, 54);
  const tag = (offset: number) => new TextDecoder().decode(data.buffer.slice(offset, offset + 4));
  assert.deepEqual([0, 8, 12, 36].map(tag), ["RIFF", "WAVE", "fmt ", "data"]);
  assert.deepEqual([4, 16, 24, 28, 40].map(n => data.getUint32(n, true)), [46, 16, 16000, 32000, 10]);
  assert.deepEqual([20, 22, 32, 34].map(n => data.getUint16(n, true)), [1, 1, 2, 16]);
  assert.deepEqual([44, 46, 48, 50, 52].map(n => data.getInt16(n, true)), [-32768, -16384, 0, 16384, 32767]);
});

test("interruptions release nodes and notify the owner exactly once", async () => {
  for (const lost of ["track", "context"]) {
    const mic = fakeMic();
    await mic.open();
    if (lost === "track") mic.track.dispatchEvent(new Event("ended"));
    mic.context.state = "interrupted";
    mic.context.dispatchEvent(new Event("statechange"));
    mic.track.dispatchEvent(new Event("ended"));
    mic.controller.abort();
    assert.equal(mic.script.onaudioprocess, null);
    assert.deepEqual(mic.inspect(), { disconnected: 3, failures: 1 });
  }
});

test("cancellation before opening and during a stalled resume creates no audio nodes", async () => {
  const mic = fakeMic();
  mic.context.state = "suspended";
  Object.assign(mic.context, { resume: () => new Promise(() => {}) });
  const pending = mic.open();
  mic.controller.abort();
  await assert.rejects(pending, /abort/);
  await assert.rejects(mic.open(), /abort/);
  assert.deepEqual(mic.inspect(), { disconnected: 0, failures: 0 });
});
