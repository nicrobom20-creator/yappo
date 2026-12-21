const GOOD = [
  "Да!",
  "Именно так",
  "Красиво",
  "Так держать",
  "Верно",
  "Звучит живо",
  "Отличный ход",
  "Ты в потоке",
];

const GENTLE = [
  "Почти",
  "Ещё раз, спокойно",
  "Я рядом",
  "Ничего, так учатся",
  "Давай мягче",
  "Чуть-чуть мимо",
];

const COMBO: Record<number, string> = {
  3: "Три подряд — город слушает",
  5: "Пять подряд. Это уже музыка",
  8: "Восемь. Ты ведёшь этот разговор",
};

function pick(list: string[]) {
  return list[Math.floor(Math.random() * list.length)] || list[0];
}

export function praiseLine(combo: number, name = "") {
  const who = name && name !== "Ученик" ? name : "";
  if (COMBO[combo]) return who ? `${COMBO[combo]}, ${who}` : COMBO[combo];
  const pool = who ? [`Так, ${who}`, `${who}, вот это звучит`, ...GOOD] : GOOD;
  return pick(pool);
}

export function gentleLine(name = "") {
  const who = name && name !== "Ученик" ? name : "";
  const pool = who ? [`Ничего, ${who}`, `Ещё раз, ${who}`, ...GENTLE] : GENTLE;
  return pick(pool);
}

export function resultLine(name = "") {
  const who = name && name !== "Ученик" ? name : "";
  const pool = who
    ? [`${who}, урок твой.`, `Я это запомню, ${who}.`, `Дальше будет чуть живее, ${who}.`]
    : ["Урок твой.", "Я это запомню.", "Дальше будет чуть живее."];
  return pick(pool);
}
