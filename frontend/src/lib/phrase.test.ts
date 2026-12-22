import assert from "node:assert/strict";
import { phraseHit, similarity } from "./phrase.ts";

assert.equal(phraseHit("Hello!", "Hello"), true);
assert.equal(phraseHit("  HELLO!!! ", "hello"), true);
assert.equal(phraseHit("A tea, please.", "a tea please"), true);
assert.equal(phraseHit("a tee please", "A tea, please."), true);
assert.equal(phraseHit("hallo", "hello"), true);
assert.equal(phraseHit("helo", "hello"), true);
assert.ok(similarity("hello", "hallo") >= 0.75);
assert.ok(similarity("hello", "hxlo") < 0.75);
assert.equal(phraseHit("hxlo", "hello"), false);
assert.equal(phraseHit("thank yu", "thank you"), true);
assert.equal(phraseHit("I would like coffee", "A coffee, please."), true);
assert.equal(phraseHit("I would like tea", "A coffee, please."), false);
assert.equal(phraseHit("ni hao", "你好"), true);
assert.equal(phraseHit("nǐ hǎo", "你好"), true);
assert.equal(phraseHit("你好", "ni hao"), true);
assert.equal(phraseHit("你好！", "你好"), true);
assert.equal(phraseHit("xiexie", "谢谢"), true);
assert.equal(phraseHit("谢谢", "xiexie"), true);
assert.equal(phraseHit("wo xiang he kafei", "我想喝咖啡"), true);
assert.equal(phraseHit("我想喝咖啡", "我想喝咖啡"), true);
assert.equal(phraseHit("goodbye", "hello"), false);
assert.equal(phraseHit("", "hello"), false);
console.log("phrase tests ok");

for (const [heard, target] of [
  ["a", "A coffee, please"], ["I don't like it", "I like it"],
  ["I like it", "I don't like it"], ["I love cats", "Cats love me"],
  ["yes", "yesterday"], ["A tea, please", "A coffee, please"],
  ["water", "I would like a glass of water"], ["你", "你好"],
  ["ni", "你好"], ["它", "他"], ["昨", "昨天"], ["three cups", "two cups"],
  ["je ne sais pas", "je sais"], ["no quiero café", "quiero café"],
  ["Ich trinke keinen Kaffee", "Ich trinke Kaffee"], ["no", "non"],
  ["I can go", "I can't go"], ["a", "a tea"], ["Tea tea", "Tea"],
]) assert.equal(phraseHit(heard, target), false, heard + " vs " + target);
assert.equal(phraseHit("你 好", "你好"), true);
assert.equal(phraseHit("I’d like 2 coffees.", "I would like two coffees."), true);
