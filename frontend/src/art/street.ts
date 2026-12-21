/** Side-view street scene (style 1). One drawn scene (Baker Street café) used as a template for every stop. */
import { parrotInner } from "./parrot";

const INK = "#161B3D";
const ol = (w = 3) => `stroke="${INK}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"`;
const rect = (x: number, y: number, w: number, h: number, fill: string, rx = 0, sw = 3) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" ${ol(sw)}/>`;

export interface StopStory {
  sign: string;
  en: string;
  ru: string;
  about: string;
  words: string[];
  drawn: boolean;
}

/** Copy for each London stop. Words come from the en-1 lessons in backend/app/course_en.py. */
export const STOPS: Record<string, StopStory> = {
  "en-1-story": { sign: "Heathrow", en: "Welcome to London!", ru: "Добро пожаловать в Лондон!", about: "Ты только прилетел. Послушай, как здороваются в кафе у выхода.", words: ["hello", "please"], drawn: false },
  "en-1-vocab": { sign: "Paddington", en: "Hello! Thank you!", ru: "Привет! Спасибо!", about: "Первые слова, без которых в Лондоне никуда.", words: ["hello", "thank you", "please", "goodbye"], drawn: false },
  "en-1-choice": { sign: "Hyde Park", en: "Tea or coffee?", ru: "Чай или кофе?", about: "Выбери правильное слово: кофе, вода, чай и вокзал.", words: ["coffee", "water", "tea"], drawn: false },
  "en-1-match": { sign: "Emma's Café", en: "What can I get you?", ru: "Что вам принести?", about: "Эмма ждёт у стойки. Собери пары слов, чтобы сделать заказ.", words: ["tea", "water", "thank you", "goodbye"], drawn: true },
  "en-1-build": { sign: "Oxford Circus", en: "Where is the station?", ru: "Где вокзал?", about: "Собери фразу из слов, чтобы спросить дорогу.", words: ["I'd like", "where is", "my name is"], drawn: false },
  "en-1-listen": { sign: "Piccadilly", en: "How much is it?", ru: "Сколько это стоит?", about: "Послушай город и выбери, что прозвучало.", words: ["good morning", "how much"], drawn: false },
  "en-1-speak": { sign: "Westminster", en: "A tea, please.", ru: "Чай, пожалуйста.", about: "Скажи вслух. Биг-Бен подождёт.", words: ["hello", "a tea, please", "thank you"], drawn: false },
  "en-1-sentences": { sign: "Borough Market", en: "I'm from Russia.", ru: "Я из России.", about: "Живые фразы для рынка: откуда ты и сколько стоит.", words: ["I'm from", "how much", "I don't understand"], drawn: false },
  "en-1-boss": { sign: "The Tower Pub", en: "Hello! What can I get you?", ru: "Привет! Что принести?", about: "Финал главы. Сделай заказ у стойки сам.", words: ["hello", "a tea, please", "thank you"], drawn: false },
};

export interface PersonSpec {
  skin: string;
  hair: string;
  shirt: string;
  apron: string;
  /** hat drawn on top of the head */
  hat?: "none" | "sombrero" | "fedora" | "barretina" | "flower";
  cup?: string;
}

export const EMMA: PersonSpec = { skin: "#F4B58C", hair: "#5A3425", shirt: "#fff", apron: "#79D13C", hat: "none", cup: "#fff" };

function hatSvg(kind: PersonSpec["hat"]) {
  switch (kind) {
    case "sombrero":
      return `<ellipse cx="0" cy="252" rx="58" ry="11" fill="#FFC22E" ${ol(3.2)}/><path d="M-26 252 C-26 218 26 218 26 252Z" fill="#FFC22E" ${ol(3.2)}/><path d="M-26 244 H26" stroke="#FF6159" stroke-width="6"/>`;
    case "fedora":
      return `<ellipse cx="0" cy="250" rx="44" ry="9" fill="#161B3D" ${ol(3)}/><path d="M-26 250 C-26 224 -14 220 0 224 C14 220 26 224 26 250Z" fill="#2F3A8F" ${ol(3)}/><path d="M-26 244 H26" stroke="#FF6159" stroke-width="6"/>`;
    case "barretina":
      return `<path d="M-30 252 C-34 230 -6 226 22 236 C46 240 52 262 44 274 C36 262 20 258 -30 262Z" fill="#FF6159" ${ol(3.2)}/><path d="M-32 256 H30" stroke="#C93A38" stroke-width="5" stroke-linecap="round"/>`;
    case "flower":
      return `<circle cx="22" cy="248" r="6" fill="#FFC22E" ${ol(2.2)}/><circle cx="31" cy="254" r="6" fill="#FF6159" ${ol(2.2)}/><circle cx="14" cy="255" r="6" fill="#fff" ${ol(2.2)}/><circle cx="23" cy="254" r="3" fill="#FFC22E"/>`;
    default:
      return "";
  }
}

function person(spec: PersonSpec = EMMA) {
  const { skin, hair, shirt, apron } = spec;
  const cup = spec.cup || "#fff";
  return `<g>
<circle cx="0" cy="236" r="15" fill="${hair}" ${ol(3)}/>
<path d="M-58 420 C-58 350 -34 326 0 326 C34 326 58 350 58 420Z" fill="${shirt}" ${ol(3.4)}/>
<path d="M-30 336 L-22 400 H22 L30 336 C20 346 -20 346 -30 336Z" fill="${apron}" ${ol(3)}/>
<path d="M-14 338 L-24 326 M14 338 L24 326" stroke="${apron}" stroke-width="5" stroke-linecap="round"/>
<rect x="-9" y="368" width="18" height="12" rx="3" fill="#161B3D" opacity=".18"/>
<rect x="-9" y="304" width="18" height="26" rx="6" fill="${skin}" ${ol(3)}/>
<path d="M44 352 C70 356 84 372 98 380" fill="none" stroke="${INK}" stroke-width="25" stroke-linecap="round"/>
<path d="M44 352 C70 356 84 372 98 380" fill="none" stroke="${shirt}" stroke-width="19" stroke-linecap="round"/>
<circle cx="101" cy="382" r="9" fill="${skin}" ${ol(2.6)}/>
<circle cx="-31" cy="284" r="7" fill="${skin}" ${ol(2.6)}/><circle cx="31" cy="284" r="7" fill="${skin}" ${ol(2.6)}/>
<ellipse cx="0" cy="276" rx="32" ry="35" fill="${skin}" ${ol(3.4)}/>
<path d="M-33 272 C-34 240 -10 236 6 240 C26 242 34 254 33 272 C24 262 14 256 -2 258 C-16 260 -26 264 -33 272Z" fill="${hair}" ${ol(3)}/>
<circle cx="-12" cy="282" r="3.6" fill="${INK}"/><circle cx="12" cy="282" r="3.6" fill="${INK}"/>
<circle cx="-11" cy="281" r="1.1" fill="#fff"/><circle cx="13" cy="281" r="1.1" fill="#fff"/>
<ellipse cx="-20" cy="294" rx="6" ry="4" fill="#FF8F86"/><ellipse cx="20" cy="294" rx="6" ry="4" fill="#FF8F86"/>
<path d="M-8 296 Q0 306 8 296" fill="none" stroke="${INK}" stroke-width="3" stroke-linecap="round"/>
<path d="M-17 272 q5 -4 10 0 M7 272 q5 -4 10 0" fill="none" stroke="${INK}" stroke-width="2.4" stroke-linecap="round" opacity=".7"/>
${hatSvg(spec.hat)}
<g transform="translate(101 360)"><path d="M-13 0 H13 L10 22 H-10Z" fill="${cup}" ${ol(3)}/><rect x="-12" y="7" width="24" height="5" fill="#FF6159"/>
<path d="M13 5 C22 5 22 15 12 15" fill="none" stroke="${INK}" stroke-width="3" stroke-linecap="round"/>
<path d="M-5 -6 q-4 -6 0 -12 M3 -6 q-4 -6 0 -12" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/></g></g>`;
}

/** Colours and extras for one city's street template. Defaults reproduce the London café. */
export interface StreetTheme {
  wall: string;
  base: string;
  awning: string;
  signText: string;
  counterTop: string;
  counterFront: string;
  counterTile: string;
  menu: string;
  person: PersonSpec;
  /** drawn inside the window (96x140 box, origin at its top-left) */
  windowArt?: string;
}
export const LONDON_STREET: StreetTheme = {
  wall: "#FFE29A", base: "#2E7BE0", awning: "#FF6159", signText: "#FFC22E",
  counterTop: "#B8704A", counterFront: "#FF8D7C", counterTile: "#FF6159", menu: "MENU", person: EMMA,
};

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** Scene SVG, viewBox 0 40 390 590 (sign at the top, floor at the bottom). */
export function streetSvg(story: StopStory, night: boolean, th: StreetTheme = LONDON_STREET) {
  const sky = night ? "#232B73" : "#7FC8F8";
  let s = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 40 390 590" preserveAspectRatio="xMidYMax slice" aria-hidden="true">`;
  s += `<rect x="0" y="0" width="390" height="640" fill="${sky}"/>`;
  s += night
    ? `<circle cx="318" cy="62" r="15" fill="#FFC22E"/><circle cx="326" cy="57" r="13" fill="${sky}"/>`
    : `<circle cx="318" cy="62" r="16" fill="#FFC22E" ${ol(3)}/>`;
  s += rect(-4, 150, 398, 330, th.wall, 0, 3.4) + rect(-4, 340, 398, 140, th.base, 0, 3.4);
  for (let x = 0; x < 400; x += 34) s += `<path d="M${x} 340 V480" stroke="${INK}" stroke-width="2" opacity=".5"/>`;
  s += rect(22, 176, 96, 140, night ? "#232B73" : "#BFE0FF", 6, 3.4);
  if (th.windowArt) s += `<clipPath id="win"><rect x="22" y="176" width="96" height="140" rx="6"/></clipPath><g clip-path="url(#win)" transform="translate(22 176)">${th.windowArt}</g>`;
  s += `<path d="M70 176 V316 M22 246 H118" stroke="${INK}" stroke-width="3"/>`;
  if (night) s += `<circle cx="96" cy="206" r="9" fill="#FFC22E"/><circle cx="96" cy="206" r="4" fill="#FFF0A0"/>`;
  s += rect(16, 306, 108, 12, "#B8704A", 3, 3);
  s += rect(292, 282, 84, 8, "#B8704A", 2, 2.6);
  [300, 316, 332, 352].forEach((x, i) => { s += rect(x, 270, 11, 12, i % 2 ? "#FF6159" : "#fff", 2, 2.2); });
  s += rect(290, 172, 88, 82, "#2B3A3A", 4, 3.4) + `<text x="334" y="194" font-family="Unbounded" font-size="11" font-weight="800" fill="#FFF5DE" text-anchor="middle">${esc(th.menu)}</text>`;
  s += `<path d="M300 206 h30 M300 218 h24 M300 230 h28 M336 206 h30 M336 218 h22 M336 230 h26" stroke="#FFF5DE" stroke-width="2.4" stroke-linecap="round" opacity=".8"/>`;
  // sign + awning
  const signSize = story.sign.length > 13 ? 18 : 22;
  s += rect(18, 84, 354, 40, INK, 8, 3.6) + `<text x="195" y="112" font-family="Unbounded" font-size="${signSize}" font-weight="800" fill="${th.signText}" text-anchor="middle">${esc(story.sign)}</text>`;
  s += `<path d="M-4 126 H394 L382 160 H8Z" fill="${th.awning}" ${ol(3.4)}/>`;
  for (let i = 1; i < 9; i += 2) { const x0 = -4 + i * 44.2; s += `<path d="M${x0} 126 h44.2 l-3 34 h-38Z" fill="#fff"/>`; }
  s += `<path d="M-4 126 H394 L382 160 H8Z" fill="none" ${ol(3.4)}/>`;
  // espresso machine, Emma, counter
  s += `<g transform="translate(300 0)">${rect(0, 330, 62, 62, "#C9D6FF", 6, 3.4)}${rect(8, 340, 46, 14, "#6877D6", 3, 2.4)}<rect x="22" y="362" width="18" height="30" rx="2" fill="${INK}"/>${rect(16, 372, 30, 10, "#fff", 2, 2.4)}<circle cx="12" cy="352" r="2.5" fill="#FFF0A0"/></g>`;
  s += `<g transform="translate(212 0)">${person(th.person)}</g>`;
  s += rect(-6, 400, 402, 14, th.counterTop, 4, 3.6) + rect(0, 414, 390, 92, th.counterFront, 0, 3.6);
  for (let x = 14; x < 390; x += 46) s += rect(x, 428, 34, 56, th.counterTile, 4, 2.6);
  s += `<rect x="0" y="506" width="390" height="140" fill="${INK}"/>`;
  for (let r = 0; r < 5; r++) for (let c = 0; c < 9; c++) if ((r + c) % 2) s += `<path d="M${c * 44 - 20 + r * 6} ${506 + r * 30} h44 l6 30 h-44Z" fill="#FFF5DE"/>`;
  s += `<path d="M-4 506 H394" stroke="${INK}" stroke-width="3.4"/>`;
  s += `<g transform="translate(6 258) scale(.5)">${parrotInner("point")}</g>`;
  // speech bubble from Emma
  const w = Math.max(story.en.length * 8.6, story.ru.length * 6.4) + 26;
  const bx = Math.min(372 - w, 118);
  s += `<g><rect x="${bx}" y="184" width="${w}" height="54" rx="18" fill="${INK}"/><rect x="${bx}" y="181" width="${w}" height="54" rx="18" fill="#fff" ${ol(3)}/>`;
  s += `<path d="M${bx + w - 52} 233 l10 14 l6 -14" fill="#fff" ${ol(3)}/><path d="M${bx + w - 54} 233 h24" stroke="#fff" stroke-width="4"/>`;
  s += `<text x="${bx + 13}" y="204" font-family="Unbounded" font-size="12.5" font-weight="800" fill="${INK}">${esc(story.en)}</text>`;
  s += `<text x="${bx + 13}" y="223" font-family="Onest" font-size="11" font-weight="700" fill="#6A6F95">${esc(story.ru)}</text></g>`;
  s += `</svg>`;
  return s;
}
