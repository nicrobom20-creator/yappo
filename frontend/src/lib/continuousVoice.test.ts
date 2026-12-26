import assert from "node:assert/strict";
import test from "node:test";
import { ContinuousVoice, MAX_PHRASE_FRAMES } from "./continuousVoice.ts";

function input() {
  const voice = new ContinuousVoice();
  const events:string[] = [];
  const clips:Float32Array[][] = [];
  let tick = 0;
  function play(count: number, strength: number, output = false, hz = 220) {
    for (let n=0; n<count; n++) {
      const frame = new Float32Array(320);
      for (let i=0; i<frame.length; i++) frame[i] = Math.sin(2 * Math.PI * hz * (tick * 320 + i) / 16000) * strength;
      ++tick;
      const decision = voice.push(frame, output);
      if (!decision) continue;
      events.push(decision.kind);
      if (decision.kind === "send") clips.push(decision.frames);
    }
  }
  return {play, clips, events, voice};
}

test("An interruption keeps the first syllable and a much softer ending", () => {
  const {play,clips,events} = input();
  play(50, .0001, true);
  play(5, .15, true);
  play(4, .04, true);
  assert.deepEqual(events, ["start"]);
  play(18, .07);
  play(23, 0);
  play(28, .003);
  play(50, 0);
  assert.deepEqual(events, ["start","send"]);
  assert.ok(clips[0].some(frame => frame.some(v => v > .14)));
  assert.ok(clips[0].slice(-12).some(frame => frame.some(v => v > .0028)));
});

test("An echo which dies with the speaker is dropped locally", () => {
  const {play,events} = input();
  play(50, 0, true);
  play(4, .08, true);
  play(4, .05, true);
  play(4, .025);
  play(60, 0);
  assert.deepEqual(events, ["start","discard"]);
});

test("No upload or interruption on steady background, speaker bleed, rumble, click or hiss", () => {
  for (const [level, hz] of [[0,0],[.025,220],[.06,50],[.12,5200]]) {
    const {play,events} = input();
    play(60,level,true,hz);
    play(120,level,false,hz);
    play(1,.8);
    play(100,0);
    assert.deepEqual(events, []);
  }
  const {play, events}=input();
  for(let i=0;i<80;i++) play(3,i%2 ? .003 : .012,true);
  play(30,0);
  assert.deepEqual(events, []);
});

test("A quiet phrase followed by a pause is sent once. Idle silence is not a turn", () => {
  const {play,clips,events} = input();
  play(600,0);
  play(12,.005);
  play(12,.0028);
  play(36,0);
  assert.deepEqual(events,["start"]);
  play(15,.006);
  play(150,0);
  assert.equal(clips.length,1);
  assert.ok(clips[0].length<110);
});

test("The utterance buffer remains bounded even without a pause", () => {
  const {play,clips,voice}=input();
  play(20,0);
  for (let n=0;n<MAX_PHRASE_FRAMES*2;n+=10) {
    play(5,.12);
    play(5,.03);
    assert.ok(voice.durationMs<=20000);
  }
  assert.equal(clips.length,2);
  assert.ok(clips.every(c=>c.length<=MAX_PHRASE_FRAMES));
});
