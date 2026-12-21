/**
 * Flat London map (style 1). Static layers are generated once as SVG strings;
 * nodes, route and parrot are rendered by React on top (see components/LondonMap.tsx).
 * Coordinates are in the 390-wide design space of the approved mockup.
 */
export interface Place {
  id: string;
  n: number;
  name: string;
  en: string;
  x: number;
  y: number;
  lab: [number, number];
}

export const LONDON_CHAPTER = "en-1";
export const PLACES: Place[] = [
  { id: "en-1-story", n: 1, name: "Хитроу", en: "Heathrow", x: 40, y: 568, lab: [4, 27] },
  { id: "en-1-vocab", n: 2, name: "Паддингтон", en: "Paddington", x: 82, y: 436, lab: [-2, -27] },
  { id: "en-1-choice", n: 3, name: "Гайд-парк", en: "Hyde Park", x: 136, y: 514, lab: [0, 27] },
  { id: "en-1-match", n: 4, name: "Кафе · Бейкер-стрит", en: "Baker Street", x: 174, y: 346, lab: [10, 42] },
  { id: "en-1-build", n: 5, name: "Оксфорд-серкус", en: "Oxford Circus", x: 206, y: 414, lab: [-6, 26] },
  { id: "en-1-listen", n: 6, name: "Пикадилли", en: "Piccadilly", x: 232, y: 466, lab: [-22, 26] },
  { id: "en-1-speak", n: 7, name: "Вестминстер", en: "Westminster", x: 262, y: 540, lab: [-50, 8] },
  { id: "en-1-sentences", n: 8, name: "Боро-маркет", en: "Borough Market", x: 322, y: 540, lab: [-18, 27] },
  { id: "en-1-boss", n: 9, name: "Паб у Тауэра", en: "Tower Bridge", x: 358, y: 574, lab: [-16, 28] },
];

export const VIEW = { x: -34, y: 96, w: 458, h: 640 };

const RIVER: [number, number][] = [[-60, 664], [60, 650], [130, 646], [210, 626], [262, 596], [288, 556], [304, 520], [336, 492], [380, 484], [460, 492]];
const PARK: [number, number][] = [[120, 442], [200, 440], [206, 500], [200, 562], [122, 566], [112, 500]];
const ROADS: Record<string, [number, number][]> = {
  oxford: [[60, 434], [112, 428], [165, 420], [214, 414], [270, 414], [330, 410], [440, 404]],
  regent: [[214, 414], [228, 442], [244, 470], [258, 498], [270, 530]],
  piccadilly: [[196, 500], [218, 484], [244, 470], [290, 456], [340, 444], [440, 432]],
  baker: [[172, 250], [172, 288], [173, 346], [178, 414]],
  edgware: [[92, 200], [96, 288], [100, 372], [108, 428]],
  marylebone: [[-40, 300], [40, 296], [172, 290], [300, 282], [440, 276]],
  parklane: [[208, 440], [210, 500], [206, 566]],
  whitehall: [[258, 498], [272, 532], [284, 556]],
  embank: [[262, 520], [282, 500], [300, 470]],
  south: [[230, 700], [300, 600], [330, 560], [366, 540], [440, 534]],
  kensington: [[-40, 520], [40, 512], [112, 506]],
};
const ROAD_W: Record<string, number> = { oxford: 13, regent: 11, piccadilly: 11, baker: 11, edgware: 10, marylebone: 11, parklane: 9, whitehall: 9, embank: 8, south: 9, kensington: 10 };

export const INK = "#161B3D";

interface Theme {
  ground: string; road: string; roadLine: string; blocks: { top: string; front: string }[];
  win: string; winDim: string; litRatio: number; glowOp: number; park: string;
}
const NIGHT: Theme = {
  ground: "#2F3A8F", road: "#5D6CC9", roadLine: "#98A5EC",
  blocks: [{ top: "#4553B5", front: "#37439F" }, { top: "#4553B5", front: "#37439F" }, { top: "#4C5ABD", front: "#3B47A5" }, { top: "#4C5ABD", front: "#3B47A5" }, { top: "#4C5ABD", front: "#3B47A5" }, { top: "#FF8D7C", front: "#E5564D" }, { top: "#FFD86A", front: "#F0A81C" }],
  win: "#FFD24A", winDim: "#2B3688", litRatio: 0.8, glowOp: 0.3, park: "#2F9A56",
};
/** Calm light palette used for every hour: the map must stay readable, the clock chip still shows day/night. */
const CALM: Theme = {
  ground: "#F5F0E1", road: "#FFFFFF", roadLine: "#EAE4CF",
  blocks: [{ top: "#FBF8EE", front: "#E9E3CF" }, { top: "#EFF3FB", front: "#DAE2F4" }, { top: "#FBF8EE", front: "#E9E3CF" }, { top: "#F7EFE6", front: "#EAD9C6" }],
  win: "#C9D0E8", winDim: "#D6DBEC", litRatio: 0.3, glowOp: 0, park: "#A8DB8C",
};
const SOFT = "#CFC7AE";
const DAY: Theme = {
  ground: "#7FC8F8", road: "#FFF5DE", roadLine: "#C9C2AA",
  blocks: [{ top: "#FFFFFF", front: "#DDE4FF" }, { top: "#FFFFFF", front: "#DDE4FF" }, { top: "#DDE4FF", front: "#B9C5F5" }, { top: "#DDE4FF", front: "#B9C5F5" }, { top: "#FFF5DE", front: "#F4E2B4" }, { top: "#FF8D7C", front: "#E5564D" }, { top: "#FFD86A", front: "#F0A81C" }],
  win: "#8FC6FF", winDim: "#6A86D6", litRatio: 0.3, glowOp: 0, park: "#58C25B",
};

export function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export function dSeg(p: number[], a: number[], b: number[]) {
  const vx = b[0] - a[0], vy = b[1] - a[1], wx = p[0] - a[0], wy = p[1] - a[1];
  let t = (vx * wx + vy * wy) / (vx * vx + vy * vy || 1);
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(p[0] - (a[0] + t * vx), p[1] - (a[1] + t * vy));
}
export function dPoly(p: number[], pts: number[][]) {
  let m = 1e9;
  for (let i = 0; i < pts.length - 1; i++) m = Math.min(m, dSeg(p, pts[i], pts[i + 1]));
  return m;
}
export function smooth(pts: number[][], tension = 0.5) {
  let d = `M${pts[0][0]} ${pts[0][1]}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
    const k = tension / 3;
    d += ` C${(p1[0] + (p2[0] - p0[0]) * k).toFixed(1)} ${(p1[1] + (p2[1] - p0[1]) * k).toFixed(1)} ${(p2[0] - (p3[0] - p1[0]) * k).toFixed(1)} ${(p2[1] - (p3[1] - p1[1]) * k).toFixed(1)} ${p2[0]} ${p2[1]}`;
  }
  return d;
}

export const ol = (w = 3) => `stroke="${INK}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"`;
export const path = (d: string, fill: string, w = 3) => `<path d="${d}" fill="${fill}" ${ol(w)}/>`;
export const rect = (x: number, y: number, w: number, h: number, fill: string, rx = 0, sw = 3) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" ${ol(sw)}/>`;
export const circ = (x: number | string, y: number | string, r: number, fill: string, sw = 3) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${ol(sw)}/>`;

function landmarks(t: Theme) {
  const win = (x: number, y: number, w = 4, h = 5, c = t.win) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="1" fill="${c}"/>`;
  const L: Record<string, () => string> = {
    bigBen: () =>
      rect(12, -24, 46, 24, "#FFD86A", 2, 2.5) + [18, 28, 38, 48].map((x) => win(x, -17, 4, 8)).join("") +
      [14, 34, 54].map((x) => path(`M${x} -24 l3 -10 l3 10Z`, "#F0A81C", 2)).join("") +
      rect(-10, -64, 20, 64, "#FFD86A", 2, 2.8) + rect(-13, -26, 26, 26, "#F0A81C", 2, 2.8) +
      path("M-12 -64 L0 -92 L12 -64Z", "#2E7BE0", 2.8) + circ(0, -50, 7.5, "#fff", 2.5) +
      `<path d="M0 -50 V-55 M0 -50 l4 2" stroke="${INK}" stroke-width="1.6" stroke-linecap="round"/>` +
      win(-4, -36, 3, 6) + win(1, -36, 3, 6) + win(-4, -20, 3, 6) + win(1, -20, 3, 6),
    tower: () => {
      const tw = (y: number) => rect(-12, y - 40, 24, 40, "#C9D6FF", 2, 2.8) + path(`M-14 ${y - 40} L0 ${y - 58} L14 ${y - 40}Z`, "#2E7BE0", 2.6) + win(-6, y - 30, 4, 8) + win(2, y - 30, 4, 8);
      return rect(-9, -30, 18, 40, "#4A58AE", 1, 2.4) + `<path d="M0 -26 V6" stroke="${t.roadLine}" stroke-width="1.6" stroke-dasharray="4 4"/>` + tw(-30) + tw(4) + rect(-16, -64, 32, 7, "#2E7BE0", 3, 2.4);
    },
    paddington: () =>
      rect(-30, -22, 60, 22, "#FFE3A0", 2, 2.8) + path("M-34 -22 C-30 -50 30 -50 34 -22Z", "#2E7BE0", 2.8) +
      [-18, -6, 6, 18].map((x) => `<path d="M${x} -24 V-6" stroke="${INK}" stroke-width="1.6" opacity=".6"/>`).join("") +
      win(-24, -14, 6, 10) + win(-3, -14, 6, 10) + win(18, -14, 6, 10) + circ(0, -36, 5, "#fff", 2.2),
    cafe: () =>
      rect(-4, -62, 52, 62, "#E5564D", 2, 3) + rect(-4, -30, 52, 6, "#B83E3C", 0, 2) +
      rect(8, -66, 7, 12, "#B83E3C", 1, 2.2) + rect(30, -66, 7, 12, "#B83E3C", 1, 2.2) +
      win(2, -54, 8, 10) + win(18, -54, 8, 10) + win(34, -54, 8, 10) + rect(0, -22, 44, 22, "#FFC22E", 2, 2.4) +
      path("M-6 -26 H50 L46 -34 H-2Z", "#FFC22E", 2.4) + [4, 16, 28, 40].map((x) => `<rect x="${x}" y="-34" width="6" height="8" fill="#fff"/>`).join("") +
      circ(36, -12, 4, "#FF8D7C", 1.6) + rect(7, -16, 16, 14, "#B83E3C", 2, 1.8),
    oxford: () =>
      rect(-4, -34, 40, 34, "#E4E8FF", 2, 3) + [0, 10, 20].map((x) => win(x, -28, 6, 8) + win(x, -16, 6, 8)).join("") +
      rect(30, -24, 14, 24, "#FF6159", 2, 2.6),
    picc: () =>
      rect(-4, -44, 44, 44, "#FFE3A0", 2, 3) + rect(0, -40, 16, 14, "#FF6159", 1, 2.2) + rect(19, -40, 16, 14, "#FFC22E", 1, 2.2) + rect(0, -22, 35, 12, "#2E7BE0", 1, 2.2) +
      `<path d="M5 -33 h6 M24 -33 h6 M6 -16 h22" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>`,
    borough: () =>
      rect(-26, -20, 52, 20, "#4FA52B", 2, 2.8) + path("M-30 -20 C-28 -40 -4 -40 -2 -20Z", "#79D13C", 2.6) + path("M2 -20 C4 -40 28 -40 30 -20Z", "#79D13C", 2.6) +
      [-22, -10, 6, 18].map((x, i) => `<path d="M${x} -10 h8 l-1 -7 h-6Z" fill="${i % 2 ? "#fff" : "#FF6159"}"/>`).join("") + win(-4, -14, 8, 14, "#FFC22E"),
    pub: () =>
      rect(-18, -34, 40, 34, "#8E3B5C", 2, 3) + rect(8, -44, 7, 12, "#E5564D", 1, 2.2) + win(-12, -26, 7, 9) + win(-1, -26, 7, 9) + win(12, -26, 7, 9) +
      rect(-8, -14, 12, 14, "#FFC22E", 2, 2) + `<path d="M-18 -30 h-8" stroke="${INK}" stroke-width="2"/>` + rect(-34, -34, 12, 12, "#FFC22E", 2, 2),
    tree: () => rect(-1.6, -8, 3.2, 9, "#6B3F2A", 1, 1.6) + circ(0, -16, 10, "#79D13C", 2.4),
    tree2: () => rect(-1.6, -8, 3.2, 9, "#6B3F2A", 1, 1.6) + circ(0, -16, 10, "#4FB02F", 2.4),
    bus: () =>
      rect(-17, -16, 34, 15, "#FF6159", 3, 2.6) + [-13, -6, 1, 8].map((x) => win(x, -13, 5, 5, "#BFE0FF")).join("") +
      rect(-17, -22, 34, 7, "#FF6159", 3, 2.6) + [-13, -6, 1, 8].map((x) => win(x, -21, 5, 4, "#BFE0FF")).join("") +
      `<circle cx="-9" cy="-1" r="3.6" fill="${INK}"/><circle cx="9" cy="-1" r="3.6" fill="${INK}"/>`,
    plane: () => path("M-22 0 L-2 -8 L-8 -20 L-3 -20 L8 -9 L18 -8 L22 -4 L18 0 L8 1 L-3 12 L-8 12 L-2 4Z", "#fff", 2.4),
    hTower: () => rect(-3, -30, 6, 30, "#E4E8FF", 1, 2.4) + path("M-9 -30 H9 L6 -39 H-6Z", "#BFE0FF", 2.4),
    lamp: () => `${t.glowOp ? `<circle cx="0" cy="-17" r="11" fill="#FFC22E" opacity="${t.glowOp}"/>` : ""}<path d="M0 0 V-16" stroke="${INK}" stroke-width="2.2" stroke-linecap="round"/><circle cx="0" cy="-17" r="3.3" fill="#FFF0A0" ${ol(1.6)}/>`,
  };
  return L;
}

function build(night: boolean) {
  void night; void NIGHT; void DAY;
  const t = CALM;
  const R = rng(11);
  const L = landmarks(t);
  const layers: { y: number; svg: string }[] = [];
  const place = (name: string, x: number, y: number, s = 1) => layers.push({ y, svg: `<g transform="translate(${x} ${y}) scale(${s})">${L[name]()}</g>` });
  const nodePts = PLACES.map((p) => [p.x, p.y]);
  const roadPolys = Object.values(ROADS);
  const inPark = (x: number, y: number) => x > 92 && x < 226 && y > 420 && y < 590;
  const inRegent = (x: number, y: number) => ((x - 255) / 68) ** 2 + ((y - 232) / 42) ** 2 < 1;
  const exclusions = [[30, 190, 215, 392], [-40, 480, 120, 600], [250, 420, 330, 520]];
  const blocked = (x: number, y: number, w: number, h: number) => {
    const cx = x + w / 2, cy = y + h / 2;
    if (dPoly([cx, cy], RIVER) < 44) return true;
    if (inPark(x, y) || inPark(x + w, y + h) || inRegent(cx, cy)) return true;
    for (const p of roadPolys) if (dPoly([cx, cy], p) < 17 + w / 4) return true;
    for (const n of nodePts) if (Math.hypot(cx - n[0], cy - n[1]) < 46) return true;
    for (const e of exclusions) if (cx > e[0] && cx < e[2] && cy > e[1] && cy < e[3]) return true;
    if (cx > 296 && cy > 512 && cy < 600) return true;
    return false;
  };
  let y = VIEW.y + 4;
  while (y < VIEW.y + VIEW.h) {
    const d = 12 + Math.round(y / 55);
    let x = VIEW.x - 4 + R() * 10;
    while (x < VIEW.x + VIEW.w) {
      const w = 22 + Math.round(R() * 18) + (y > 400 ? 4 : 0);
      const h = 10 + Math.round(R() * 20);
      if (R() > 0.7 && !blocked(x, y, w, d + h)) {
        const c = t.blocks[Math.floor(R() * t.blocks.length)];
        const soft = (yy: number, hh: number, fill: string) => `<rect x="${x}" y="${yy}" width="${w}" height="${hh}" fill="${fill}" stroke="${SOFT}" stroke-width="1.6" stroke-linejoin="round"/>`;
        let s = soft(y + d, h, c.front) + soft(y, d, c.top);
        const rows = Math.max(1, Math.floor(h / 9));
        for (let r = 0; r < rows; r++) for (let k = 0; k < Math.floor(w / 9); k++) {
          if (R() < 0.3) s += `<rect x="${(x + 4 + k * 9).toFixed(1)}" y="${y + d + 3 + r * 9}" width="4" height="5" rx="1" fill="${R() < t.litRatio ? t.win : t.winDim}"/>`;
        }
        layers.push({ y: y + d + h, svg: s });
      }
      x += w + 8 + R() * 8;
    }
    y += d + 10 + Math.round(R() * 6);
  }
  layers.push({ y: 522, svg: `<rect x="-40" y="510" width="146" height="13" fill="${t.road}" stroke="${SOFT}" stroke-width="1.6"/>` });
  place("plane", 58, 521, 1.25); place("paddington", 58, 484); place("cafe", 196, 362);
  place("bigBen", 268, 530, 0.85); place("tower", 352, 502, 0.8);
  [[196, 456, 0], [200, 512, 1], [116, 548, 1], [196, 548, 0]].forEach(([x, yy, c]) => place(c ? "tree2" : "tree", x, yy));
  [[232, 238], [250, 226], [272, 240], [286, 230], [262, 252]].forEach(([x, yy], i) => place(i % 2 ? "tree2" : "tree", x, yy, 0.9));
  if (false as boolean) [[150, 424], [196, 420], [248, 418], [300, 412], [360, 408], [168, 306], [174, 380], [104, 330], [210, 470], [260, 508], [342, 536]].forEach(([x, yy]) => place("lamp", x, yy));
  layers.sort((a, b) => a.y - b.y);

  // ground layer
  const rv = smooth(RIVER);
  let ground = `<rect x="${VIEW.x - 200}" y="${VIEW.y - 200}" width="${VIEW.w + 400}" height="${VIEW.h + 400}" fill="${t.ground}"/>`;
  ground += `<path d="${rv}" fill="none" stroke="#6FB2E6" stroke-width="42" stroke-linecap="round"/><path d="${rv}" fill="none" stroke="#9AD3F7" stroke-width="36" stroke-linecap="round"/>`;
  ground += `<path d="${rv}" fill="none" stroke="#CFE8FF" stroke-width="2.4" stroke-dasharray="10 18" stroke-linecap="round" transform="translate(0 -6)"/><path d="${rv}" fill="none" stroke="#CFE8FF" stroke-width="2.4" stroke-dasharray="8 22" stroke-linecap="round" transform="translate(0 7)"/>`;
  ground += `<text x="26" y="626" font-family="Onest" font-size="11" font-weight="800" fill="#3D86C2" transform="rotate(-4 26 626)" letter-spacing="1.5">ТЕМЗА</text>`;
  ground += `<path d="${smooth([...PARK, PARK[0]], 0.7)}" fill="${t.park}" stroke="#86C468" stroke-width="2" stroke-linejoin="round"/><ellipse cx="165" cy="506" rx="22" ry="9" fill="#9AD3F7" stroke="#6FB2E6" stroke-width="2" transform="rotate(-12 165 506)"/>`;
  ground += `<ellipse cx="255" cy="232" rx="68" ry="42" fill="${t.park}" stroke="#86C468" stroke-width="2"/>`;
  const label = "#3E8A3C";
  ground += `<text x="162" y="580" font-family="Onest" font-size="8" font-weight="800" fill="${label}" text-anchor="middle">HYDE PARK</text><text x="255" y="285" font-family="Onest" font-size="8" font-weight="800" fill="${label}" text-anchor="middle">REGENT'S PARK</text>`;
  for (const [k, pts] of Object.entries(ROADS)) ground += `<path d="${smooth(pts)}" fill="none" stroke="${SOFT}" stroke-width="${ROAD_W[k] + 3}" stroke-linecap="round"/>`;
  for (const [k, pts] of Object.entries(ROADS)) {
    const d = smooth(pts);
    ground += `<path d="${d}" fill="none" stroke="${t.road}" stroke-width="${ROAD_W[k]}" stroke-linecap="round"/>`;
  }
  const buildings = layers.map((l) => l.svg).join("");
  return { ground, buildings };
}

const cache = new Map<string, { ground: string; buildings: string }>();
export function londonLayers(night: boolean) {
  void night;
  const key = "c"; // one calm look for every hour
  let v = cache.get(key);
  if (!v) {
    v = build(night);
    cache.set(key, v);
  }
  return v;
}

/** Hidden finds: a cat on a rooftop and a lost stamp in Hyde Park. */
export const CAT_SVG = `${rect(-18, 0, 42, 12, "#E9E3CF", 0, 2.2)}${rect(-18, -12, 42, 12, "#FBF8EE", 0, 2.2)}<g transform="translate(2 -12)">${path("M-8 0 C-8 -9 -4 -13 0 -13 C4 -13 8 -9 8 0Z", "#FF9F43", 2)}${path("M-5 -12 l-1 -6 l5 3 M5 -12 l1 -6 l-5 3", "#FF9F43", 1.8)}<path d="M7 -2 C13 -2 14 -8 11 -11" fill="none" stroke="#FF9F43" stroke-width="2.6" stroke-linecap="round"/><circle cx="-2.4" cy="-10" r="1" fill="${INK}"/><circle cx="2.4" cy="-10" r="1" fill="${INK}"/></g>`;
export const STAMP_SVG = `<g transform="rotate(14)"><rect x="-8" y="-10" width="16" height="20" fill="#fff" ${ol(1.6)}/><rect x="-5" y="-7" width="10" height="14" fill="#FF6159"/><circle cx="0" cy="0" r="3" fill="#fff"/></g>`;

/** Current hour in London, computed on the client. */
export function londonClock(now = new Date()) {
  const fmt = new Intl.DateTimeFormat("ru-RU", { timeZone: "Europe/London", hour: "2-digit", minute: "2-digit", hour12: false });
  const label = fmt.format(now);
  const hour = Number(label.slice(0, 2));
  return { label, night: hour >= 19 || hour < 7 };
}
