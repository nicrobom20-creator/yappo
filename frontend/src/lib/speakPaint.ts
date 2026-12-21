import { similarity } from "./phrase.ts";

export type WordMark = { word: string; key: string; state: "good" | "close" | "wait" };

const TIPS: Record<string, string> = {
  of: "«of» — коротко, почти «ов». Так звучит живее.",
  the: "«the» перед согласной — «зэ», перед гласной — «зи».",
  a: "«a» — короткий звук, почти «э». Не растягивай.",
  to: "«to» перед согласной звучит как «ту», очень коротко.",
  would: "«would» — одно слово, «вуд», без лишней гласной.",
  please: "«please» — ударение на «плиз», конец мягкий.",
  coffee: "«coffee» — «кофи», ударение на первом слоге.",
  tea: "«tea» — долгий «и», как в «ти».",
};

function bare(word: string) {
  return word.toLowerCase().replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
}

/** Green when the word landed, yellow when it was close, dim while we are still waiting. */
export function paintWords(phrase: string, heard: string): WordMark[] {
  const words = phrase.split(/\s+/).filter(Boolean);
  const heardWords = heard.split(/\s+/).map(bare).filter(Boolean);
  return words.map((word, index) => {
    const key = bare(word);
    if (!heardWords.length) return { word, key, state: "wait" as const };
    const said = heardWords[index] || "";
    if (!said) return { word, key, state: "wait" as const };
    const score = key === said ? 1 : similarity(said, key);
    if (score >= 0.86) return { word, key, state: "good" as const };
    if (score >= 0.5) return { word, key, state: "close" as const };
    return { word, key, state: "wait" as const };
  });
}

export function coachTip(phrase: string, heard: string): string {
  const marks = paintWords(phrase, heard);
  const weak = marks.find((mark) => mark.state === "close") || (heard ? marks.find((mark) => mark.state === "wait") : undefined);
  if (weak && TIPS[weak.key]) return TIPS[weak.key];
  if (weak) return `«${weak.key}» — скажи его отдельно, чуть медленнее.`;
  return "Слушай ритм фразы и повтори её целиком.";
}
