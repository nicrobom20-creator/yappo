import type { Chapter, PathData, PathNode } from "../types";

export interface WorldStop {
  id: string;
  title: string;
  kind: PathNode["kind"];
  skill: string;
  status: PathNode["status"];
  lessonNumber: number;
  xp: number;
}

export interface WorldSection {
  id: string;
  index: number;
  title: string;
  cityKey: string;
  cityName: string;
  done: number;
  total: number;
  complete: boolean;
  unlocked: boolean;
  rewardTitle: string;
  rewardXp: number;
  doneStops: WorldStop[];
  current: WorldStop | null;
  locked: WorldStop[];
}

export interface CityDef {
  key: string;
  name: string;
  tz: string;
  /** Secret Premium city: shown as a lock with a teaser until the chapter is unlocked. */
  secret?: boolean;
  /** Server chapter ids that belong to this city, in course order. */
  chapters: string[];
}

/**
 * Chapter -> city table. One row per language, one entry per city, chapter ids in server order.
 * To add a city: append a CityDef here (and its map art in art/cities.ts, otherwise it gets the list view).
 * Chapters that are not listed (for example `es-life`) join the first city of the language.
 */
export const CITY_TABLE: Record<string, CityDef[]> = {
  en: [
    { key: "london", name: "Лондон", tz: "Europe/London", chapters: ["en-1"] },
    { key: "newyork", name: "Нью-Йорк", tz: "America/New_York", chapters: ["en-2"] },
    { key: "sydney", name: "Сидней", tz: "Australia/Sydney", chapters: ["en-3"] },
    { key: "rome", name: "Рим", tz: "Europe/Rome", secret: true, chapters: ["en-4"] },
    { key: "edinburgh", name: "Эдинбург", tz: "Europe/London", chapters: ["en-edinburgh-workshop"] },
  ],
  es: [
    { key: "madrid", name: "Мадрид", tz: "Europe/Madrid", chapters: ["es-1", "es-2", "es-3"] },
    { key: "mexico", name: "Мехико", tz: "America/Mexico_City", chapters: ["es-4"] },
    { key: "buenosaires", name: "Буэнос-Айрес", tz: "America/Argentina/Buenos_Aires", chapters: ["es-5"] },
    { key: "barcelona", name: "Барселона", tz: "Europe/Madrid", secret: true, chapters: ["es-6"] },
    { key: "seville", name: "Севилья", tz: "Europe/Madrid", chapters: ["es-seville-workshop"] },
  ],
  fr: [
    { key: "paris", name: "Париж", tz: "Europe/Paris", chapters: ["fr-1", "fr-2", "fr-3"] },
    { key: "montreal", name: "Монреаль", tz: "America/Toronto", chapters: ["fr-4"] },
    { key: "brussels", name: "Брюссель", tz: "Europe/Brussels", chapters: ["fr-5"] },
    { key: "nice", name: "Ницца", tz: "Europe/Paris", secret: true, chapters: ["fr-6"] },
    { key: "lyon", name: "Лион", tz: "Europe/Paris", chapters: ["fr-lyon-workshop"] },
  ],
  de: [
    { key: "berlin", name: "Берлин", tz: "Europe/Berlin", chapters: ["de-1", "de-2", "de-3"] },
    { key: "munich", name: "Мюнхен", tz: "Europe/Berlin", chapters: ["de-4"] },
    { key: "vienna", name: "Вена", tz: "Europe/Vienna", chapters: ["de-5"] },
    { key: "salzburg", name: "Зальцбург", tz: "Europe/Vienna", secret: true, chapters: ["de-6"] },
    { key: "hamburg", name: "Гамбург", tz: "Europe/Berlin", chapters: ["de-hamburg-workshop"] },
  ],
  it: [
    { key: "rome", name: "Рим", tz: "Europe/Rome", chapters: ["it-1", "it-2", "it-3"] },
    { key: "venice", name: "Венеция", tz: "Europe/Rome", chapters: ["it-venice-workshop"] },
  ],
  zh: [
    { key: "beijing", name: "Пекин", tz: "Asia/Shanghai", chapters: ["zh-1", "zh-2", "zh-3"] },
    { key: "shanghai", name: "Шанхай", tz: "Asia/Shanghai", chapters: ["zh-4"] },
    { key: "chengdu", name: "Чэнду", tz: "Asia/Shanghai", chapters: ["zh-5"] },
    { key: "hangzhou", name: "Ханчжоу", tz: "Asia/Shanghai", secret: true, chapters: ["zh-6"] },
    { key: "xian", name: "Сиань", tz: "Asia/Shanghai", chapters: ["zh-xian-workshop"] },
  ],
};

const FALLBACK_CITY: CityDef = { key: "world", name: "Город", tz: "UTC", chapters: [] };

export function citiesFor(language: string): CityDef[] {
  return CITY_TABLE[language] || [FALLBACK_CITY];
}

/** Extra bucket for the "Живые ситуации" chapter (`*-life`): the server gives it the city key `streets`. */
export const STREETS: CityDef = { key: "streets", name: "Живые ситуации", tz: "UTC", chapters: [] };

/**
 * The server sends `city` and `city_name` on every chapter; they win.
 * The table is only a fallback for an older server (and decides the order, the secret flag and the clock).
 */
export function cityOfChapter(language: string, chapter: Pick<Chapter, "id" | "city">): CityDef {
  const list = citiesFor(language);
  if (chapter.city === STREETS.key || chapter.id.endsWith("-life")) return STREETS;
  if (chapter.city) {
    const hit = list.find((city) => city.key === chapter.city);
    if (hit) return hit;
  }
  return list.find((city) => city.chapters.includes(chapter.id)) || list[0];
}

export function cityName(key: string): string {
  if (key === STREETS.key) return STREETS.name;
  for (const list of Object.values(CITY_TABLE)) {
    const hit = list.find((city) => city.key === key);
    if (hit) return hit.name;
  }
  return "Город";
}

export type CityState = "open" | "locked" | "soon";

export interface WorldCity {
  def: CityDef;
  chapters: Chapter[];
  state: CityState;
  done: number;
  total: number;
}

/**
 * Groups the server chapters into the cities of the language.
 * soon   - the server has no lessons for the city yet;
 * locked - secret Premium city the user has not opened;
 * open   - everything else.
 */
export function buildCities(language: string, chapters: Chapter[], premium: boolean): WorldCity[] {
  const result = [...citiesFor(language), ...(chapters.some((chapter) => cityOfChapter(language, chapter) === STREETS) ? [STREETS] : [])].map((def) => {
    const own = chapters.filter((chapter) => cityOfChapter(language, chapter) === def);
    const lessons = own.reduce((sum, chapter) => sum + chapter.nodes.length, 0);
    const done = own.reduce((sum, chapter) => sum + chapter.nodes.filter((node) => node.status === "done").length, 0);
    const gated = own.length > 0 ? own.every((chapter) => !chapter.unlocked && (chapter.premium || def.secret)) : !!def.secret && !premium;
    let state: CityState = "open";
    if (gated && !premium) state = "locked";
    else if (lessons === 0) state = "soon";
    return { def, chapters: own, state, done, total: lessons };
  });
  return result;
}

export function lessonHref(stop: Pick<WorldStop, "id" | "kind">): string {
  return stop.kind === "story" ? `/story/${stop.id}` : `/trial/${stop.id}`;
}

export function daysWord(count: number): string {
  const mod10 = count % 10;
  const mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) return "день";
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return "дня";
  return "дней";
}


const NEXT_DAY: Record<number, string> = {
  1: "один",
  2: "два",
  3: "три",
  4: "четыре",
  5: "пять",
  6: "шесть",
  7: "семь",
  8: "восемь",
  9: "девять",
  10: "десять",
};

/** Parrot line on the lesson-complete screen. */
export function completeBubble(streak: number): string {
  const next = Math.max(1, streak + 1);
  const label = NEXT_DAY[next] || String(next);
  if (streak <= 0) return `Продолжим завтра. Завтра — ${label}.`;
  if (streak === 1) return `Первый день! Завтра — ${label}.`;
  if (streak === 2) return `Второй день подряд! Завтра — ${label}.`;
  if (streak === 3) return `Три дня подряд! Завтра — ${label}.`;
  return `${streak} ${daysWord(streak)} подряд! Завтра — ${label}.`;
}

/** What the parrot says. Streak 3 uses the line from the approved screen. */
export function mascotBubble(streak: number, finished: number): string {
  if (finished <= 0) return "Первый урок. Я рядом.";
  if (streak === 3) return "Третий день подряд! Поехали?";
  if (streak === 2) return "Второй день подряд! Поехали?";
  if (streak > 3) return `${streak} ${daysWord(streak)} подряд! Поехали?`;
  if (streak <= 0) return "Давно не виделись. Продолжим?";
  return "Поехали?";
}

export function finishedCount(path: PathData | null): number {
  if (!path) return 0;
  return path.chapters.reduce(
    (sum, chapter) => sum + chapter.nodes.filter((node) => node.status === "done").length,
    0,
  );
}

function stopsOf(chapter: Chapter): WorldStop[] {
  return chapter.nodes.map((node, index) => ({
    id: node.id,
    title: node.title,
    kind: node.kind,
    skill: node.skill,
    status: node.status,
    lessonNumber: index + 1,
    xp: node.xp,
  }));
}

export function viewSection(chapter: Chapter, language: string): WorldSection {
  const stops = stopsOf(chapter);
  const key = cityOfChapter(language, chapter).key;
  return {
    id: chapter.id,
    index: chapter.index,
    title: chapter.title,
    cityKey: key,
    cityName: chapter.city_name || cityName(key),
    done: stops.filter((stop) => stop.status === "done").length,
    total: stops.length,
    complete: chapter.complete,
    unlocked: chapter.unlocked,
    rewardTitle: chapter.quest_title,
    rewardXp: chapter.reward_xp,
    doneStops: stops.filter((stop) => stop.status === "done"),
    current: stops.find((stop) => stop.status === "current") || null,
    locked: stops.filter((stop) => stop.status === "locked"),
  };
}

export function pickSectionId(chapters: Chapter[]): string {
  const open = chapters.find(ch => ch.unlocked && !ch.complete && !ch.id.endsWith("-workshop"))
    || chapters.find(ch => ch.unlocked && !ch.complete);
  return (open || [...chapters].reverse().find(ch => ch.unlocked) || chapters[0])?.id || "";
}
