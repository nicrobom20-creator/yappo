/** Hand-drawn Yappo parrot, style 1 (flat, 3px+ ink outline). Returns an SVG string, cached per pose. */
export type ParrotPose = "idle" | "point" | "celebrate";

const C = {
  ink: "#161B3D", body: "#79D13C", belly: "#BDEB7A", wing: "#5FB82A",
  c1: "#FF6159", c2: "#FFC22E", c3: "#2E7BE0", cheek: "#FF8F86",
};
const O = `stroke="${C.ink}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"`;
const cap = (len: number, w: number, ang: number, ox: number, oy: number, fill: string) =>
  `<g transform="translate(${ox} ${oy}) rotate(${ang})"><rect x="${-w / 2}" y="0" width="${w}" height="${len}" rx="${w / 2}" fill="${fill}" ${O}/></g>`;
const up = (len: number, w: number, ang: number, ox: number, oy: number, fill: string) =>
  `<g transform="translate(${ox} ${oy}) rotate(${ang}) scale(1 -1)"><rect x="${-w / 2}" y="0" width="${w}" height="${len}" rx="${w / 2}" fill="${fill}" ${O}/></g>`;
const eye = (x: number, y: number) =>
  `<circle cx="${x}" cy="${y}" r="16" fill="#fff" ${O}/><circle cx="${x + 2}" cy="${y + 1}" r="8" fill="${C.ink}"/><circle cx="${x + 5}" cy="${y - 2}" r="2.8" fill="#fff"/>`;
const foot = (x: number) => {
  const d = `M${x} 222 v14 M${x} 236 l-11 7 M${x} 236 l0 9 M${x} 236 l11 7`;
  return `<path d="${d}" stroke="${C.ink}" stroke-width="12" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="${d}" stroke="${C.c2}" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`;
};
const MIRROR = "matrix(-1 0 0 1 240 0)";
const hangingWing = `${cap(26, 14, 14, 56, 206, C.c1)}${cap(26, 14, 0, 70, 210, C.c2)}<path d="M72 128 C54 150 48 190 62 222 C74 218 86 190 86 150 Z" fill="${C.wing}" ${O}/>`;
const raisedFeathers = `${up(54, 22, 68, 196, 112, C.c1)}${up(62, 22, 40, 196, 112, C.c2)}${up(54, 22, 14, 196, 112, C.c1)}`;
const raisedBase = `<g transform="translate(166 152) rotate(40)"><path d="M-17 0 C-26 -30 -16 -56 0 -62 C16 -56 26 -30 17 0 Z" fill="${C.wing}" ${O}/></g>`;

function build(pose: ParrotPose, title?: string) {
  const right = pose === "idle" ? "" : raisedFeathers;
  const leftRaised = pose === "celebrate" ? `<g transform="${MIRROR}">${raisedFeathers}</g>` : "";
  const leftWing = pose === "celebrate" ? `<g transform="${MIRROR}">${raisedBase}</g>` : hangingWing;
  const rightWing = pose === "idle" ? `<g transform="${MIRROR}">${hangingWing}</g>` : raisedBase;
  const mouth = pose === "celebrate"
    ? `<path d="M112 120 Q122 134 132 120" fill="${C.c1}" stroke="${C.ink}" stroke-width="3" stroke-linejoin="round"/>`
    : `<path d="M114 124 Q122 130 130 124" stroke="${C.ink}" stroke-width="3" fill="none" stroke-linecap="round" opacity=".55"/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-16 8 280 282" ${title ? `role="img" aria-label="${title}"` : `aria-hidden="true"`} focusable="false">
<g class="p-tail">${cap(58, 20, 30, 124, 208, C.c2)}${cap(58, 20, -30, 116, 208, C.c3)}${cap(62, 22, 0, 120, 208, C.c1)}</g>
<g class="p-wing-r">${right}</g><g class="p-wing-l">${leftRaised}</g>
<path d="M120 40 C160 40 180 70 178 102 C176 120 168 132 168 152 C168 192 150 224 120 226 C90 224 72 192 72 152 C72 132 64 120 62 102 C60 70 80 40 120 40 Z" fill="${C.body}" ${O}/>
<ellipse cx="121" cy="180" rx="30" ry="38" fill="${C.belly}"/>
<path d="M104 168 q6 6 12 0 M124 168 q6 6 12 0 M114 190 q6 6 12 0 M104 208 q6 6 12 0 M124 208 q6 6 12 0" stroke="${C.body}" stroke-width="3" fill="none" stroke-linecap="round"/>
${leftWing}<g class="p-wave">${rightWing}</g>
<g class="rig-eye">${eye(98, 92)}</g><g class="rig-eye">${eye(146, 92)}</g>
<ellipse cx="82" cy="116" rx="7" ry="5" fill="${C.cheek}"/><ellipse cx="162" cy="116" rx="7" ry="5" fill="${C.cheek}"/>
${pose === "celebrate" ? mouth : ""}
<ellipse class="rig-mouth" opacity="0" cx="122" cy="137" rx="10" ry="9" fill="#e46a72" stroke="#161B3D" stroke-width="4"/>
<g class="p-beak"><path d="M106 106 C106 96 138 96 138 106 C138 124 130 134 122 142 C114 134 106 124 106 106 Z" fill="${C.c2}" ${O}/>
<path d="M112 110 q4 -4 8 0" stroke="${C.ink}" stroke-width="3" fill="none" stroke-linecap="round" opacity=".55"/>
${pose === "celebrate" ? "" : mouth}</g>
${up(22, 12, -22, 114, 42, C.c1)}${up(28, 12, 0, 122, 42, C.c2)}${up(22, 12, 22, 130, 42, C.c1)}
<path d="M60 104 C54 26 186 26 180 104" fill="none" stroke="${C.ink}" stroke-width="15" stroke-linecap="round"/><path d="M60 104 C54 26 186 26 180 104" fill="none" stroke="${C.c3}" stroke-width="7" stroke-linecap="round"/>
<rect x="44" y="84" width="26" height="42" rx="12" fill="${C.c1}" ${O}/><rect x="170" y="84" width="26" height="42" rx="12" fill="${C.c1}" ${O}/>
<rect x="51" y="95" width="9" height="20" rx="4.5" fill="${C.ink}"/><rect x="180" y="95" width="9" height="20" rx="4.5" fill="${C.ink}"/>
${foot(100)}${foot(142)}
</svg>`;
}

const cache = new Map<ParrotPose, string>();
export function parrotSvg(pose: ParrotPose = "idle"): string {
  let svg = cache.get(pose);
  if (!svg) {
    svg = build(pose);
    cache.set(pose, svg);
  }
  return svg;
}
/** Inner markup (no outer <svg>) for nesting inside another SVG. */
export function parrotInner(pose: ParrotPose = "idle"): string {
  return parrotSvg(pose).replace(/^<svg[^>]*>/, "").replace(/<\/svg>$/, "");
}
export const PARROT_VIEWBOX = "-16 8 280 282";
