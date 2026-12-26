import assert from "node:assert/strict";
import { callVoiceActivity, voiceActivity } from "./voiceActivity.ts";

function end(sample: (ms: number) => number | undefined) {
  const update = voiceActivity(950);
  for (let ms = 0; ms <= 4000; ms += 50) if (update(ms, sample(ms))) return ms;
}
assert.equal(end(() => 0), undefined);
assert.equal(end(ms => ms === 350 ? .9 : .001), undefined);
assert.equal(end(ms => ms <= 600 ? .006 : .001), 1550); // quiet speaker
assert.equal(end(ms => ms <= 600 ? .12 : .01), 1550); // low background
assert.equal(end(ms => ms <= 600 || (ms >= 1400 && ms <= 1800) ? .08 : 0), 2750);
assert.equal(end(ms => ms <= 600 ? .08 : ms < 1500 ? undefined : 0), undefined);
assert.equal(end(() => .06), undefined);
assert.equal(end(ms => ms === 0 ? .8 : ms <= 600 ? .006 : 0), 1550);

function callEnd(sample: (ms: number) => number | undefined) {
  const update = callVoiceActivity();
  for (let ms = 0; ms <= 5000; ms += 50) if (update(ms, sample(ms))) return ms;
}
assert.equal(callEnd(ms => ms <= 1300 ? .08 : 0), 1700);
assert.equal(callEnd(ms => ms < 150 || ms > 1450 ? .0003 : ms % 200 ? .025 : .006), 1850);
assert.equal(callEnd(ms => ms <= 1300 ? .006 : 0), 1900); // quiet, no shortcut
assert.equal(callEnd(ms => ms <= 1300 ? .08 : .003), 1900); // uncertain tail
assert.equal(callEnd(ms => ms <= 1300 || (ms >= 1650 && ms <= 2350) ? .08 : 0), 3200);
assert.equal(callEnd(ms => ms <= 900 || (ms >= 1700 && ms <= 2150) ? .08 : 0), 3000);
assert.equal(callEnd(ms => ms <= 1300 ? .08 : ms < 1650 || ms > 2200 ? .0003 : .0018), 3050);
assert.equal(end(ms => ms <= 1300 ? .08 : 0), 2250); // no change outside calls
assert.equal(callEnd(ms => ms <= 500 ? .007 : .001), 1350);
assert.equal(callEnd(ms => ms <= 550 || (ms >= 1350 && ms <= 2350) ? .08 : 0), 3200);
assert.equal(callEnd(ms => ms <= 1300 ? .08 : .01), 2150);
assert.equal(callEnd(ms => ms <= 1300 ? .08 : ms < 1500 ? undefined : 0), undefined);
assert.equal(callEnd(ms => ms === 400 ? .7 : 0), undefined);
assert.equal(callEnd(() => .03), undefined);
const suspended = callVoiceActivity();
for (let ms = 0; ms < 1500; ms += 50) assert.equal(suspended(ms, .1), false);
assert.equal(suspended(2500, 0), false);
assert.equal(suspended(2600, 0), false);

// A stationary fan, an isolated spike or a timer gap never become a reason
// to upload a hands-free clip. A soft word with a real tail does qualify.
for (const level of [0, .003, .03]) {
  const fan = callVoiceActivity();
  for (let ms = 0; ms <= 10000; ms += 50) fan(ms, ms === 500 ? .9 : ms === 750 ? 0 : level);
  assert.equal(fan.heardSpeech(), false);
}
const soft = callVoiceActivity();
for (let ms = 0; ms <= 850; ms += 50) soft(ms, ms < 150 || ms > 700 ? .0003 : .0018);
assert.equal(soft.heardSpeech(), true);
soft(900, undefined);
assert.equal(soft.heardSpeech(), false);
const throttled = callVoiceActivity();
for (let ms = 0; ms <= 1300; ms += 50) throttled(ms, .08);
assert.equal(throttled(1500, 0), false);
assert.equal(throttled(1700, 0), false);
assert.equal(throttled(1900, 0), true);

// A soft, steady fan used to keep the recorder open for the entire ten seconds.
assert.equal(end(ms => ms <= 600 ? .04 : .013), 1550);
assert.equal(end(ms => ms <= 600 ? .04 : ms < 1350 ? .013 : ms < 1750 ? .04 : .013), 2650);
assert.equal(end(ms => ms <= 600 ? .04 : ms % 100 ? .018 : .009), undefined);
assert.equal(end(ms => ms <= 600 ? .04 : ms < 800 ? undefined : .013), undefined);

// Quiet voices on a low-gain phone need a lower gate after a quiet lead-in.
assert.equal(end(ms => ms < 150 || ms > 650 ? .0003 : .0018), 1600);
assert.equal(end(ms => ms <= 700 ? .0022 : .0002), undefined); // steady low hum
assert.equal(end(ms => ms === 350 ? 0 : ms <= 700 ? .0022 : 0), undefined); // one dropout
assert.equal(end(ms => ms < 150 ? .0003 : ms < 750 ? undefined : ms <= 1400 ? .0022 : 0), undefined);
// A quieter continuation must survive both a pause and the earlier peak.
const trailing = (ms: number) => ms <= 650 ? .08 : ms < 1100 || ms > 2200 ? .00025 : .0021;
assert.equal(end(trailing), 3150);
assert.equal(callEnd(trailing), 3050);
assert.equal(end(ms => ms <= 500 ? .08 : ms < 700 || ms > 2200 ? .0004 : ms % 100 ? .0022 : .0046), 3150);
