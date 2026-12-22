// Written practice keeps accents and all words. Ignore case and end punctuation.
export function writingMatch(input: string, expected: string) {
  const clean = (s: string) => s.normalize("NFKC").replace(/[‘’]/gu, "'")
    .trim().replace(/[.!?。！？]+$/u, "").trim().replace(/\s+/gu, " ").toLowerCase();
  return !!clean(expected) && clean(input) === clean(expected);
}

export function gapParts(prompt = "") {
  const parts = prompt.split(/_{2,}/);
  return parts.length === 2 ? parts : null;
}
