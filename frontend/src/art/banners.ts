/** Flat banners for the list view of a city (390x118). Drawn once as SVG data URLs. */
import { INK } from "./london";

const o = `stroke="${INK}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"`;
const r = (x: number, y: number, w: number, h: number, f: string) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${f}" ${o}/>`;
const p = (d: string, f: string) => `<path d="${d}" fill="${f}" ${o}/>`;
const c = (x: number, y: number, rad: number, f: string) => `<circle cx="${x}" cy="${y}" r="${rad}" fill="${f}" ${o}/>`;

const SCENES: Record<string, { bg: string; ground: string; art: string }> = {
  madrid: {
    bg: "#FFD9A8", ground: "#E5564D",
    art:
      r(170, 36, 50, 66, "#FFE3A0") + p("M166 36 L195 14 L224 36Z", "#2E7BE0") + c(195, 54, 9, "#fff") +
      r(70, 52, 40, 50, "#F4E2B4") + p("M72 52 C72 28 108 28 108 52Z", "#2E7BE0") + c(90, 24, 4, "#FFC22E") +
      r(262, 66, 80, 36, "#FFE3A0") + p("M268 66 L302 44 L336 66Z", "#FFF5DE") + [274, 288, 302, 316, 330].map((x) => r(x - 2, 68, 5, 32, "#fff")).join(""),
  },
  mexico: {
    bg: "#D9F5A8", ground: "#79D13C",
    art:
      p("M20 102 L74 44 L128 102Z", "#8C9AE6") + p("M60 58 L74 44 L88 58 L80 54 L74 62 L68 54Z", "#fff") +
      r(150, 56, 90, 46, "#E8D3B0") + r(146, 34, 24, 68, "#E8D3B0") + r(220, 34, 24, 68, "#E8D3B0") + p("M144 34 L158 16 L172 34Z M218 34 L232 16 L246 34Z", "#3FC1B0") + p("M180 56 C180 34 210 34 210 56Z", "#3FC1B0") +
      p("M270 102 L370 102 L360 88 L280 88Z", "#E5564D") + r(286, 66, 4, 22, "#6B3F2A") + r(350, 66, 4, 22, "#6B3F2A") + p("M280 66 C300 40 340 40 360 66Z", "#FFD86A") + c(300, 62, 5, "#FF6159") + c(320, 56, 5, "#fff") + c(340, 62, 5, "#FF6159"),
  },
  buenosaires: {
    bg: "#D8E4FF", ground: "#FFC22E",
    art:
      p("M62 102 L65 30 L70 14 L75 30 L78 102Z", "#fff") +
      r(130, 58, 46, 44, "#2E7BE0") + p("M126 58 H180 L172 44 H134Z", "#FF6159") + r(176, 70, 46, 32, "#FFC22E") + p("M172 70 H226 L218 58 H180Z", "#2E7BE0") + r(222, 54, 46, 48, "#FF6159") + p("M218 54 H272 L264 40 H226Z", "#2F3A8F") +
      c(326, 60, 10, "#F4B58C") + p("M308 102 L312 74 H340 L344 102Z", "#161B3D") + c(358, 64, 8, "#E39B72") + p("M346 102 L350 76 H368 L372 102Z", "#FF6159"),
  },
  barcelona: {
    bg: "#FFF0B8", ground: "#FFE3A0",
    art:
      [60, 90, 130, 160].map((x, i) => r(x, 38 + (i % 2) * 12, 18, 64 - (i % 2) * 12, "#F4D9A0") + p(`M${x - 2} ${38 + (i % 2) * 12} L${x + 9} ${14 + (i % 2) * 12} L${x + 20} ${38 + (i % 2) * 12}Z`, "#79D13C")).join("") + r(104, 58, 24, 44, "#F4D9A0") +
      r(250, 74, 140, 28, "#4FA3FF") + p("M300 102 V80 C320 80 330 70 330 60 C316 60 306 68 300 80Z", "#fff") + p("M340 102 V86 H368 V102Z", "#FF6159") + p("M334 86 C340 70 372 70 378 86Z", "#FF6159"),
  },
};

function skyline(key: string) {
  let h = 0;
  for (const ch of key) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  const cols = ["#FFD86A", "#FF8D7C", "#8C9AE6", "#B8F07A", "#FFF5DE"];
  let art = "";
  for (let i = 0; i < 7; i++) {
    const w = 38 + ((h >> i) % 20), x = 6 + i * 54, ht = 30 + ((h >> (i + 2)) % 44);
    art += r(x, 102 - ht, w, ht, cols[(h + i) % cols.length]);
  }
  return { bg: "#E8FBCF", ground: "#79D13C", art };
}

const cache = new Map<string, string>();
export function bannerUrl(key: string): string {
  let url = cache.get(key);
  if (!url) {
    const s = SCENES[key] || skyline(key);
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 390 118" preserveAspectRatio="xMidYMid slice"><rect width="390" height="118" fill="${s.bg}"/><circle cx="352" cy="26" r="13" fill="#FFC22E" ${o}/>${s.art}<rect x="-4" y="102" width="398" height="20" fill="${s.ground}" ${o}/></svg>`;
    url = `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
    cache.set(key, url);
  }
  return url;
}
