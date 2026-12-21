import assert from "node:assert/strict";
import { coachTip, paintWords } from "./speakPaint.ts";


const marks = paintWords("I'd like a cup of tea, please", "I'd like a cup ov tea");
assert.equal(marks[0].state, "good");
assert.equal(marks.find((mark) => mark.key === "of")?.state, "close");
assert.equal(marks.at(-1)?.state, "wait");
assert.match(coachTip("a cup of tea", "a cup ov tea"), /of/);
assert.equal(paintWords("Hello", "").every((mark) => mark.state === "wait"), true);

console.log("speak paint tests ok");
