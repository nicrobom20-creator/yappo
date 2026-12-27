import { LondonWingsPin } from "./LondonWings";

/** All pieces use the character's own SVG coordinate system. */
const ink = "#161b3d", gold = "#ffc83d", ivory = "#fff4d8";
const hats = {
  beret: <g transform="rotate(-12)"><path d="M-69 0Q-89-36-15-44L0-54L8-45Q83-46 65-6Z" fill="#6688de"/><path d="M-56-8H56V4H-56Z" fill="#314c91"/></g>,
  cap: <><path d="M-56 1Q-53-48 1-48Q53-45 58 1" fill="#499ad7"/><path d="M-56-7Q17-17 84 1L83 11H-53Z" fill="#3454ad"/><circle cy="-29" r="9" fill={gold}/></>,
  beanie: <><circle cy="-55" r="14" fill={ivory}/><path d="M-54-3Q-51-53 0-51Q52-51 54-3Z" fill="#ca4869"/><rect x="-61" y="-17" width="122" height="24" rx="10" fill="#f37187"/><path d="M-36-12V0M-20-12V0M-4-12V0M12-12V0M28-12V0" stroke="#a1325c" strokeWidth="3"/></>,
  sunhat: <><path d="M-52-5L-40-45H37L52-5" fill="#ffd985"/><path d="M-47-21H47V-9H-47Z" fill="#fa7371"/><ellipse rx="88" ry="12" fill="#ffdf91"/></>,
  holly: <g transform="translate(57 -4)"><path d="M0 0L-44-13L-29-21L-32-37L-14-26L-6-32ZM0 0L30-29L30-11L43-2L23 5L23 16Z" fill="#59cb83"/><circle r="13" fill="#ff545d"/></g>,
  crown: <><path d="M-54 1L-65-49L-28-28L0-65L29-28L65-49L54 1Z" fill={gold}/><path d="M-49-12H50" stroke="#bf6e31"/><path d="M0-42L12-27L0-12L-12-27Z" fill="#ff6456"/></>,
};

function Face({ item, width }: {item: string; width: number}) {
  const size = width * .89;
  if (item === "glasses" || item === "shades") return <>
    <path d={`M${-1.6*width} 0H${-width-size}M-6 0Q0-8 6 0M${1.6*width} 0H${width+size}`} fill="none"/>
    {[-width,width].map(x => <g key={x}>
      <circle cx={x} r={size} fill={item === "shades" ? "#242750" : "#91dcff33"}/>
      <path d={`M${x-size*.57} -4l8 -8`} stroke="white" strokeWidth="3"/>
    </g>)}
  </>;
  if (item === "bloom") return <g transform={`translate(${-width-32} -26)`}>
    {[0,72,144,216,288].map(a => <circle key={a} transform={`rotate(${a})`} cy="-14" r="11" fill="#ff7ca3" strokeWidth="3"/>)}
    <circle r="10" fill={gold}/>
  </g>;
  return <>{[-1,1].map(side => item === "earrings"
    ? <path key={side} transform={`translate(${(width+35)*side} 34)`} d="M0 0Q-21 27 0 29Q21 27 0 0Z" fill={gold}/>
    : item === "blush" ? <ellipse key={side} cx={side*(width+16)} cy="23" rx="15" ry="8" fill="#ff718b" stroke="none"/> : null)}</>;
}

const jackets: Record<string,string> = { trench:"#dea567", hoodie:"#438be8", linen:ivory, wrap:"#ff6159", cape:"#b83353" };
const neck: Record<string,string> = { scarf:"#46b1eb", ribbon:"#fc657c", velvet:"#9c5eb8" };
export const pins: Record<string,string> = {
  london:"LON",newyork:"NYC",sydney:"SYD",rome:"ROM",edinburgh:"EDI",
  seville:"SVQ",madrid:"MAD",mexico:"MEX",buenosaires:"BUE",barcelona:"BCN",
  paris:"PAR",lyon:"LYS",brussels:"BRU",nice:"NCE",montreal:"YUL",
  hamburg:"HAM",berlin:"BER",vienna:"VIE",munich:"MUC",salzburg:"SZG",
  xian:"XIY",beijing:"BJS",shanghai:"SHA",chengdu:"CTU",hangzhou:"HGH",venice:"VCE",
};
function Accessory({ item }: {item: string}) {
  const code = pins[item.slice(4)];
  if (item.startsWith("pin-") && code) return <g transform="translate(51 24) rotate(10)">
    <path d="M-14 8L-19 39L0 29L19 39L14 8" fill="#ff6461"/>
    <circle r="28" fill={gold}/><circle r="22" stroke="none" fill={["#2b4785","#146363","#823d74"][code.charCodeAt(1)%3]}/>
    <text y="6" fill={ivory} textAnchor="middle" fontFamily="Arial,sans-serif" fontWeight="900" fontSize="17" stroke="none">{code}</text>
  </g>;
  if (item === "satchel") return <><path d="M-46 0L53 64" stroke="#78452f" strokeWidth="10"/><rect x="19" y="33" width="63" height="50" rx="11" fill="#c06c39"/><path d="M20 46L50 62L81 46" fill="#e79452"/><rect x="45" y="51" width="12" height="15" rx="4" fill={gold}/></>;
  if (item === "star") return <path transform="translate(67 -44)" d="M0-24L8-7L27-5L12 8L16 26L0 17L-17 26L-12 8L-26-5L-8-7Z" fill={gold}/>;
  if (item === "lantern") return <g transform="translate(72 8)"><rect x="-18" y="-3" width="36" height="45" rx="7" fill="#ffe876"/><path d="M-23 0L0-20L23 0ZM-19 41H19" fill="#ed6047"/><circle cy="20" r="8" stroke="none" fill={ivory}/></g>;
  if (item === "snow") return <g transform="translate(45 30)">{[0,60,120].map(a=><path key={a} transform={`rotate(${a})`} d="M0-21V21M-7-17L0-10L7-17M-7 17L0 10L7 17" stroke="#c0f7ff" fill="none"/>)}</g>;
  if (item === "signet") return <g transform="translate(-65 41)"><circle r="18" fill={gold}/><path d="M0-11L9 0L0 11L-9 0Z" fill="#69e1ab"/></g>;
  return null;
}

export function Outfit({ items, bird, head, studio = false }: {items: string[]; bird: boolean; head: boolean; studio?: boolean}) {
  const includes = (id: string) => items.includes(id);
  const hat = (Object.keys(hats) as (keyof typeof hats)[]).find(includes);
  const jacket = Object.keys(jackets).find(includes);
  const collar = Object.keys(neck).find(includes);
  const face = ["bloom","glasses","shades","earrings","blush"].find(includes);
  return <g stroke={ink} strokeWidth="5" strokeLinejoin="round" strokeLinecap="round" data-worn={items.join(" ")}>
    {head ? <>
      {hat && <g transform={studio ? "translate(0 -38) scale(.91)" : bird ? "translate(120 58) scale(.86)" : "translate(140 87)"}>{hats[hat]}</g>}
      {face && <g transform={studio ? undefined : bird ? "translate(122 92)" : "translate(140 140)"}><Face item={face} width={studio ? (bird ? 22 : 26) : bird ? 24 : 48}/></g>}
    </> : <g transform={studio ? undefined : bird ? "translate(120 149) scale(.78 .91)" : "translate(140 198) scale(1 .72)"}>
      {jacket && <g>
        <path d={jacket==="cape" ? "M-50 0L-85 89L0 75L85 89L50 0Z" : "M-51-3Q-81 85 0 85Q81 85 51-3Z"} fill={jackets[jacket]}/>
        {jacket === "hoodie" ? <path d="M-16 0V30M16 0V30M-25 67L-15 45H15L25 67Z" fill="#2872ca"/> :
          <path d="M-35 0L0 33L35 0M0 33V80M12 47h2M12 62h2" fill={ivory}/>}
      </g>}
      {collar && <g fill={neck[collar]}>
        {collar !== "ribbon" && <path d="M22 0L43 1L57 53L32 58Z"/>}
        <rect x="-58" y="-8" width="116" height={collar === "ribbon" ? 14 : 23} rx="10"/>
      </g>}
      {includes("bowtie") && <g fill="#e93453"><path d="M-34-12L0 2L34-12V25L0 11L-34 25Z"/><circle cy="5" r="10" fill="#ff8590"/></g>}
      {items.map(item => <Accessory key={item} item={item}/>)}
      {includes("pin-london-trip") && <g transform={studio ? undefined : bird ? "translate(0 6) scale(1 .86)" : "translate(0 13) scale(.72 1)"}>
        <LondonWingsPin />
      </g>}
    </g>}
  </g>;
}
