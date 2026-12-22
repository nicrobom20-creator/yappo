import assert from "node:assert/strict";
import { voiceActivity } from "./voiceActivity.ts";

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
