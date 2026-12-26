import type { WorldStop } from "./world";

// Each object previews the actual exercise, independently of lesson position.
const formats: Record<string, [string,string]> = {
  story: ["passport", "Разбери короткий диалог и выбери ответ."],
  vocabulary: ["map-book", "Изучи новые слова и проверь, что запомнилось."],
  choice: ["map-cards", "Выбери подходящий ответ по смыслу."],
  build: ["map-puzzle", "Собери фразу из слов."],
  match: ["map-puzzle", "Соедини слова с их переводом."],
  listen: ["map-headphones", "Послушай фразу и проверь, что удалось расслышать."],
  speak: ["map-mic", "Послушай пример и повтори фразу вслух."],
  conversation: ["map-backpack", "Подбери реплики для разговора."],
};
const stops: Record<string,string> = {
  gate:"passport", room:"map-cards", menu:"cup", train:"bus", class:"map-book",
  meeting:"map-headphones", job:"map-mic", weekend:"map-backpack",
};

export function lessonArt(stop: WorldStop) {
  const name = stop.id === "en-1-story" ? "cup"
    : stop.skill === "conversation" ? stops[stop.id.split("-").pop() || ""] || "map-backpack"
    : formats[stop.skill]?.[0] || "passport";
  return "/journey/" + name + ".webp";
}

export function lessonGoal(stop: WorldStop, fallback: string) {
  if (stop.id === "en-1-story") return "Поздоровайся и закажи кофе в кафе.";
  return formats[stop.skill]?.[1] || fallback;
}

export function shortCount(count: number) {
  // Truncate rather than round balances up at unit boundaries.
  if (count < 10000) return count.toLocaleString("ru-RU");
  const unit = count >= 1e6 ? 1e6 : 1e3;
  return (Math.floor(count * 10 / unit) / 10).toLocaleString("ru-RU") + (unit === 1e6 ? " млн" : " тыс.");
}
