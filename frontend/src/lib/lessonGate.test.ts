import assert from "node:assert/strict";
import { lessonLimitBlocked } from "./lessonGate.ts";

assert.equal(lessonLimitBlocked(null), false);
assert.equal(lessonLimitBlocked({ premium: true, usage: { lessons: 9, lessons_limit: 3 } }), false);
assert.equal(lessonLimitBlocked({ premium: false, usage: { lessons: 3, lessons_limit: 3 } }), true);
assert.equal(lessonLimitBlocked({ premium: false, usage: { lessons: 2, lessons_limit: 3 } }), false);
assert.equal(lessonLimitBlocked({ premium: false, usage: { lessons: 4, lessons_limit: null } }), false);
assert.equal(lessonLimitBlocked({ usage: { lessons: 1, lessons_limit: 3 } }), false);

console.log("lesson gate tests ok");
