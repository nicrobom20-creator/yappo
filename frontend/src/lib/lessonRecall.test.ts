import assert from "node:assert/strict";
import test from "node:test";
import type { Step } from "../types";
import { lessonCards, scheduleRecall } from "./lessonRecall.ts";

const tea: Step = { type: "choice", prompt: "Чай", options: ["Water", "Tea", "Coffee"], answer: 1 };
const listen: Step = { type: "listen", tts: "Water", options: ["Вода", "Чай", "Кофе"], answer: 0 };
const gap: Step = { type: "gap", prompt: "My name ____ Ana", options: ["is", "am", "are"], answer: 0 };
const vocab: Step = {
  type: "vocab", word: "咖啡", translation: "Кофе",
  context: { prompt: "Что принесёт бариста?", options: ["Кофе", "Чай"], answer: 0,
    pictures: ["coffee", "tea"], explanation: "Чай обозначают иероглифом 茶." }
};

test("a correct answer, immediate correction or no graded choice adds no steps", () => {
  const cards = lessonCards([tea, vocab, listen]);
  assert.equal(scheduleRecall(cards, 0, 1), cards);
  assert.equal(scheduleRecall(cards, 1, 0), cards);
  assert.equal(scheduleRecall(cards, 1, null), cards);
  assert.equal(scheduleRecall(cards, 1, 6), cards);
  assert.equal(scheduleRecall(cards, 2, 1), cards); // no spacing possible at the end
});

test("rehearsal contrasts only the confused pair with one intervening task", () => {
  const cards = lessonCards([tea, listen, gap]);
  const before = structuredClone(cards);
  for (const roll of [.1, .9]) {
    const plan = scheduleRecall(cards, 0, 2, () => roll);
    assert.deepEqual(plan.map(c => c.source), [0, 1, 0, 2]);
    assert.deepEqual(plan.filter(c => !c.recall), cards);
    const review = plan[2].step;
    assert.deepEqual(review.options?.slice().sort(), ["Coffee", "Tea"]);
    assert.equal(review.answer, roll < .5 ? 1 : 0);
    assert.equal(review.options?.[review.answer as number], "Tea");
    assert.equal(scheduleRecall(plan, 2, 0), plan);
    assert.equal(scheduleRecall(plan, 0, 2), plan);
  }
  assert.deepEqual(cards, before);
});

test("illustrations and meanings stay paired in both positions", () => {
  for (const roll of [.1, .9]) {
    const plan = scheduleRecall(lessonCards([vocab, tea]), 0, 1, () => roll);
    const context = plan[2].step.context!;
    assert.equal(context.options[context.answer], "Кофе");
    assert.equal(context.pictures?.[context.answer], "coffee");
    assert.equal(context.pictures?.[1 - context.answer], "tea");
    assert.equal(context.explanation, vocab.context?.explanation);
  }
});

test("consecutive errors keep original server hint indices and at most two spaced repeats", () => {
  const initial = lessonCards([listen, gap, tea, vocab]);
  const a = scheduleRecall(initial, 0, 2);
  const b = scheduleRecall(a, 1, 2);
  assert.deepEqual(b.map(c => c.source), [0, 1, 0, 2, 1, 3]);
  assert.equal(b[2].step.tts, listen.tts);
  assert.equal(b[4].step.prompt, gap.prompt);
  assert.equal(scheduleRecall(b, 3, 0), b);
  assert.equal(scheduleRecall(scheduleRecall(lessonCards([tea, gap]), 0, 0), 1, 1).length, 3);
});

test("a missed card returns after the listening task attached to a dialogue", () => {
  const steps: Step[] = [gap, { type: "talk" }, listen, tea];
  const plan = scheduleRecall(lessonCards(steps), 0, 2);
  assert.deepEqual(plan.map(c => c.source), [0, 1, 2, 0, 3]);
  assert.equal(plan[3].recall, true);
});

test("the turn between a dialogue cue and spoken reply cannot be interrupted", () => {
  const steps: Step[] = [gap, { type: "talk" }, { type: "speak" }, listen];
  const plan = scheduleRecall(lessonCards(steps), 0, 2);
  assert.deepEqual(plan.map(c => c.source), [0, 1, 2, 0, 3]);
  for (const type of ["talk", "speak", "speed", "match", "dictate", "build"] as const) {
    const cards = lessonCards([{ ...tea, type }, gap]);
    assert.equal(scheduleRecall(cards, 0, 0), cards);
  }
});

test("every pass/miss pattern through twelve questions terminates with all original steps in order", () => {
  for (let count = 1; count <= 12; count++) {
    const steps = Array.from({ length: count }, (_, i) => ({ ...tea, prompt: String(i) }));
    for (let misses = 0; misses < 2 ** count; misses++) {
      let cards = lessonCards(steps);
      for (let i = 0; i < cards.length; i++) {
        const { source, recall } = cards[i];
        const wrong = recall || (misses & (1 << source)) !== 0;
        cards = scheduleRecall(cards, i, wrong ? 0 : 1, () => .9);
        assert.ok(cards.length <= count + 2);
      }
      const originals = cards.filter(card => !card.recall);
      assert.deepEqual(originals.map(card => card.step), steps);
      const seen = new Set<number>();
      cards.forEach((card, i) => {
        if (!card.recall) return;
        assert.ok(misses & (1 << card.source));
        assert.ok(!seen.has(card.source) && !cards[i - 1].recall);
        assert.ok(cards.indexOf(originals[card.source]) <= i - 2);
        seen.add(card.source);
      });
    }
  }
});
