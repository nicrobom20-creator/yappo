import assert from "node:assert/strict";
import { gapParts, reviewWriting, writingMatch } from "./writing.ts";
assert.ok(writingMatch("  I’d   like a tea! ", "I'd like a tea."));
assert.ok(writingMatch("你好！", "你好"));
assert.ok(!writingMatch("un cafe", "un café"));
assert.ok(!writingMatch("a tea", "a tea, please"));
assert.ok(!writingMatch("…", ""));
assert.deepEqual(gapParts("I ____ here."), ["I ", " here."]);
assert.equal(gapParts("_____ ___"), null);
assert.equal(gapParts("Pick a word"), null);

const result = (a: string,b: string,lang = "en") => reviewWriting(a,b,lang,"translation");
for (const [lang, actual, expected] of [
  ["en-GB","Hi!", "Hello"], ["es", "Muchas gracias.", "Gracias"], ["zh","您好", "你好"],
  ["fr","Merci beaucoup","Merci"], ["it","Vorrei una tazza di tè.","Vorrei un tè."],
  ["de","Guten Tag","Hallo"],
]) {
  assert.ok(result(actual,expected,lang).alternative);
  assert.ok(!reviewWriting(actual,expected,lang,"dictation").correct);
  assert.ok(!reviewWriting(actual,expected,lang,"gap").correct);
}
assert.ok(writingMatch("A coffee please", "A coffee, please."));
assert.ok(writingMatch("¿Dónde está el metro?", "Dónde está el metro"));
assert.ok(writingMatch("你 好", "你好"));
assert.equal(result("cafe","café","fr").focus,"é");
assert.match(result("A coffee please","A coffee to please").message,/Пропущено/);
assert.match(result("coffee a please","A coffee please").message,/порядок/);
assert.ok(!result("tea please","A coffee, please").correct);
assert.ok(!result("a", "A coffee, please.").correct);
assert.ok(!result("No", "Non","it").correct);
