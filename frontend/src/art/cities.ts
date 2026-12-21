/**
 * Spanish-language cities in the flat style: Madrid, Mexico City, Buenos Aires, Barcelona (secret).
 * Each city has 9 lesson slots; a chapter with N lessons uses N evenly spread slots (see placesFor).
 */
import { CAT_SVG, LONDON_CHAPTER, PLACES, STAMP_SVG, VIEW, londonLayers, londonClock } from "./london";
import { STOPS, LONDON_STREET } from "./street";
import { INK, circ, makeArt, nightTheme, ol, path, rect, story, win, cityClock, type CityArt, type CitySpec, type Place, type Theme } from "./citykit";

export { cityClock };

const V = { x: -34, y: 150, w: 458, h: 610 };
const slot = (city: string, i: number, name: string, es: string, x: number, y: number, lab: [number, number]): Place => ({ id: `${city}-${i}`, n: i + 1, name, en: es, x, y, lab });
const stamp = (id: string, x: number, y: number, msg: string) => ({ id, x, y, label: "Потерянная марка", svg: STAMP_SVG, msg });
const sun = "#FFC22E", coral = "#FF6159", lime = "#79D13C", milk = "#FFF5DE", sky = "#4FA3FF";
const colWin = (t: Theme) => (x: number, y: number, w = 5, h = 7, c = t.win) => win(x, y, w, h, c);
const cols = (x0: number, n: number, gap: number, y: number, h: number, c = "#fff") => Array.from({ length: n }, (_, i) => rect(x0 + i * gap, y, 4, h, c, 1, 1.8)).join("");

const day = (o: Partial<Theme> & Pick<Theme, "ground" | "blocks">): Theme => ({ road: milk, roadLine: "#D6C9A6", win: "#8FC6FF", winDim: "#7C8FD8", litRatio: 0.3, glowOp: 0, park: "#58C25B", water: sky, sand: "#FFE3A0", ...o });
const B = (top: string, front: string) => ({ top, front });

/* ------------------------------ MADRID ------------------------------ */
const madridPlaces = [
  slot("madrid", 0, "Аточа", "Atocha", 52, 690, [6, 28]),
  slot("madrid", 1, "Прадо", "Museo del Prado", 170, 640, [-6, 28]),
  slot("madrid", 2, "Ретиро", "El Retiro", 300, 640, [0, 28]),
  slot("madrid", 3, "Сибелес", "Cibeles", 236, 500, [-4, 28]),
  slot("madrid", 4, "Гран-Виа", "Gran Vía", 180, 440, [10, -30]),
  slot("madrid", 5, "Пуэрта-дель-Соль", "Puerta del Sol", 110, 490, [-6, 28]),
  slot("madrid", 6, "Плаза-Майор", "Plaza Mayor", 56, 420, [10, -30]),
  slot("madrid", 7, "Сан-Мигель", "Mercado San Miguel", 84, 350, [14, -30]),
  slot("madrid", 8, "Королевский дворец", "Palacio Real", 160, 300, [0, -30]),
];
const madrid: CitySpec = {
  key: "madrid", name: "Мадрид", tz: "Europe/Madrid", seed: 21, view: V, places: madridPlaces,
  day: day({ ground: "#FFD9A8", blocks: [B("#FFF5DE", "#F4D9A0"), B("#FF8D7C", "#E5564D"), B("#FFD86A", "#F0A81C"), B("#FFF5DE", "#F4D9A0"), B("#FFE3A0", "#E8B964")], winDim: "#C99A6A" }),
  night: nightTheme("#3B3182"),
  water: [],
  parks: [
    { pts: [[255, 520], [330, 500], [400, 520], [415, 620], [392, 700], [300, 722], [250, 670], [244, 580]], label: { x: 332, y: 722, t: "ПАРК РЕТИРО" }, lake: { cx: 346, cy: 584, rx: 32, ry: 13, rot: -10 } },
    { pts: [[196, 262], [250, 252], [264, 290], [222, 312], [190, 296]], label: { x: 228, y: 330, t: "САБАТИНИ" } },
  ],
  roads: [
    { pts: [[196, 770], [202, 700], [214, 620], [226, 540], [232, 470], [240, 400], [250, 300], [262, 200]], w: 13 },
    { pts: [[-40, 330], [40, 360], [110, 400], [180, 440], [232, 470]], w: 13 },
    { pts: [[232, 470], [300, 462], [380, 440], [460, 420]], w: 11 },
    { pts: [[110, 490], [80, 450], [56, 420], [10, 400], [-40, 396]], w: 10 },
    { pts: [[110, 490], [150, 468], [180, 440]], w: 9 },
    { pts: [[52, 690], [110, 672], [170, 650], [200, 640]], w: 10 },
    { pts: [[56, 420], [70, 380], [84, 350], [100, 330], [160, 300], [240, 280], [330, 270], [460, 262]], w: 10 },
    { pts: [[-40, 580], [40, 570], [110, 560], [196, 556]], w: 9 },
  ],
  labels: [{ x: 88, y: 380, a: 30, t: "GRAN VÍA" }, { x: 207, y: 590, a: 90, t: "PASEO DEL PRADO" }, { x: 346, y: 454, a: -9, t: "C. DE ALCALÁ" }, { x: 20, y: 408, a: -8, t: "C. MAYOR" }],
  decor: [["atocha", 92, 708, 1], ["prado", 118, 668, 1], ["monument", 352, 640, 0.9], ["cristal", 284, 700, 0.85], ["cibeles", 272, 520, 1], ["metropolis", 214, 462, 1], ["solClock", 146, 510, 1], ["plazaMayor", 88, 446, 0.9], ["mercado", 122, 372, 0.9], ["palace", 200, 332, 0.85], ["bearTree", 70, 500, 0.9]],
  landmarks: (t) => {
    const w = colWin(t);
    return {
      atocha: () => rect(-34, -22, 68, 22, "#E5564D", 2, 2.8) + path("M-34 -22 C-30 -44 30 -44 34 -22Z", "#CFE8FF", 2.8) + `<path d="M-18 -22 V-38 M0 -22 V-42 M18 -22 V-38" stroke="${INK}" stroke-width="1.4"/>` + rect(24, -50, 9, 28, "#FFE3A0", 1, 2.2) + circ(28.5, -44, 3, "#fff", 1.6) + w(-26, -14, 6, 10) + w(-3, -14, 6, 10) + w(18, -14, 6, 10),
      prado: () => rect(-34, -16, 68, 16, "#FFE3A0", 2, 2.8) + path("M-24 -16 L0 -34 L24 -16Z", milk, 2.6) + cols(-26, 7, 9, -16, 16) + rect(-36, -3, 72, 4, "#F0A81C", 1, 2),
      monument: () => rect(-30, -8, 60, 8, "#fff", 1, 2.4) + cols(-24, 6, 9.5, -22, 14) + rect(-28, -26, 56, 5, "#fff", 1, 2.2) + rect(-4, -48, 8, 22, "#FFE3A0", 1, 2.2) + circ(0, -52, 4, sun, 2),
      cristal: () => rect(-24, -14, 48, 14, "#CFE8FF", 2, 2.6) + path("M-18 -14 C-18 -38 18 -38 18 -14Z", "#E8F4FF", 2.6) + `<path d="M-8 -14 V-30 M0 -14 V-34 M8 -14 V-30 M-24 -7 H24" stroke="${INK}" stroke-width="1.4" opacity=".6"/>`,
      cibeles: () => `<ellipse cx="0" cy="-3" rx="24" ry="8" fill="${t.water}" ${ol(2.6)}/>` + rect(-8, -14, 16, 12, "#F4E2B4", 1, 2.4) + rect(-4, -30, 8, 16, "#fff", 1, 2.2) + circ(0, -34, 5, sun, 2) + `<path d="M-14 -4 q-4 -10 -8 -12 M14 -4 q4 -10 8 -12" stroke="#CFE8FF" stroke-width="2.4" fill="none" stroke-linecap="round"/>`,
      metropolis: () => rect(-14, -50, 28, 50, "#F4E2B4", 2, 3) + rect(-17, -24, 34, 4, "#E8B964", 1, 2) + path("M-12 -50 C-12 -68 12 -68 12 -50Z", "#2E7BE0", 2.8) + circ(0, -73, 3.4, sun, 2) + path("M-6 -70 l-8 -4 l8 -2 M6 -70 l8 -4 l-8 -2", sun, 1.6) + [-9, 3].map((x) => [-42, -32, -14, -4].map((y) => w(x, y, 5, 7)).join("")).join(""),
      solClock: () => rect(-30, -26, 60, 26, "#FFE3A0", 2, 3) + rect(-32, -32, 64, 6, coral, 1, 2.4) + rect(-9, -56, 18, 26, "#FFE3A0", 1, 2.6) + path("M-11 -56 L0 -70 L11 -56Z", "#2E7BE0", 2.6) + circ(0, -45, 6.4, "#fff", 2.2) + `<path d="M0 -45 V-49 M0 -45 l3 2" stroke="${INK}" stroke-width="1.6" stroke-linecap="round"/>` + [-24, -14, 8, 18].map((x) => w(x, -20, 5, 9)).join(""),
      plazaMayor: () => rect(-30, -20, 60, 20, coral, 2, 2.8) + rect(-34, -34, 12, 14, "#C93A38", 1, 2.4) + rect(22, -34, 12, 14, "#C93A38", 1, 2.4) + path("M-34 -34 L-28 -42 L-22 -34Z M22 -34 L28 -42 L34 -34Z", "#2F3A8F", 2) + Array.from({ length: 6 }, (_, i) => `<path d="M${-24 + i * 9} -2 v-9 a3 3 0 0 1 6 0 v9" fill="${INK}" opacity=".55"/>`).join(""),
      mercado: () => rect(-26, -18, 52, 18, "#4FA52B", 2, 2.8) + path("M-28 -18 C-26 -34 26 -34 28 -18Z", "#CFE8FF", 2.6) + [-16, -6, 6, 16].map((x) => `<path d="M${x} -18 V-4" stroke="${INK}" stroke-width="1.6"/>`).join("") + `<path d="M-26 -24 H26" stroke="${INK}" stroke-width="1.4" opacity=".5"/>`,
      palace: () => rect(-36, -24, 72, 24, "#fff", 2, 2.8) + rect(-40, -30, 16, 30, "#fff", 2, 2.6) + rect(24, -30, 16, 30, "#fff", 2, 2.6) + path("M-40 -30 L-32 -38 L-24 -30Z M24 -30 L32 -38 L40 -30Z", "#2E7BE0", 2.2) + [-16, -6, 6, 16].map((x) => rect(x - 2.5, -17, 5, 10, "#BFE0FF", 1, 1.6)).join("") + `<path d="M-24 -26 H24" stroke="${INK}" stroke-width="1.4" stroke-dasharray="3 2"/>`,
      bearTree: () => rect(-1.6, -8, 3.2, 9, "#6B3F2A", 1, 1.6) + circ(0, -16, 10, "#4FB02F", 2.4) + `<g transform="translate(14 0)">${path("M-6 0 C-6 -10 6 -10 6 0Z", "#B8704A", 2)}${circ(-2, -12, 3, "#B8704A", 1.8)}</g>`,
    };
  },
  trees: [[270, 560, 0], [300, 545, 1], [345, 540, 0], [380, 560, 1], [372, 640, 0], [346, 676, 1], [262, 640, 0], [392, 600, 1], [320, 696, 0], [258, 600, 1], [214, 280, 1], [234, 296, 0], [30, 560, 0], [150, 566, 1]],
  lamps: [[150, 420], [200, 468], [255, 420], [60, 400], [100, 470], [196, 610], [218, 540], [330, 450]],
  finds: [
    { id: "churro", x: 28, y: 470, label: "Чурро", svg: `<g transform="rotate(-24)">${rect(-12, -3.5, 24, 7, "#E8B964", 3.5, 2)}<path d="M-8 -3 v6 M-2 -3 v6 M4 -3 v6" stroke="#C98A2C" stroke-width="1.2"/></g><circle cx="-6" cy="-9" r="1.4" fill="#fff"/><circle cx="4" cy="-11" r="1.4" fill="#fff"/>`, msg: "Нашёл чурро! Ещё тёплый." },
    stamp("stamp", 330, 612, "Нашёл марку! Положим её в паспорт."),
  ],
  stories: [
    story("Estación de Atocha", "¡Bienvenido a Madrid!", "Добро пожаловать в Мадрид!", "Ты только приехал. Лусия ждёт тебя у выхода с вокзала.", ["hola", "gracias", "por favor"]),
    story("Museo del Prado", "¿Dónde está el museo?", "Где музей?", "Спроси дорогу к картинам Веласкеса.", ["dónde está", "a la derecha", "recto"]),
    story("Parque del Retiro", "Un café, por favor.", "Кофе, пожалуйста.", "Сядь у пруда и закажи что-нибудь у лодочной стойки.", ["un café", "agua", "la cuenta"]),
    story("Plaza de Cibeles", "¿Qué hora es?", "Который час?", "Фонтан Сибелес, лучшее место встречи в городе.", ["qué hora es", "mañana", "tarde"]),
    story("Gran Vía", "¿Cuánto cuesta?", "Сколько стоит?", "Главная улица: витрины, кино и очень много людей.", ["cuánto cuesta", "caro", "barato"]),
    story("Puerta del Sol", "Me llamo Daniil.", "Меня зовут Даниил.", "Нулевой километр Испании. Здесь все знакомятся.", ["me llamo", "mucho gusto", "soy de"]),
    story("Plaza Mayor", "Una mesa para dos.", "Столик на двоих.", "Красные фасады, арки и столики под открытым небом.", ["una mesa", "para dos", "el menú"]),
    story("Mercado San Miguel", "Quiero una tapa.", "Хочу тапас.", "Рынок, где всё пробуют стоя. Закажи, не спеша.", ["quiero", "una tapa", "jamón"]),
    story("Palacio Real", "Hasta luego, Madrid.", "До встречи, Мадрид.", "Финал маршрута у дворца. Покажи всё, что выучил.", ["hasta luego", "adiós", "buenas noches"]),
  ],
  street: {
    wall: "#FFD9A8", base: "#E5564D", awning: "#2E7BE0", signText: sun, counterTop: "#B8704A", counterFront: "#FFE3A0", counterTile: "#E8B964", menu: "CARTA",
    person: { skin: "#F4B58C", hair: "#2B1B14", shirt: "#fff", apron: "#E5564D", hat: "none", cup: "#FFE3A0" },
    windowArt: `${rect(34, 60, 30, 80, "#FFE3A0", 0, 2.4)}${rect(30, 54, 38, 8, coral, 0, 2.2)}${rect(42, 20, 14, 36, "#FFE3A0", 0, 2.4)}<path d="M40 20 L49 6 L58 20Z" fill="#2E7BE0" stroke="${INK}" stroke-width="2.4"/>${circ(49, 32, 5, "#fff", 2)}`,
  },
  voice: { name: "Лусия", es: "¿Qué te pongo, guapo?", ru: "Что тебе подать?" },
};

/* ------------------------------ MEXICO CITY ------------------------------ */
const mexicoPlaces = [
  slot("mexico", 0, "Чапультепек", "Chapultepec", 62, 330, [8, 30]),
  slot("mexico", 1, "Ангел", "Ángel de la Independencia", 135, 410, [-14, -30]),
  slot("mexico", 2, "Беллас-Артес", "Bellas Artes", 200, 455, [-26, 28]),
  slot("mexico", 3, "Сокало", "El Zócalo", 290, 525, [0, 30]),
  slot("mexico", 4, "Ла-Мерсед", "La Merced", 340, 590, [-8, 28]),
  slot("mexico", 5, "Койоакан", "Coyoacán", 170, 610, [0, 28]),
  slot("mexico", 6, "Синий дом", "La Casa Azul", 90, 650, [4, -30]),
  slot("mexico", 7, "Шочимилько", "Xochimilco", 226, 712, [-20, -30]),
  slot("mexico", 8, "Трахинеры", "Las trajineras", 350, 696, [-10, -30]),
];
const mexico: CitySpec = {
  key: "mexico", name: "Мехико", tz: "America/Mexico_City", seed: 33, view: V, places: mexicoPlaces,
  day: day({ ground: "#D9F5A8", blocks: [B("#FF8D7C", "#E5564D"), B("#FFD86A", "#F0A81C"), B("#8C9AE6", "#5D6CC9"), B("#B8F07A", "#79D13C"), B(milk, "#F4E2B4"), B("#FFB3C7", "#F0709A")], park: "#4FB02F", water: "#3FC1B0", road: "#FFF5DE" }),
  night: nightTheme("#2B3F8A", { water: "#2E9C93" }),
  water: [{ kind: "river", pts: [[150, 770], [210, 724], [270, 716], [330, 694], [400, 704], [460, 692]], w: 30 }, { kind: "river", pts: [[296, 720], [304, 770]], w: 20 }],
  parks: [{ pts: [[-30, 240], [90, 222], [142, 268], [132, 336], [66, 376], [-30, 366]], label: { x: 40, y: 262, t: "ЧАПУЛЬТЕПЕК" }, lake: { cx: 24, cy: 318, rx: 24, ry: 11 } }],
  roads: [
    { pts: [[40, 350], [135, 410], [200, 455], [262, 520]], w: 13 },
    { pts: [[220, 300], [226, 400], [236, 500], [222, 600], [180, 700], [150, 770]], w: 12 },
    { pts: [[90, 650], [170, 612], [260, 592], [340, 590], [440, 580]], w: 11 },
    { pts: [[262, 520], [330, 520], [440, 510]], w: 10 },
    { pts: [[-40, 520], [60, 520], [140, 450]], w: 9 },
    { pts: [[290, 525], [300, 440], [310, 330], [320, 260]], w: 9 },
  ],
  labels: [{ x: 90, y: 392, a: 28, t: "PASEO DE LA REFORMA" }, { x: 318, y: 514, a: 0, t: "5 DE MAYO" }, { x: 254, y: 640, a: 80, t: "INSURGENTES" }],
  extraGround: (t) => `<rect x="282" y="486" width="86" height="64" rx="4" fill="${t.road}" ${ol(3)}/><path d="M290 518 H360 M326 494 V542" stroke="${t.roadLine}" stroke-width="1.4" stroke-dasharray="4 4"/>` +
    [[236, 748], [276, 756], [356, 744], [396, 740]].map(([x, y]) => `<rect x="${x}" y="${y}" width="30" height="16" fill="#79D13C" ${ol(2.4)}/>`).join(""),
  decor: [["castle", 100, 338, 1], ["angel", 156, 432, 1], ["bellas", 232, 470, 0.95], ["cathedral", 292, 498, 1], ["palacioNac", 352, 548, 0.9], ["flag", 330, 530, 1], ["merced", 372, 612, 0.9], ["church", 204, 628, 0.95], ["casaAzul", 116, 668, 1], ["trajinera", 262, 706, 1], ["trajinera2", 380, 700, 1], ["trajinera", 232, 744, 0.9], ["volcano", 352, 330, 1.3], ["agave", 30, 570, 1], ["agave", 372, 470, 1]],
  landmarks: (t) => {
    const w = colWin(t);
    const trajinera = (c: string, c2: string) => () => `<path d="M-22 0 L22 0 L28 -8 L-28 -8Z" fill="${c}" ${ol(2.4)}/>` + rect(-16, -22, 3, 14, "#6B3F2A", 1, 1.4) + rect(13, -22, 3, 14, "#6B3F2A", 1, 1.4) + `<path d="M-18 -22 C-10 -34 10 -34 18 -22Z" fill="${c2}" ${ol(2.4)}/>` + [-8, 0, 8].map((x, i) => circ(x, -25, 3, i % 2 ? sun : coral, 1.6)).join("") + rect(-8, -14, 16, 6, "#fff", 1, 1.6);
    return {
      castle: () => `<ellipse cx="0" cy="0" rx="34" ry="10" fill="#79D13C" ${ol(2.8)}/>` + rect(-22, -24, 44, 22, "#FFE3A0", 2, 2.8) + rect(-26, -34, 12, 14, "#FFE3A0", 1, 2.4) + rect(14, -34, 12, 14, "#FFE3A0", 1, 2.4) + path("M-28 -34 L-20 -42 L-12 -34Z M12 -34 L20 -42 L28 -34Z", coral, 2) + w(-6, -18, 5, 9) + w(2, -18, 5, 9),
      angel: () => rect(-16, -8, 32, 8, "#F4E2B4", 1, 2.4) + rect(-10, -14, 20, 6, "#F4E2B4", 1, 2.2) + rect(-3.5, -58, 7, 44, "#FFF5DE", 1, 2.4) + path("M-8 -62 C-3 -72 3 -72 8 -62 L0 -58Z", sun, 2.2) + path("M-14 -66 C-8 -74 -4 -66 0 -62 C4 -66 8 -74 14 -66 C8 -62 4 -62 0 -58 C-4 -62 -8 -62 -14 -66Z", sun, 1.8),
      bellas: () => rect(-30, -16, 60, 16, "#fff", 2, 2.8) + path("M-16 -16 C-16 -40 16 -40 16 -16Z", sun, 2.8) + cols(-26, 7, 8.8, -16, 14, "#F4E2B4"),
      cathedral: () => rect(-32, -22, 64, 22, "#E8D3B0", 2, 2.8) + rect(-34, -46, 16, 26, "#E8D3B0", 1, 2.6) + rect(18, -46, 16, 26, "#E8D3B0", 1, 2.6) + path("M-36 -46 L-26 -58 L-16 -46Z M16 -46 L26 -58 L36 -46Z", "#3FC1B0", 2.4) + path("M-9 -22 C-9 -42 9 -42 9 -22Z", "#3FC1B0", 2.6) + path("M-8 -14 a8 8 0 0 1 16 0z", INK, 1),
      palacioNac: () => rect(-38, -20, 76, 20, "#E5564D", 2, 2.8) + [-30, -18, -6, 6, 18, 30].map((x) => w(x - 2.5, -14, 5, 8, "#FFE3A0")).join("") + rect(-4, -26, 8, 6, "#E5564D", 1, 2.2) + circ(0, -30, 3, sun, 1.8),
      flag: () => rect(-1.5, -52, 3, 52, "#6A6F95", 1, 1.8) + rect(1.5, -52, 9, 12, lime, 0, 1.6) + rect(10.5, -52, 9, 12, "#fff", 0, 1.6) + rect(19.5, -52, 9, 12, coral, 0, 1.6),
      merced: () => rect(-24, -18, 48, 18, "#FFD86A", 2, 2.8) + [-18, -6, 6, 18].map((x, i) => rect(x - 4, -14, 8, 10, [coral, "#fff", lime, coral][i], 1, 1.8)).join("") + path("M-28 -18 H28 L22 -26 H-22Z", "#2E7BE0", 2.2),
      church: () => rect(-24, -20, 48, 20, "#FFE3A0", 2, 2.8) + rect(-22, -44, 12, 26, "#FFE3A0", 1, 2.4) + rect(10, -44, 12, 26, "#FFE3A0", 1, 2.4) + path("M-24 -44 L-16 -54 L-8 -44Z M8 -44 L16 -54 L24 -44Z", coral, 2) + circ(-16, -36, 3, "#fff", 1.6) + circ(16, -36, 3, "#fff", 1.6) + path("M-5 0 V-10 a5 5 0 0 1 10 0 V0Z", "#8E3B5C", 2),
      casaAzul: () => rect(-22, -30, 44, 30, "#2E7BE0", 2, 3) + w(-16, -22, 8, 10, "#FFE3A0") + w(8, -22, 8, 10, "#FFE3A0") + rect(-5, -16, 10, 16, sun, 1, 2) + circ(-24, -4, 5, lime, 1.8) + circ(24, -4, 5, lime, 1.8) + circ(-24, -9, 3, coral, 1.4) + circ(24, -9, 3, coral, 1.4),
      trajinera: trajinera(coral, "#FFD86A"),
      trajinera2: trajinera("#2E7BE0", lime),
      volcano: () => path("M-40 0 L-8 -36 L-3 -40 L4 -38 L10 -34 L40 0Z", "#8C9AE6", 2.6) + path("M-8 -36 L-3 -40 L4 -38 L10 -34 L6 -28 L2 -32 L-3 -27 L-6 -31Z", "#fff", 1.8),
      agave: () => [-1, 0, 1].map((d) => path(`M0 0 C${d * 8} -8 ${d * 10} -14 ${d * 5} -20 C${d * 2} -12 ${d * 1} -6 0 0Z`, "#4FB02F", 1.8)).join(""),
    };
  },
  trees: [[20, 270, 0], [60, 258, 1], [100, 290, 0], [108, 330, 1], [30, 350, 0], [250, 420, 2], [270, 470, 2], [200, 560, 2], [120, 560, 2], [330, 480, 2], [60, 590, 0]],
  lamps: [[150, 400], [215, 450], [270, 500], [330, 580], [180, 600], [228, 520], [100, 640]],
  finds: [
    { id: "axolotl", x: 322, y: 727, label: "Аксолотль", svg: `<g>${path("M-9 0 C-9 -8 9 -8 9 0 C9 6 -9 6 -9 0Z", "#FFB3C7", 2)}<path d="M-9 -3 l-6 -5 M-9 0 l-7 0 M9 -3 l6 -5 M9 0 l7 0" stroke="${coral}" stroke-width="2.4" stroke-linecap="round"/><circle cx="-3" cy="-1" r="1.1" fill="${INK}"/><circle cx="3" cy="-1" r="1.1" fill="${INK}"/></g>`, msg: "Нашёл аксолотля! Он живёт только в каналах Шочимилько." },
    stamp("stamp", 60, 300, "Нашёл марку! Положим её в паспорт."),
  ],
  stories: [
    story("Bosque de Chapultepec", "¡Bienvenido a México!", "Добро пожаловать в Мексику!", "Роса ждёт у замка на холме. Начни с приветствия.", ["hola", "buenos días", "gracias"]),
    story("Ángel de la Independencia", "¿Dónde está el Ángel?", "Где Ангел?", "Колонна на Реформе. Спроси, как пройти.", ["dónde está", "derecha", "izquierda"]),
    story("Palacio de Bellas Artes", "Dos boletos, por favor.", "Два билета, пожалуйста.", "Мраморный дворец с золотым куполом.", ["un boleto", "dos", "por favor"]),
    story("El Zócalo", "¡Qué grande es la plaza!", "Какая большая площадь!", "Флаг, собор и тысячи людей. Сердце города.", ["grande", "la plaza", "mucha gente"]),
    story("Mercado de La Merced", "¿Cuánto cuestan los tacos?", "Сколько стоят тако?", "Фрукты, специи и торг. Всё, что нужно для рынка.", ["cuánto cuesta", "tacos", "un kilo"]),
    story("Coyoacán", "Un café de olla, por favor.", "Кофе по-деревенски, пожалуйста.", "Тихая площадь, церковь и уличные лотки.", ["un café", "la mesa", "la cuenta"]),
    story("La Casa Azul", "Me llamo Daniil.", "Меня зовут Даниил.", "Синий дом Фриды. Представься гиду.", ["me llamo", "mucho gusto", "soy de Rusia"]),
    story("Xochimilco", "Quiero una trajinera.", "Хочу лодку.", "Каналы, цветы и лодки. Договорись о цене.", ["quiero", "por una hora", "cuánto"]),
    story("Las trajineras", "¡Salud y buen viaje!", "Будем здоровы и в добрый путь!", "Финал: музыка, лодка и вся твоя лексика.", ["salud", "gracias", "hasta pronto"]),
  ],
  street: {
    wall: "#FFD1CC", base: lime, awning: "#2E7BE0", signText: sun, counterTop: "#B8704A", counterFront: "#FFD86A", counterTile: coral, menu: "MENÚ",
    person: { skin: "#D99A6C", hair: "#2B1B14", shirt: "#FF8D7C", apron: "#2E7BE0", hat: "flower", cup: "#fff" },
    windowArt: `<path d="M8 140 L48 54 L88 140Z" fill="#8C9AE6" stroke="${INK}" stroke-width="2.4"/><path d="M38 76 L48 54 L58 76 L52 72 L48 80 L44 72Z" fill="#fff" stroke="${INK}" stroke-width="2"/>`,
  },
  voice: { name: "Роса", es: "¡Órale, amigo!", ru: "Ну давай, друг!" },
};

/* ------------------------------ BUENOS AIRES ------------------------------ */
const baPlaces = [
  slot("buenosaires", 0, "Реколета", "Recoleta", 60, 340, [8, 30]),
  slot("buenosaires", 1, "Палермо", "Palermo", 150, 310, [0, -30]),
  slot("buenosaires", 2, "Обелиск", "El Obelisco", 204, 420, [-30, 30]),
  slot("buenosaires", 3, "Театр Колон", "Teatro Colón", 120, 480, [0, 30]),
  slot("buenosaires", 4, "Площадь Мая", "Plaza de Mayo", 290, 440, [-10, -30]),
  slot("buenosaires", 5, "Сан-Тельмо", "San Telmo", 225, 575, [-6, 30]),
  slot("buenosaires", 6, "Милонга (танго)", "La milonga", 110, 625, [0, 30]),
  slot("buenosaires", 7, "Каминито", "Caminito", 262, 665, [-18, 30]),
  slot("buenosaires", 8, "Ла-Бока", "La Boca", 340, 700, [-14, -30]),
];
const ba: CitySpec = {
  key: "buenosaires", name: "Буэнос-Айрес", tz: "America/Argentina/Buenos_Aires", seed: 47, view: V, places: baPlaces,
  day: day({ ground: "#D8E4FF", blocks: [B("#fff", "#DDE4FF"), B("#8C9AE6", "#5D6CC9"), B("#FFD86A", "#F0A81C"), B("#FF8D7C", "#E5564D"), B("#fff", "#DDE4FF")], water: "#6FB6FF", park: "#58C25B" }),
  night: nightTheme("#2F3A8F"),
  water: [
    { kind: "sea", pts: [[470, 300], [392, 330], [366, 400], [372, 470], [400, 520], [470, 540]], label: { x: 392, y: 430, t: "РИО-ДЕ-ЛА-ПЛАТА", a: 84 } },
    { kind: "river", pts: [[240, 780], [300, 748], [360, 738], [450, 716]], w: 24, label: { x: 330, y: 770, t: "RIACHUELO" } },
  ],
  parks: [{ pts: [[-30, 236], [110, 226], [196, 252], [176, 318], [100, 366], [-30, 358]], label: { x: 70, y: 266, t: "ПАЛЕРМО" } }],
  roads: [
    { pts: [[196, 200], [200, 300], [204, 400], [206, 500], [204, 600], [200, 700], [196, 780]], w: 24 },
    { pts: [[-40, 420], [60, 424], [150, 420], [204, 420], [300, 416], [370, 410]], w: 11 },
    { pts: [[204, 440], [250, 450], [290, 440], [350, 430]], w: 11 },
    { pts: [[290, 470], [270, 520], [240, 560], [200, 596]], w: 10 },
    { pts: [[-40, 640], [60, 632], [120, 626], [200, 606], [300, 600], [350, 590]], w: 10 },
    { pts: [[-40, 500], [60, 490], [120, 480], [200, 478]], w: 9 },
    { pts: [[210, 700], [262, 665], [320, 690], [340, 700]], w: 9 },
  ],
  labels: [{ x: 160, y: 412, a: 0, t: "CALLE CORRIENTES" }, { x: 192, y: 640, a: 90, t: "AV. 9 DE JULIO" }, { x: 252, y: 548, a: -50, t: "DEFENSA" }],
  extraGround: (t) => `<rect x="262" y="414" width="62" height="52" rx="4" fill="${t.road}" ${ol(3)}/>` + Array.from({ length: 5 }, (_, i) => `<path d="M${200 + i * 0} ${0}" />`).join("") + [[236, 548], [250, 566], [264, 584]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="2" fill="${t.roadLine}"/>`).join(""),
  decor: [["recoleta", 92, 356, 1], ["rosas", 176, 316, 1], ["obelisco", 236, 438, 1.1], ["colon", 152, 500, 0.95], ["casaRosada", 322, 456, 0.95], ["santelmo", 256, 592, 0.95], ["tango", 140, 640, 1], ["boca", 232, 688, 0.9], ["boca2", 294, 684, 0.9], ["bombonera", 372, 722, 0.95], ["bocaRow", 308, 650, 0.8]],
  landmarks: (t) => {
    const w = colWin(t);
    const house = (c: string, c2: string, rc: string) => () => rect(-12, -24, 24, 24, c, 1, 2.6) + path("M-14 -24 H14 L10 -32 H-10Z", rc, 2.2) + w(-8, -18, 5, 7, c2) + w(3, -18, 5, 7, c2) + rect(-3, -10, 6, 10, "#fff", 1, 1.6);
    return {
      recoleta: () => rect(-24, -16, 48, 16, "#F4E2B4", 1, 2.6) + path("M-24 -16 L0 -34 L24 -16Z", "#E8D3B0", 2.6) + rect(-1.5, -46, 3, 14, INK, 1, 1.4) + `<path d="M-6 -41 H6" stroke="${INK}" stroke-width="3"/>` + cols(-16, 5, 8, -14, 12, "#fff"),
      rosas: () => [[-10, -6], [4, -10], [12, -2], [-2, 0]].map(([x, y], i) => circ(x, y, 4.5, [coral, "#FF8FB3", sun, "#fff"][i], 1.8)).join("") + path("M-14 2 C-8 -4 8 -4 14 2", "none", 1.6),
      obelisco: () => rect(-9, -4, 18, 4, "#F4E2B4", 1, 2.2) + path("M-5 -4 L-3.5 -76 L0 -84 L3.5 -76 L5 -4Z", "#fff", 2.6) + `<path d="M0 -70 V-14" stroke="${INK}" stroke-width="1.2" opacity=".35"/>`,
      colon: () => rect(-30, -26, 60, 26, "#F4E2B4", 2, 2.8) + path("M-30 -26 L0 -40 L30 -26Z", "#E5564D", 2.6) + cols(-24, 7, 8.2, -24, 22, "#fff") + rect(-5, -12, 10, 12, INK, 2, 1.6),
      casaRosada: () => rect(-36, -22, 72, 22, "#FF9FB8", 2, 2.8) + rect(-10, -34, 20, 12, "#FF9FB8", 1, 2.6) + path("M-12 -34 L0 -42 L12 -34Z", "#fff", 2.2) + [-28, -18, 8, 20].map((x) => w(x, -16, 5, 9, "#fff")).join("") + rect(-4, -14, 8, 14, "#fff", 2, 1.8) + rect(-30, -26, 60, 4, "#fff", 0, 1.8),
      santelmo: () => rect(-26, -20, 52, 20, "#E8C79A", 2, 2.8) + path("M-28 -20 C-28 -32 28 -32 28 -20Z", "#6A6F95", 2.6) + [-18, -6, 6, 18].map((x) => rect(x - 4, -16, 8, 12, "#FFF5DE", 1, 1.6)).join("") + `<path d="M30 0 V-26 M24 -26 H36" stroke="${INK}" stroke-width="2"/><circle cx="30" cy="-28" r="3.4" fill="#FFF0A0" stroke="${INK}" stroke-width="1.6"/>`,
      tango: () => `<ellipse cx="0" cy="-1" rx="30" ry="9" fill="#FFD86A" ${ol(2.4)}/>` + `<g transform="translate(-8 -2)">${rect(-5, -26, 10, 22, INK, 4, 2)}${circ(0, -31, 5, "#F4B58C", 1.8)}<path d="M-9 -34 h18 l-3 -4 h-12z" fill="${INK}" stroke="${INK}" stroke-width="1.4"/></g>` + `<g transform="translate(9 -2)">${path("M-6 -22 H6 L10 -2 H-10Z", coral, 2)}${circ(0, -28, 5, "#E39B72", 1.8)}<path d="M-5 -30 C-4 -36 5 -36 6 -30" fill="#2B1B14" stroke="${INK}" stroke-width="1.4"/></g>` + `<path d="M-2 -20 C2 -24 6 -22 8 -18" stroke="${INK}" stroke-width="2" fill="none"/>`,
      boca: house("#2E7BE0", "#FFE3A0", coral),
      boca2: house(sun, "#fff", "#2E7BE0"),
      bocaRow: house(coral, "#FFE3A0", "#2F3A8F"),
      bombonera: () => rect(-32, -24, 64, 24, "#2E7BE0", 2, 2.8) + rect(-32, -16, 64, 8, sun, 0, 2.2) + `<path d="M-34 -24 H34" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>` + [-20, -8, 4, 16].map((x) => w(x, -22, 5, 5, "#fff")).join("") + rect(-8, -8, 16, 8, INK, 2, 1.6),
    };
  },
  trees: [[20, 290, 0], [60, 250, 2], [120, 252, 0], [150, 280, 2], [170, 300, 0], [30, 330, 0], [230, 380, 2], [180, 460, 2], [250, 500, 2], [150, 560, 2], [60, 560, 2], [290, 620, 2], [120, 540, 0]],
  lamps: [[150, 410], [240, 410], [320, 430], [250, 470], [230, 560], [120, 615], [300, 595], [260, 640]],
  finds: [
    { id: "mate", x: 70, y: 602, label: "Матэ", svg: `<g>${path("M-7 -12 C-10 -2 -6 4 0 4 C6 4 10 -2 7 -12Z", "#6B3F2A", 2)}<path d="M-6 -12 H6" stroke="${INK}" stroke-width="2"/><path d="M2 -12 L8 -22" stroke="#C9D6FF" stroke-width="3" stroke-linecap="round"/><path d="M2 -12 L8 -22" stroke="${INK}" stroke-width="1" stroke-linecap="round"/></g>`, msg: "Нашёл матэ! Здесь его пьют вместе и по кругу." },
    stamp("stamp", 150, 340, "Нашёл марку! Положим её в паспорт."),
  ],
  stories: [
    story("Cementerio de la Recoleta", "¡Hola, che!", "Привет, эй!", "Мартин встречает у кладбища-музея. Здесь все говорят «che».", ["hola", "che", "buen día"]),
    story("Parque de Palermo", "¿Tomamos un mate?", "Выпьем матэ?", "Парк, розарий и общий чайник.", ["un mate", "caliente", "gracias"]),
    story("El Obelisco", "¿Cómo llego al Obelisco?", "Как добраться до Обелиска?", "Самый широкий проспект мира. Спроси дорогу.", ["cómo llego", "la avenida", "cuadra"]),
    story("Teatro Colón", "Una entrada, por favor.", "Один билет, пожалуйста.", "Один из лучших оперных театров. Купи билет.", ["una entrada", "la función", "hoy"]),
    story("Plaza de Mayo", "Quiero una medialuna.", "Хочу круассан.", "Розовый дом и голуби. Закажи завтрак в кафе.", ["quiero", "medialuna", "un cortado"]),
    story("San Telmo", "¿Cuánto sale esto?", "Сколько это стоит?", "Блошиный рынок и брусчатка. Здесь торгуются.", ["cuánto sale", "viejo", "me gusta"]),
    story("La Milonga", "¿Bailamos un tango?", "Станцуем танго?", "Вечерняя милонга. Мартин приглашает на танец.", ["bailamos", "tango", "un paso"]),
    story("Caminito", "¡Qué colorido!", "Какой цветной!", "Разноцветные домики и уличные художники.", ["colorido", "azul", "amarillo"]),
    story("La Boca", "¡Vamos Boca!", "Вперёд, Бока!", "Финал у стадиона. Поддержи свою команду.", ["vamos", "el equipo", "hasta luego"]),
  ],
  street: {
    wall: "#CFE8FF", base: "#2E7BE0", awning: sun, signText: sun, counterTop: "#B8704A", counterFront: coral, counterTile: "#C93A38", menu: "MENÚ",
    person: { skin: "#F4B58C", hair: "#2B1B14", shirt: "#fff", apron: "#2F3A8F", hat: "fedora", cup: "#fff" },
    windowArt: `<path d="M44 140 L46 30 L48 18 L50 30 L52 140Z" fill="#fff" stroke="${INK}" stroke-width="2.4"/><rect x="36" y="130" width="24" height="10" fill="#F4E2B4" stroke="${INK}" stroke-width="2"/>`,
  },
  voice: { name: "Мартин", es: "¡Dale, che, vamos!", ru: "Давай, друг, пошли!" },
};

/* ------------------------------ BARCELONA (secret) ------------------------------ */
const bcnPlaces = [
  slot("barcelona", 0, "Парк Гуэль", "Park Güell", 66, 320, [6, 30]),
  slot("barcelona", 1, "Каса Мила", "Casa Milà", 150, 400, [-6, 30]),
  slot("barcelona", 2, "Саграда Фамилия", "Sagrada Família", 270, 330, [-14, 32]),
  slot("barcelona", 3, "Пласа-Каталунья", "Plaça Catalunya", 190, 470, [26, -30]),
  slot("barcelona", 4, "Ла-Рамбла", "La Rambla", 172, 545, [-34, 0]),
  slot("barcelona", 5, "Бокерия", "La Boquería", 112, 580, [0, 30]),
  slot("barcelona", 6, "Готический квартал", "Barri Gòtic", 76, 650, [8, 30]),
  slot("barcelona", 7, "Порт", "Port Vell", 225, 650, [-10, 30]),
  slot("barcelona", 8, "Пляж Барселонета", "La Barceloneta", 318, 690, [-30, -30]),
];
const bcn: CitySpec = {
  key: "barcelona", name: "Барселона", tz: "Europe/Madrid", seed: 59, view: V, places: bcnPlaces,
  day: day({ ground: "#FFF0B8", blocks: [B("#FFF5DE", "#F4E2B4"), B("#FF8D7C", "#E5564D"), B("#B8F07A", "#79D13C"), B("#8C9AE6", "#5D6CC9"), B("#FFD86A", "#F0A81C")], water: "#4FA3FF", sand: "#FFE3A0", park: "#58C25B" }),
  night: nightTheme("#303A94", { sand: "#8C86C0" }),
  water: [{ kind: "sea", pts: [[470, 520], [412, 566], [380, 620], [362, 680], [350, 740], [350, 790], [470, 790]], label: { x: 420, y: 650, t: "MEDITERRÁNEO", a: 74 } }],
  parks: [{ pts: [[10, 270], [100, 258], [124, 320], [102, 372], [30, 376], [0, 330]], label: { x: 60, y: 268, t: "PARK GÜELL" } }],
  roads: [
    { pts: [[40, 262], [150, 330], [270, 330], [420, 300]], w: 11 },
    { pts: [[66, 320], [110, 360], [150, 400], [170, 430], [190, 470]], w: 9 },
    { pts: [[190, 470], [182, 505], [172, 545], [168, 585], [180, 620], [225, 650]], w: 12 },
    { pts: [[-40, 470], [60, 462], [190, 470], [300, 458], [440, 450]], w: 12 },
    { pts: [[270, 330], [262, 400], [268, 458], [290, 560], [330, 630]], w: 10 },
    { pts: [[180, 620], [130, 640], [76, 650], [-40, 640]], w: 9 },
    { pts: [[225, 650], [280, 665], [318, 690]], w: 9 },
    { pts: [[-40, 560], [60, 570], [112, 580], [170, 585]], w: 9 },
  ],
  labels: [{ x: 160, y: 480, a: 0, t: "GRAN VIA" }, { x: 160, y: 520, a: 84, t: "LA RAMBLA" }, { x: 210, y: 322, a: 0, t: "AV. DIAGONAL" }, { x: 330, y: 574, a: 62, t: "PG. MARÍTIM" }],
  decor: [["guell", 100, 346, 1], ["pedrera", 182, 418, 1], ["sagrada", 306, 352, 1.1], ["catalunya", 222, 492, 1], ["kiosk", 148, 540, 1], ["boqueria", 86, 596, 1], ["gothic", 54, 670, 0.95], ["columbus", 252, 660, 1], ["vela", 386, 560, 1], ["umbrella", 336, 646, 1], ["umbrella2", 340, 716, 1], ["palm", 304, 666, 1]],
  landmarks: (t) => {
    const w = colWin(t);
    const umb = (c: string) => () => `<path d="M0 0 V-14" stroke="${INK}" stroke-width="2"/>` + path("M-12 -14 C-10 -26 10 -26 12 -14Z", c, 2.2) + `<path d="M-4 -14 C-4 -24 4 -24 4 -14" fill="none" stroke="#fff" stroke-width="1.8"/>`;
    return {
      guell: () => `<ellipse cx="0" cy="0" rx="34" ry="8" fill="#79D13C" ${ol(2.4)}/>` + rect(-18, -18, 36, 18, "#FFF5DE", 2, 2.6) + path("M-22 -18 C-18 -34 18 -34 22 -18Z", coral, 2.6) + [-12, -2, 8].map((x, i) => rect(x, -26, 7, 6, [sun, lime, "#2E7BE0"][i], 1, 1.4)).join("") + path("M-30 -2 C-24 -10 -16 -8 -10 -4 C-4 -8 6 -8 12 -2 L22 -6 L28 0 L12 4 C0 6 -20 6 -30 -2Z", lime, 1.8),
      pedrera: () => path("M-26 0 V-30 C-18 -40 -8 -34 0 -42 C8 -34 18 -40 26 -30 V0Z", "#E8DCC0", 2.8) + [-16, 0, 16].map((x) => `<path d="M${x - 6} -14 q6 -8 12 0" fill="none" stroke="${INK}" stroke-width="2.2"/>` + w(x - 3, -10, 6, 8)).join("") + [-14, 10].map((x) => rect(x, -30, 4, 8, "#6A6F95", 1, 1.4)).join(""),
      sagrada: () => rect(-26, -18, 52, 18, "#F4D9A0", 2, 2.8) + [-22, -12, 12, 22].map((x, i) => rect(x - 3.5, -50 - (i % 3 === 1 ? 6 : 0), 7, 34, "#F4D9A0", 1, 2.4) + path(`M${x - 4} ${-50 - (i % 3 === 1 ? 6 : 0)} L${x} ${-64 - (i % 3 === 1 ? 6 : 0)} L${x + 4} ${-50 - (i % 3 === 1 ? 6 : 0)}Z`, lime, 2)).join("") + rect(-5, -64, 10, 46, "#F4D9A0", 1, 2.6) + path("M-7 -64 L0 -88 L7 -64Z", "#E8B964", 2.4) + `<path d="M0 -88 V-96 M-3 -92 H3" stroke="${INK}" stroke-width="2"/>` + [-18, -8, 8, 18].map((x) => w(x - 2, -12, 4, 8)).join(""),
      catalunya: () => `<ellipse cx="0" cy="-2" rx="22" ry="7" fill="${t.water}" ${ol(2.4)}/>` + rect(-3, -14, 6, 12, "#F4E2B4", 1, 2) + `<path d="M0 -14 q-8 -10 -14 -6 M0 -14 q8 -10 14 -6" stroke="#CFE8FF" stroke-width="2.4" fill="none" stroke-linecap="round"/>`,
      kiosk: () => rect(-10, -16, 20, 16, coral, 1, 2.4) + path("M-13 -16 H13 L9 -24 H-9Z", lime, 2.2) + w(-6, -12, 12, 6, "#FFE3A0"),
      boqueria: () => rect(-26, -22, 52, 22, "#FFD86A", 2, 2.8) + path("M-12 0 V-12 a12 12 0 0 1 24 0 V0Z", "#fff", 2.4) + `<text x="0" y="-26" font-family="Onest" font-size="7" font-weight="800" fill="${INK}" text-anchor="middle">BOQUERIA</text>` + [-22, 16].map((x, i) => rect(x, -16, 8, 10, [coral, lime][i], 1, 1.6)).join(""),
      gothic: () => rect(-24, -24, 48, 24, "#E8D3B0", 2, 2.8) + rect(-22, -50, 12, 28, "#E8D3B0", 1, 2.4) + rect(10, -50, 12, 28, "#E8D3B0", 1, 2.4) + path("M-24 -50 L-16 -68 L-8 -50Z M8 -50 L16 -68 L24 -50Z", "#6A6F95", 2.2) + path("M-6 0 V-14 a6 6 0 0 1 12 0 V0Z", INK, 1.6) + circ(0, -24, 4, "#fff", 1.6),
      columbus: () => rect(-8, -6, 16, 6, "#F4E2B4", 1, 2.2) + rect(-3.5, -52, 7, 46, "#6A6F95", 1, 2.4) + circ(0, -58, 5, sun, 2) + `<path d="M0 -52 l8 -4" stroke="${INK}" stroke-width="2.2" stroke-linecap="round"/>`,
      vela: () => path("M-10 0 V-70 C20 -50 24 -20 14 0Z", "#fff", 2.8) + path("M-10 -70 C-2 -56 2 -30 0 0", "none", 1.6) + rect(-14, -4, 34, 4, "#6A6F95", 1, 2),
      umbrella: umb(coral),
      umbrella2: umb("#2E7BE0"),
    };
  },
  trees: [[150, 500, 0], [158, 520, 0], [166, 575, 0], [190, 520, 0], [196, 600, 0], [30, 300, 0], [70, 292, 1], [96, 310, 0], [40, 350, 1], [230, 380, 1], [312, 520, 3], [300, 600, 3], [292, 640, 3], [250, 520, 1], [60, 520, 0]],
  lamps: [[150, 400], [186, 450], [230, 470], [172, 520], [168, 600], [260, 650], [300, 330], [120, 640]],
  finds: [
    { id: "lizard", x: 28, y: 352, label: "Ящерица Гауди", svg: `<g>${path("M-14 0 C-8 -8 -2 -2 4 -6 C10 -10 14 -4 16 -8 L16 0 C8 4 2 0 -2 4 C-8 6 -10 4 -14 0Z", lime, 1.8)}${circ(-12, -1, 1, INK, 1)}<path d="M-6 -3 l2 2 M2 -5 l2 2" stroke="${coral}" stroke-width="2"/></g>`, msg: "Нашёл мозаичную ящерицу Гауди! Она охраняет парк." },
    stamp("stamp", 346, 616, "Нашёл марку! Положим её в паспорт."),
  ],
  stories: [
    story("Park Güell", "¡Bienvenido a Barcelona!", "Добро пожаловать в Барселону!", "Пау ждёт у мозаичной ящерицы. Секретный город открыт.", ["hola", "bon dia", "gracias"]),
    story("Casa Milà", "¿Qué hora es?", "Который час?", "Волнистый фасад Гауди. Узнай время открытия.", ["qué hora", "abierto", "cerrado"]),
    story("Sagrada Família", "Una entrada, por favor.", "Один билет, пожалуйста.", "Собор, который строят уже сто сорок лет.", ["una entrada", "dos", "gracias"]),
    story("Plaça Catalunya", "¿Dónde está el metro?", "Где метро?", "Центр города. Все дороги ведут сюда.", ["dónde está", "el metro", "la calle"]),
    story("La Rambla", "Un helado de fresa.", "Мороженое с клубникой.", "Бульвар с платанами, цветами и уличными артистами.", ["un helado", "fresa", "grande"]),
    story("Mercat de la Boqueria", "Quiero fruta fresca.", "Хочу свежие фрукты.", "Яркий рынок. Выбирай, торгуйся, пробуй.", ["quiero", "fruta", "un kilo"]),
    story("Barri Gòtic", "Me he perdido.", "Я потерялся.", "Узкие улицы и тупики. Спроси дорогу.", ["me he perdido", "izquierda", "recto"]),
    story("Port Vell", "Mesa con vistas, por favor.", "Столик с видом, пожалуйста.", "Яхты, чайки и рыбные рестораны.", ["una mesa", "con vistas", "el pescado"]),
    story("La Barceloneta", "¡Qué buen día de playa!", "Какой хороший пляжный день!", "Финал на песке. Скажи всё, что выучил.", ["la playa", "el mar", "hasta pronto"]),
  ],
  street: {
    wall: "#FFD86A", base: lime, awning: coral, signText: sun, counterTop: "#B8704A", counterFront: "#8C9AE6", counterTile: "#5D6CC9", menu: "MENÚ",
    person: { skin: "#E8A87C", hair: "#2B1B14", shirt: milk, apron: "#2E7BE0", hat: "barretina", cup: "#fff" },
    windowArt: `${[14, 30, 52, 68].map((x, i) => `<rect x="${x}" y="${60 - (i % 2) * 14}" width="10" height="${80 + (i % 2) * 14}" fill="#F4D9A0" stroke="${INK}" stroke-width="2.2"/><path d="M${x - 1} ${60 - (i % 2) * 14} L${x + 5} ${42 - (i % 2) * 14} L${x + 11} ${60 - (i % 2) * 14}Z" fill="${lime}" stroke="${INK}" stroke-width="2"/>`).join("")}`,
  },
  voice: { name: "Пау", es: "Bon dia! ¿Qué tal?", ru: "Доброе утро! Как дела?" },
};


/**
 * Mirrors a city top-to-bottom. The course starts at slot 1 and the camera puts the current stop
 * under the parrot's speech bubble, so the first stops must not sit at the very top of the map.
 */
const FLIP = 950;
function flipY(spec: CitySpec): CitySpec {
  const fy = (y: number) => FLIP - y;
  const pt = (p: [number, number]): [number, number] => [p[0], fy(p[1])];
  return {
    ...spec,
    places: spec.places.map((p) => ({ ...p, y: fy(p.y), lab: [p.lab[0], -p.lab[1]] as [number, number] })),
    water: spec.water.map((w) => ({ ...w, pts: w.pts.map(pt), label: w.label && { ...w.label, y: fy(w.label.y), a: -(w.label.a || 0) } })),
    parks: spec.parks.map((k) => ({ ...k, pts: k.pts.map(pt), label: k.label && { ...k.label, y: fy(k.label.y) }, lake: k.lake && { ...k.lake, cy: fy(k.lake.cy), rot: -(k.lake.rot || 0) } })),
    roads: spec.roads.map((r) => ({ ...r, pts: r.pts.map(pt) })),
    labels: spec.labels.map((l) => ({ ...l, y: fy(l.y), a: -l.a })),
    decor: spec.decor.map(([n, x, y, sc]) => [n, x, fy(y), sc] as [string, number, number, number?]),
    trees: spec.trees.map(([x, y, c]) => [x, fy(y), c] as [number, number, number]),
    lamps: spec.lamps.map(([x, y]) => [x, fy(y)] as [number, number]),
    finds: spec.finds.map((f) => ({ ...f, y: fy(f.y) })),
    extraGround: spec.extraGround && ((t, night) => `<g transform="translate(0 ${FLIP}) scale(1 -1)">${spec.extraGround!(t, night)}</g>`),
  };
}

/* ------------------------------ registry ------------------------------ */
const LONDON_ART: CityArt = {
  key: "london",
  name: "Лондон",
  tz: "Europe/London",
  view: VIEW,
  places: PLACES,
  layers: londonLayers,
  finds: [
    { id: "cat", x: 326, y: 366, label: "Кот на крыше", svg: CAT_SVG, msg: "Нашёл кота с Мэрилебона! Он греется у трубы." },
    { id: "stamp", x: 204, y: 548, label: "Потерянная марка", svg: STAMP_SVG, msg: "Нашёл марку! Положим её в паспорт." },
  ],
  stories: PLACES.map((p) => STOPS[p.id]),
  street: LONDON_STREET,
  voice: { name: "Эмма", es: "What can I get you?", ru: "Что вам принести?" },
};

export const CITY_ART: Record<string, CityArt> = {
  london: LONDON_ART,
  madrid: makeArt(madrid),
  mexico: makeArt(flipY(mexico)),
  buenosaires: makeArt(flipY(ba)),
  barcelona: makeArt(flipY(bcn)),
};

export { LONDON_CHAPTER, londonClock };

/**
 * Picks the map slots for a chapter with `count` lessons: evenly spread over the 9 slots,
 * numbered 1..count. Returns [] when the chapter has more lessons than the map has slots
 * (the screen then falls back to the list view).
 */
export function placesFor(art: CityArt, chapterId: string, count: number): Place[] {
  const slots = art.places;
  if (count <= 0 || count > slots.length) return [];
  if (art.key === "london") return chapterId === LONDON_CHAPTER && count === slots.length ? slots : [];
  return Array.from({ length: count }, (_, i) => {
    const idx = count === 1 ? 4 : Math.round((i * (slots.length - 1)) / (count - 1));
    return { ...slots[idx], n: i + 1 };
  });
}

/** Street-scene copy for a slot (slot id is `<city>-<index>`; London ids map through STOPS). */
export function storyFor(art: CityArt, place: Place) {
  if (art.key === "london") return STOPS[place.id] || STOPS["en-1-match"];
  const index = Number(place.id.split("-")[1] || 0);
  return art.stories[index] || art.stories[0];
}
