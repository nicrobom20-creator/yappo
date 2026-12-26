import type { Step } from "../types";

/** Source is the position in the server lesson, including after a local insertion. */
export interface LessonCard {
  step: Step;
  source: number;
  recall: boolean;
}

export function lessonCards(steps: Step[]): LessonCard[] {
  return steps.map((step, source) => ({ step, source, recall: false }));
}

/**
 * Only the answer the learner leaves on screen counts. After a miss, contrast
 * the two meanings they actually confused, with another task in between.
 * The server's final check remains independent of this short rehearsal.
 */
export function scheduleRecall(cards: LessonCard[], index: number, picked: number | null,
  random: () => number = Math.random): LessonCard[] {
  const current = cards[index];
  if (!current || current.recall || picked == null || !cards[index + 1]) return cards;
  const { step, source } = current;
  if (!["choice", "gap", "listen", "vocab"].includes(step.type)) return cards;
  const task = step.context ?? step;
  const { options, answer } = task;
  if (!options || typeof answer !== "number" || !options[answer] || !options[picked] ||
      options[answer].trim() === options[picked].trim()) return cards;
  const repeats = cards.filter(card => card.recall);
  if (repeats.length >= 2 || repeats.some(card => card.source === source)) return cards;

  // Don't split a dialogue or stack two repeats together.
  let at = index + 2;
  const spoken = (card: LessonCard) => card.step.type === "talk" || card.step.type === "speak";
  while (at < cards.length && (cards[at].recall || cards[at - 1].recall ||
         cards[at - 1].step.type === "talk" ||
         (cards[at - 1].step.type === "speak" && spoken(cards[at])))) at++;
  if (cards[at - 1].recall) return cards;

  const order = random() < .5 ? [picked, answer] : [answer, picked];
  const pair = { options: order.map(i => options[i]), answer: order.indexOf(answer) };
  const pictures = step.context?.pictures;
  const review = step.context
    ? { ...step, context: { ...step.context, ...pair, pictures: pictures && order.map(i => pictures[i]) } }
    : { ...step, ...pair, sub: undefined };
  return [...cards.slice(0, at), { step: review, source, recall: true }, ...cards.slice(at)];
}
