
const CITY: Record<string, string> = {
  en: "london",
  fr: "paris",
  es: "madrid",
  de: "berlin",
  zh: "beijing",
  it: "rome",
  world: "paris",
};

export function cityOf(language: string) {
  return CITY[language] || "paris";
}

/**
 * Percent of the full painting, foreground first, landmark last.
 * Sampled across the whole curve so the final node sits by the landmark.
 */
export const PATHS: Record<string, { x: number; y: number }[]> = {
  paris: [
    { x: 52, y: 94 },
    { x: 60, y: 82 },
    { x: 56, y: 70 },
    { x: 55, y: 58 },
    { x: 57, y: 46 },
    { x: 62, y: 34 },
    { x: 72, y: 24 },
  ],
  rome: [
    { x: 50, y: 94 },
    { x: 56, y: 80 },
    { x: 60, y: 66 },
    { x: 58, y: 52 },
    { x: 64, y: 38 },
    { x: 70, y: 24 },
  ],
  london: [
    { x: 54, y: 94 },
    { x: 58, y: 82 },
    { x: 62, y: 70 },
    { x: 64, y: 58 },
    { x: 66, y: 46 },
    { x: 65, y: 34 },
    { x: 63, y: 23 },
  ],
  madrid: [
    { x: 49, y: 94 },
    { x: 48, y: 82 },
    { x: 50, y: 70 },
    { x: 51, y: 58 },
    { x: 52, y: 46 },
    { x: 54, y: 34 },
    { x: 66, y: 23 },
  ],
  berlin: [
    { x: 46, y: 94 },
    { x: 52, y: 82 },
    { x: 56, y: 70 },
    { x: 58, y: 58 },
    { x: 60, y: 46 },
    { x: 64, y: 34 },
    { x: 72, y: 24 },
  ],
  beijing: [
    { x: 51, y: 94 },
    { x: 50, y: 82 },
    { x: 52, y: 70 },
    { x: 52, y: 58 },
    { x: 53, y: 46 },
    { x: 54, y: 34 },
    { x: 60, y: 24 },
  ],
};

export function pathSpots(language: string, count: number) {
  const line = PATHS[language] || PATHS[cityOf(language)] || PATHS.paris;
  if (count <= 1) return [line[0]];
  return Array.from({ length: count }, (_, index) => {
    const pos = (index / (count - 1)) * (line.length - 1);
    const i = Math.min(line.length - 2, Math.floor(pos));
    const f = pos - i;
    const a = line[i];
    const b = line[i + 1];
    return { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f };
  });
}

const INK = "#161B3D";
const LANDMARK: Record<string, string> = {
  london: `<rect x="252" y="150" width="26" height="130" fill="#FFD86A" stroke="${INK}" stroke-width="3"/><path d="M249 150 L265 112 L281 150Z" fill="#2E7BE0" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/><circle cx="265" cy="176" r="9" fill="#fff" stroke="${INK}" stroke-width="3"/><path d="M265 176 v-5 M265 176 l4 2" stroke="${INK}" stroke-width="2" stroke-linecap="round"/>`,
  paris: `<path d="M265 96 L246 280 H258 L265 226 L272 280 H284Z" fill="#FF8D7C" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/><path d="M252 210 H278 M256 170 H274" stroke="${INK}" stroke-width="3"/>`,
  madrid: `<rect x="236" y="196" width="60" height="84" fill="#FFD86A" stroke="${INK}" stroke-width="3"/><path d="M236 196 C246 160 286 160 296 196Z" fill="#FF6159" stroke="${INK}" stroke-width="3"/>`,
  berlin: `<rect x="230" y="200" width="70" height="80" fill="#DDE4FF" stroke="${INK}" stroke-width="3"/><rect x="236" y="186" width="58" height="14" fill="#79D13C" stroke="${INK}" stroke-width="3"/><path d="M244 280 V214 M258 280 V214 M272 280 V214 M286 280 V214" stroke="${INK}" stroke-width="3"/>`,
  beijing: `<path d="M226 200 H304 L292 186 H238Z" fill="#FF6159" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/><rect x="236" y="200" width="58" height="80" fill="#FFD86A" stroke="${INK}" stroke-width="3"/><path d="M230 236 H300 L290 224 H240Z" fill="#FF6159" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`,
};

function skyline(city: string) {
  const blocks = [
    [0, 210, 44], [40, 186, 36], [72, 226, 40], [108, 170, 30], [134, 204, 46], [176, 232, 40], [310, 196, 34], [340, 222, 30], [366, 180, 36],
  ]
    .map(([x, y, w], index) => {
      const h = 290 - y;
      const top = index % 3 === 0 ? "#6877D6" : index % 3 === 1 ? "#5C6BCB" : "#8C9AE6";
      let windows = "";
      for (let row = y + 12; row < 270; row += 18) windows += `<rect x="${x + 8}" y="${row}" width="6" height="7" rx="1" fill="#FFD24A" opacity="${(row + x) % 3 ? 1 : 0.35}"/>`;
      return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${top}" stroke="${INK}" stroke-width="3"/>${windows}`;
    })
    .join("");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
<rect width="400" height="300" fill="#CFE8FF"/>
<circle cx="72" cy="78" r="26" fill="#FFC22E" stroke="${INK}" stroke-width="3"/>
<path d="M276 70 h46 a14 14 0 0 0 0 -28 a20 20 0 0 0 -38 -6 a14 14 0 0 0 -8 34Z" fill="#fff" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>
${blocks}${LANDMARK[city] || ""}
<rect x="-4" y="278" width="408" height="30" fill="#79D13C" stroke="${INK}" stroke-width="3"/>
</svg>`;
}

const cache = new Map<string, string>();

/** Flat city backdrop (style 1): plain sky, outlined skyline, one landmark. No photos, no gradients. */
export function CityScene({ language = "fr", lesson, cityKey }: { cityKey?: string; language?: string; eager?: boolean; lesson?: boolean }) {
  const city = cityKey || cityOf(language);
  if (lesson) return (
    <div className="city-backdrop lesson-city" aria-hidden>
      <img src={`/art/${city}-720.webp`} alt="" />
    </div>
  );
  let svg = cache.get(city);
  if (!svg) {
    svg = skyline(city);
    cache.set(city, svg);
  }
  return (
    <div className="city-backdrop" aria-hidden>
      <div className="city-backdrop-art" dangerouslySetInnerHTML={{ __html: svg }} />
    </div>
  );
}
