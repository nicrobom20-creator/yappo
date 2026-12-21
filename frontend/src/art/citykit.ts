/**
 * Generic flat city map builder (style 1). A city is a CitySpec: ground, water, parks, roads,
 * landmarks and 9 lesson slots. The static layers are generated once per day/night as SVG strings.
 * London keeps its own hand-tuned generator in london.ts.
 */
import { INK, circ, dPoly, ol, path, rect, rng, smooth, type Place } from "./london";
import type { PersonSpec, StopStory, StreetTheme } from "./street";

export { circ, ol, path, rect, INK };
export type { Place };

export interface Theme {
  ground: string; road: string; roadLine: string; blocks: { top: string; front: string }[];
  win: string; winDim: string; litRatio: number; glowOp: number; park: string; water: string; sand: string;
}

export interface Water { kind: "river" | "sea"; pts: [number, number][]; w?: number; label?: { x: number; y: number; t: string; a?: number } }
export interface Park { pts: [number, number][]; label?: { x: number; y: number; t: string }; lake?: { cx: number; cy: number; rx: number; ry: number; rot?: number } }
export interface Road { pts: [number, number][]; w: number }
export interface RoadLabel { x: number; y: number; a: number; t: string }
export interface Find { id: string; x: number; y: number; label: string; svg: string; msg: string }
export interface View { x: number; y: number; w: number; h: number }

export interface CitySpec {
  key: string;
  name: string;
  tz: string;
  seed: number;
  view: View;
  places: Place[];
  day: Theme;
  night: Theme;
  water: Water[];
  parks: Park[];
  roads: Road[];
  labels: RoadLabel[];
  /** [landmark name, x, y, scale] */
  decor: [string, number, number, number?][];
  landmarks: (t: Theme, night: boolean) => Record<string, () => string>;
  trees: [number, number, number][];
  lamps: [number, number][];
  keepOut?: [number, number, number, number][];
  extraGround?: (t: Theme, night: boolean) => string;
  finds: Find[];
  stories: StopStory[];
  street: StreetTheme;
  /** the local character who talks on the map card */
  voice: { name: string; es: string; ru: string };
}

/** What the map and street components need from a city. */
export interface CityArt {
  key: string;
  name: string;
  tz: string;
  view: View;
  places: Place[];
  layers: (night: boolean) => { ground: string; buildings: string };
  finds: Find[];
  stories: StopStory[];
  street: StreetTheme;
  voice: { name: string; es: string; ru: string };
}

function inPoly(x: number, y: number, pts: number[][]) {
  let c = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    if (pts[i][1] > y !== pts[j][1] > y && x < ((pts[j][0] - pts[i][0]) * (y - pts[i][1])) / (pts[j][1] - pts[i][1]) + pts[i][0]) c = !c;
  }
  return c;
}

export const lampSvg = (t: Theme) =>
  `${t.glowOp ? `<circle cx="0" cy="-17" r="11" fill="#FFC22E" opacity="${t.glowOp}"/>` : ""}<path d="M0 0 V-16" stroke="${INK}" stroke-width="2.2" stroke-linecap="round"/><circle cx="0" cy="-17" r="3.3" fill="#FFF0A0" ${ol(1.6)}/>`;

export const win = (x: number, y: number, w = 4, h = 5, c = "#8FC6FF") => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="1" fill="${c}"/>`;

/** Shared small props: trees in several colours. */
export function commonLandmarks(t: Theme): Record<string, () => string> {
  const tree = (c: string) => () => rect(-1.6, -8, 3.2, 9, "#6B3F2A", 1, 1.6) + circ(0, -16, 10, c, 2.4);
  return {
    tree: tree("#79D13C"),
    tree2: tree("#4FB02F"),
    jacaranda: tree("#B58CFF"),
    palm: () =>
      rect(-1.8, -22, 3.6, 23, "#B8704A", 1, 1.8) +
      [-1, 1].map((d) => path(`M0 -22 C${d * 8} -32 ${d * 16} -28 ${d * 18} -20 C${d * 10} -24 ${d * 4} -22 0 -22Z`, "#4FB02F", 1.8)).join("") +
      path("M0 -22 C-3 -34 3 -34 0 -22Z", "#79D13C", 1.8),
    lamp: () => lampSvg(t),
  };
}

function build(spec: CitySpec, night: boolean) {
  const t = night ? spec.night : spec.day;
  const R = rng(spec.seed);
  const L = { ...commonLandmarks(t), ...spec.landmarks(t, night) };
  const V = spec.view;
  const layers: { y: number; svg: string }[] = [];
  const put = (name: string, x: number, y: number, s = 1) => {
    if (L[name]) layers.push({ y, svg: `<g transform="translate(${x} ${y}) scale(${s})">${L[name]()}</g>` });
  };
  const nodePts = spec.places.map((p) => [p.x, p.y]);
  const landPts = spec.decor.map(([, x, y]) => [x, y]);
  const roadPolys = spec.roads.map((r) => r.pts);

  const blocked = (x: number, y: number, w: number, h: number) => {
    const cx = x + w / 2, cy = y + h / 2;
    for (const wt of spec.water) {
      if (wt.kind === "river") {
        if (dPoly([cx, cy], wt.pts) < (wt.w || 30) / 2 + 24) return true;
      } else if (inPoly(cx, cy, wt.pts) || dPoly([cx, cy], [...wt.pts, wt.pts[0]]) < 38) return true;
    }
    for (const pk of spec.parks) if (inPoly(cx, cy, pk.pts) || inPoly(x, y, pk.pts) || inPoly(x + w, y + h, pk.pts) || dPoly([cx, cy], [...pk.pts, pk.pts[0]]) < 10) return true;
    for (const r of spec.roads) if (dPoly([cx, cy], r.pts) < r.w / 2 + 9 + w / 4) return true;
    for (const n of nodePts) if (Math.hypot(cx - n[0], cy - n[1]) < 44) return true;
    for (const n of landPts) if (Math.hypot(cx - n[0], cy - n[1]) < 34) return true;
    for (const e of spec.keepOut || []) if (cx > e[0] && cx < e[2] && cy > e[1] && cy < e[3]) return true;
    return false;
  };

  let y = V.y + 4;
  while (y < V.y + V.h) {
    const d = 12 + Math.round(y / 55);
    let x = V.x - 4 + R() * 10;
    while (x < V.x + V.w) {
      const w = 22 + Math.round(R() * 18);
      const h = 10 + Math.round(R() * 20);
      if (R() > 0.3 && !blocked(x, y, w, d + h)) {
        const c = t.blocks[Math.floor(R() * t.blocks.length)];
        let s = rect(x, y + d, w, h, c.front, 0, 2.2) + rect(x, y, w, d, c.top, 0, 2.2);
        const rows = Math.max(1, Math.floor(h / 9));
        for (let r = 0; r < rows; r++) for (let k = 0; k < Math.floor(w / 9); k++) {
          if (R() < 0.45) s += `<rect x="${(x + 4 + k * 9).toFixed(1)}" y="${y + d + 3 + r * 9}" width="4" height="5" rx="1" fill="${R() < t.litRatio ? t.win : t.winDim}"/>`;
        }
        layers.push({ y: y + d + h, svg: s });
      }
      x += w + 8 + R() * 8;
    }
    y += d + 10 + Math.round(R() * 6);
  }
  for (const [name, x, yy, s] of spec.decor) put(name, x, yy, s || 1);
  for (const [x, yy, c] of spec.trees) put(c === 1 ? "tree2" : c === 2 ? "jacaranda" : c === 3 ? "palm" : "tree", x, yy);
  if (night) for (const [x, yy] of spec.lamps) put("lamp", x, yy);
  layers.sort((a, b) => a.y - b.y);

  let ground = `<rect x="${V.x - 200}" y="${V.y - 200}" width="${V.w + 400}" height="${V.h + 400}" fill="${t.ground}"/>`;
  for (const wt of spec.water) {
    if (wt.kind === "river") {
      const d = smooth(wt.pts), w = wt.w || 38;
      ground += `<path d="${d}" fill="none" stroke="${INK}" stroke-width="${w + 8}" stroke-linecap="round"/><path d="${d}" fill="none" stroke="${t.water}" stroke-width="${w}" stroke-linecap="round"/>`;
      ground += `<path d="${d}" fill="none" stroke="#CFE8FF" stroke-width="2.2" stroke-dasharray="10 18" stroke-linecap="round" transform="translate(0 -5)"/><path d="${d}" fill="none" stroke="#CFE8FF" stroke-width="2.2" stroke-dasharray="8 22" stroke-linecap="round" transform="translate(0 6)"/>`;
    } else {
      const d = smooth([...wt.pts, wt.pts[0]], 0.3);
      ground += `<path d="${d}" fill="${t.sand}" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/><path d="${d}" fill="none" stroke="${t.sand}" stroke-width="34" stroke-linejoin="round" opacity="1"/>`;
      ground += `<path d="${d}" fill="${t.water}" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
      ground += `<path d="${d}" fill="none" stroke="#CFE8FF" stroke-width="2.2" stroke-dasharray="10 16" transform="translate(-14 4)"/>`;
    }
    if (wt.label) ground += `<text x="${wt.label.x}" y="${wt.label.y}" font-family="Onest" font-size="10" font-weight="800" fill="#CFE8FF" letter-spacing="1.6" transform="rotate(${wt.label.a || 0} ${wt.label.x} ${wt.label.y})">${wt.label.t}</text>`;
  }
  const plabel = night ? "#C7F2CF" : "#1F6E2A";
  for (const pk of spec.parks) {
    ground += `<path d="${smooth([...pk.pts, pk.pts[0]], 0.7)}" fill="${t.park}" ${ol(3)}/>`;
    if (pk.lake) ground += `<ellipse cx="${pk.lake.cx}" cy="${pk.lake.cy}" rx="${pk.lake.rx}" ry="${pk.lake.ry}" fill="${t.water}" ${ol(2.4)} transform="rotate(${pk.lake.rot || 0} ${pk.lake.cx} ${pk.lake.cy})"/>`;
    if (pk.label) ground += `<text x="${pk.label.x}" y="${pk.label.y}" font-family="Onest" font-size="8" font-weight="800" fill="${plabel}" text-anchor="middle">${pk.label.t}</text>`;
  }
  if (spec.extraGround) ground += spec.extraGround(t, night);
  for (const r of spec.roads) ground += `<path d="${smooth(r.pts)}" fill="none" stroke="${INK}" stroke-width="${r.w + 4}" stroke-linecap="round"/>`;
  for (const r of spec.roads) {
    const d = smooth(r.pts);
    ground += `<path d="${d}" fill="none" stroke="${t.road}" stroke-width="${r.w}" stroke-linecap="round"/><path d="${d}" fill="none" stroke="${t.roadLine}" stroke-width="1.5" stroke-dasharray="6 7" stroke-linecap="round"/>`;
  }
  const st = night ? "#C9D2FF" : "#3B47A5";
  for (const l of spec.labels) ground += `<text x="${l.x}" y="${l.y}" transform="rotate(${l.a} ${l.x} ${l.y})" font-family="Onest" font-size="7.5" font-weight="800" fill="${st}" text-anchor="middle" letter-spacing=".6">${l.t}</text>`;
  void roadPolys;
  return { ground, buildings: layers.map((l) => l.svg).join("") };
}

export function makeArt(spec: CitySpec): CityArt {
  const cache = new Map<boolean, { ground: string; buildings: string }>();
  return {
    key: spec.key,
    name: spec.name,
    tz: spec.tz,
    view: spec.view,
    places: spec.places,
    layers: (night) => {
      let v = cache.get(night);
      if (!v) {
        v = build(spec, night);
        cache.set(night, v);
      }
      return v;
    },
    finds: spec.finds,
    stories: spec.stories,
    street: spec.street,
    voice: spec.voice,
  };
}

export const NIGHT_BLOCKS = [{ top: "#4553B5", front: "#37439F" }, { top: "#4553B5", front: "#37439F" }, { top: "#4C5ABD", front: "#3B47A5" }, { top: "#4C5ABD", front: "#3B47A5" }, { top: "#FF8D7C", front: "#E5564D" }, { top: "#FFD86A", front: "#F0A81C" }];

export function nightTheme(ground: string, extra: Partial<Theme> = {}): Theme {
  return { ground, road: "#5D6CC9", roadLine: "#98A5EC", blocks: NIGHT_BLOCKS, win: "#FFD24A", winDim: "#2B3688", litRatio: 0.8, glowOp: 0.3, park: "#2F9A56", water: "#3D78D8", sand: "#8C86C0", ...extra };
}

export function story(sign: string, es: string, ru: string, about: string, words: string[]): StopStory {
  return { sign, en: es, ru, about, words, drawn: false };
}

export type { PersonSpec };

/** Local clock for a time zone, computed on the client. */
export function cityClock(tz: string, now = new Date()) {
  let label = "";
  try {
    label = new Intl.DateTimeFormat("ru-RU", { timeZone: tz, hour: "2-digit", minute: "2-digit", hour12: false }).format(now);
  } catch {
    label = new Intl.DateTimeFormat("ru-RU", { hour: "2-digit", minute: "2-digit", hour12: false }).format(now);
  }
  const hour = Number(label.slice(0, 2));
  return { label, night: hour >= 19 || hour < 7 };
}
