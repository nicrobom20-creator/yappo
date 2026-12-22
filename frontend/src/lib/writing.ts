// A spelling exercise, a translation and a transcript have different rules.
// Keep accents and apostrophes, but do not penalise introductory punctuation.
function clean(s: string) {
  return s.normalize("NFKC").replace(/[‘’ʼ]/gu, "'").toLowerCase()
    .replace(/[¿¡.!?。！？,，;:、…«»“”"]/gu, " ").trim().replace(/\s+/gu, " ");
}

export function writingMatch(input: string, expected: string) {
  const target = clean(expected);
  if (!target) return false;
  const text = clean(input);
  return /^\p{Script=Han}+$/u.test(target.replace(/ /g, ""))
    ? text.replace(/ /g, "") === target.replace(/ /g, "") : text === target;
}

// Only alternatives with the same intention in this course. They are never
// accepted in dictations, or as the missing piece of a longer sentence.
const translations: Record<string, Record<string, string[]>> = {
  en: {
    hello: ["hi", "hey"], "thank you": ["thanks"], goodbye: ["bye"],
    "a coffee please": ["coffee please", "one coffee please", "a cup of coffee please"],
    "a tea please": ["tea please", "one tea please", "a cup of tea please"],
    "where is the station": ["where's the station"],
  },
  de: { hallo: ["guten tag"], danke: ["danke schön", "dankeschön", "vielen dank"] },
  fr: { bonjour: ["salut"], merci: ["merci beaucoup"] },
  es: { gracias: ["muchas gracias"] },
  zh: { "你好": ["您好"], "谢谢": ["谢谢你", "谢谢您"] },
  it: { "vorrei un tè": ["vorrei una tazza di tè"] },
};

export type PracticeKind = "translation" | "gap" | "dictation";
export type WritingResult = { correct: boolean; message: string; focus?: string; alternative?: boolean };

function withoutMarks(text: string) {
  return text.normalize("NFD").replace(/\p{M}/gu, "");
}

export function reviewWriting(input: string, expected: string, language: string, kind: PracticeKind): WritingResult {
  const a = clean(input), b = clean(expected);
  const lang = language.toLowerCase().split(/[-_]/)[0];
  if (writingMatch(input, expected)) return { correct:true, message:"Верно!" };
  if (kind === "translation" && translations[lang]?.[b]?.includes(a)) {
    return { correct:true, alternative:true, message:"Так тоже можно сказать" };
  }
  if (withoutMarks(a) === withoutMarks(b) && a !== b) {
    const diff = Array.from(b).find((letter,i) => letter !== Array.from(a)[i]);
    return { correct:false, focus:diff, message:diff ? `Обратите внимание на «${diff}»` : "Проверьте знак над буквой" };
  }
  if (a.replace(/'/g,"") === b.replace(/'/g,"")) {
    return { correct:false, focus:"'", message:"Проверьте апостроф" };
  }
  const typed = a.split(" "), wanted = b.split(" ");
  const mismatch = wanted.findIndex((word,i) => word !== typed[i]);
  if (mismatch < 0 && typed.length > wanted.length) {
    return { correct:false, message:"В конце есть лишние слова" };
  }
  if (mismatch >= 0 && wanted.length === typed.length + 1 &&
      wanted.filter((_,i) => i !== mismatch).join(" ") === a) {
    return { correct:false, focus:wanted[mismatch], message:`Пропущено «${wanted[mismatch]}»` };
  }
  if (typed.length === wanted.length && [...typed].sort().join(" ") === [...wanted].sort().join(" ")) {
    return { correct:false, focus:wanted[mismatch], message:"Проверьте порядок слов" };
  }
  return { correct:false, focus:wanted[mismatch], message:kind === "dictation"
    ? "Послушайте и сравните с образцом" : "Сравните с фразой из урока" };
}

export function gapParts(prompt = "") {
  const parts = prompt.split(/_{2,}/);
  return parts.length === 2 ? parts : null;
}
