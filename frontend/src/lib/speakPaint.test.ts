import assert from "node:assert/strict";
import { coachTip, paintWords } from "./speakPaint.ts";


const marks = paintWords("I'd like a cup of tea, please", "I'd like a cup ov tea");
assert.equal(marks[0].state, "good");
assert.equal(marks.find((mark) => mark.key === "of")?.state, "close");
assert.equal(marks.at(-1)?.state, "wait");
assert.match(coachTip("a cup of tea", "a cup ov tea"), /of/);
assert.equal(paintWords("Hello", "").every((mark) => mark.state === "wait"), true);

console.log("speak paint tests ok");

const states = (line: string, heard: string) => paintWords(line, heard).map(word => word.state);
assert.deepEqual(states("A coffee to go, please.", "A coffee go please"), ["good","good","wait","good","good"]);
assert.deepEqual(states("Where is the station?", "Well where is the station"), ["good","good","good","good"]);
assert.deepEqual(states("very very good", "very good").filter(x => x === "good").length, 2);
assert.deepEqual(states("I don't like tea", "I do like tea"), ["good","close","good","good"]);
assert.deepEqual(states("I'm here", "I am here now"), ["good","good"]);
assert.deepEqual(states("A cup of tea", "A cup of coffee"), ["good","good","good","wait"]);
assert.match(coachTip("I like tea", "I do not like tea"), /«do not»/);
assert.match(coachTip("I like tea", "I like hot tea"), /лишнее слово «hot»/);
