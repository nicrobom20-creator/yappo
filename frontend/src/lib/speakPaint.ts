import { normalizePhrase, phraseHit, similarity } from "./phrase.ts";

export type WordMark = { word: string; key: string; state: "good" | "close" | "wait" };

function bare(word: string) {
  return word.toLowerCase().replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
}

// Align the transcript to the exercise. A skipped word should not cause the
// rest of the line to turn yellow. Each observed word is used at most once.
export function paintWords(phrase: string, heard: string): WordMark[] {
  const words = phrase.split(/\s+/u).filter(Boolean);
  const marks: WordMark[] = words.map(word => ({ word, key: bare(word), state: "wait" }));
  if (!heard.trim()) return marks;
  if (phraseHit(heard, phrase)) return marks.map(mark => ({ ...mark, state: "good" }));
  const tokens = (s: string) => normalizePhrase(s).split(" ").filter(Boolean);
  const goal = words.flatMap((word, index) => tokens(word).map(text => ({text,index})));
  const input = tokens(heard);
  if (goal.length > 100 || input.length > 160) return marks;

  const scores = Array.from({length:goal.length+1}, () => new Uint16Array(input.length+1));
  for (let i=1; i<=goal.length; i++) {
    for (let j=1; j<=input.length; j++) {
      scores[i][j] = goal[i-1].text === input[j-1]
        ? scores[i-1][j-1]+1 : Math.max(scores[i-1][j], scores[i][j-1]);
    }
  }
  const exact = new Set<number>();
  const near = new Set<number>();
  let i = goal.length, j = input.length;
  while (i && j) {
    const x = goal[i-1].text, y = input[j-1];
    if (x === y) {
      exact.add(--i);
      j--;
    } else if (scores[i-1][j-1] === scores[i][j]) {
      if (x.length < 48 && y.length < 48 && similarity(x,y) >= .5) near.add(i-1);
      i--;
      j--;
    } else if (scores[i-1][j] >= scores[i][j-1]) i--;
    else j--;
  }
  return marks.map((mark,index) => {
    const positions = goal.flatMap((item,k) => item.index === index ? [k] : []);
    if (positions.length && positions.every(k => exact.has(k))) return {...mark, state:"good"};
    if (positions.some(k => exact.has(k) || near.has(k))) return {...mark, state:"close"};
    return mark;
  });
}

export function coachTip(phrase: string, heard: string, marks = paintWords(phrase, heard)): string {
  if (!heard.trim()) return "Послушайте фразу и повторите её целиком.";
  const weak = marks.find(mark => mark.state !== "good" && mark.key);
  if (!weak) {
    const expected = normalizePhrase(phrase).split(" ");
    const input = normalizePhrase(heard).split(" ");
    let index = 0;
    const extra = input.filter(word => {
      if (word !== expected[index]) return true;
      index++;
      return false;
    });
    if (extra.length && index === expected.length) {
      return `В записи есть лишнее ${extra.length === 1 ? "слово" : "выражение"} «${extra.join(" ")}». Повторите фразу по образцу.`;
    }
    return "Повторите фразу по образцу.";
  }
  if (weak.state === "close") return `Сравните «${weak.key}» с образцом. Можно послушать слово отдельно.`;
  return `Не расслышал «${weak.key}». Послушайте слово и повторите всю фразу.`;
}
