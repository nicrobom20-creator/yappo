// Procedural city paintings for the night map. Coordinates are in the 360 × 590 design grid.
// Run node scripts/city-art.mjs to emit the SVG sources as a JSON dictionary.
const windows = (x,y,n,m,dx,dy) => Array.from({length:n*m},(_,i)=>
  `<rect x="${x+dx*(i%n)}" y="${y+dy*Math.floor(i/n)}" width="7" height="13" rx="3" stroke-width="1" fill="#ffe499"/>`).join('')
const arches = (x,y,n) => Array.from({length:n},(_,i)=>
  `<path transform="translate(${x+30*i} ${y})" d="M0 33V14Q10-6 20 14V33Z" stroke-width="2" fill="#693e66"/>`).join('')
const castle = (pairs, color) => pairs.map(([x,h])=>
  `<g transform="translate(${180+x} ${452-h})"><path d="M-26 ${h}L-13 22L0 0L13 22L26 ${h}Z" fill="${color}"/><path d="M-6 3H6M0-5V10" stroke="#ffdf77"/>${windows(-4,39,1,4,0,26)}</g>`).join('')
function atom() {
 const points = [[180,199],[119,251],[240,251],[180,317],[95,361],[266,361],[180,405]]
 const edges = [[0,1],[0,2],[0,3],[1,3],[1,4],[2,3],[2,5],[3,4],[3,5],[3,6],[4,6],[5,6]]
 return edges.map(([a,b])=>`<path d="M${points[a]}L${points[b]}" stroke="#a1bafb" stroke-width="7"/>`).join('')+
 points.map(([x,y])=>`<circle cx="${x}" cy="${y}" r="22" fill="#8b9ed4"/><circle cx="${x-6}" cy="${y-8}" r="6" fill="#ffe4ab" stroke="none"/>`).join('')
}
function pagoda() {
 return Array.from({length:5},(_,i)=>`<g transform="translate(180 ${351-34*i}) scale(${1-i*.1})"><path d="M-50 38V0H50V38Z" fill="#eb7e62"/>${windows(-35,14,5,1,16,15)}<path d="M-80 3Q-23-1 0-43Q23-1 80 3Z" fill="#4c91a0"/></g>`).join('')
}
function dome() {
 let grid = ''
 for(let i=-5;i<=5;i++) {
   let h=Math.sqrt(111*111-400*i*i)
   grid+=`<path d="M${180+i*20} ${353-h}v${2*h}" stroke="#ede9f7" stroke-width="2"/>`
 }
 return '<circle cx="180" cy="353" r="111" fill="#798ad0"/>'+grid+`<g transform="rotate(58 180 353)">${grid}</g><g transform="rotate(-58 180 353)">${grid}</g>`
}
function palm(x,y) {
 return `<g transform="translate(${x} ${y})"><path d="M0 15L5-110" stroke-width="11"/><path d="M4-110Q-15-160-54-106Q-20-119 4-110Q-50-110-38-63Q-17-94 4-110Q39-120 59-89Q55-140 4-110Q38-120 46-158Q5-160 4-110" fill="#36878c"/></g>`
}
const oldCities = {
barcelona: [7, castle([[-71,167],[-25,221],[25,221],[71,167]],'#e79965') + '<path d="M124 447L180 294L236 447Z" fill="#996882"/><circle cx="180" cy="370" r="13" fill="#fadb85"/>'],
brussels: [10, '<path d="M130 454L179 353L230 454" fill="#857db3"/>' + atom()],
buenosaires: [6, '<path d="M153 454L165 241L180 209L195 241L207 454Z" fill="#ffdfa1"/><path d="M180 210V452H206L195 241Z" fill="#c88a7b"/><path d="M170 258v14M187 258v14"/><path d="M130 452h100" stroke-width="14" stroke="#cf796c"/>'],
chengdu: [19, '<path d="M118 456Q174 347 157 248H195Q178 347 232 456" fill="#688bc6"/><path d="M174 160V282" stroke="#ffc968" stroke-width="7"/><path d="M126 248Q174 275 224 248L204 294H147Z" fill="#ff9262"/><ellipse cx="175" cy="247" rx="50" ry="15" fill="#ffdf81"/><path d="M145 237L153 218H196L208 237Z" fill="#6283b9"/>'],
hangzhou: [20, '<path d="M0 458Q165 293 360 458Z" fill="#35477c"/>'+pagoda()],
mexico: [5, '<path d="M54 448V387H75V366H100V343H260V366H285V387H306V448Z" fill="#ffb772"/><path d="M85 343Q93 249 156 255V221H198V255Q268 252 275 343Z" fill="#eb824d"/><path d="M135 337Q137 272 174 255Q223 282 222 337M98 341H265M70 388H290" fill="none" stroke="#ffe494"/>'+windows(119,364,5,2,27,34)],
montreal: [9, '<path d="M42 451Q126 375 208 426L291 458Z" fill="#477689"/><path d="M105 424L152 253L252 448Z" fill="#4a537b"/>'+dome()],
munich: [13, '<path d="M65 438V293H295V438Z" fill="#cc7759"/>'+[90,268].map(x=>'<path transform="translate('+x+' 0)" d="M-25 446V266Q-36 213 0 202Q36 213 25 266V446Z" fill="#ffc585"/><path transform="translate('+x+' 0)" d="M-28 251Q-40 213 0 194Q40 213 28 251Z" fill="#4db9ad"/>'+windows(x-11,276,2,5,14,30)).join('')+'<path d="M132 441V365L180 312L228 365V441Z" fill="#b46d69"/><circle cx="180" cy="375" r="18" fill="#ffda91"/>'],
nice: [11, '<path d="M77 454V370H112V319Q185 251 248 319V370H297V454" fill="#ffe5aa"/><path d="M103 319Q111 252 177 247V221H187V247Q245 246 259 319Z" fill="#f58a94"/>'+windows(140,337,4,3,25,33)+palm(46,437)+palm(303,431)],
rome: [3, '<path d="M35 437V288Q88 255 166 271L199 314L238 323L249 359L325 374V436Q180 468 35 437Z" fill="#f6ad71"/><path d="M42 333Q104 316 200 330M35 386Q167 367 321 392" fill="none" stroke="#96525b"/>'+arches(48,291,4)+arches(48,340,6)+arches(48,397,9)],
salzburg: [15, '<path d="M-5 440L72 254L122 320L206 210L365 443Z" fill="#64569b"/><path d="M137 302L207 210L279 315L223 286L202 306L185 276Z" fill="#d4d7ed"/><path d="M0 458Q174 291 360 458Z" fill="#314675"/><path d="M49 395V341H69V315H98V344H130V306H202V335H238V312H269V381Z" fill="#ffe3ad"/>'+windows(84,352,9,1,19,14)],
shanghai: [18, '<path d="M117 457L165 353V222H190V353L240 457M179 179V286" fill="#8b8bbe" stroke="#98b9ff" stroke-width="7"/><path d="M177 154V210" stroke="#ffc76c"/>'+[228,337].map((y,i)=>'<circle cx="178" cy="'+y+'" r="'+(i?44:25)+'" fill="#eb6380"/><path transform="translate(178 '+y+')" d="M-21-5Q0-21 21-5" fill="none" stroke="#ffc879" stroke-width="6"/>').join('')],
vienna: [14, '<path d="M46 456V370L103 272L166 362L213 306L288 380V456Z" fill="#ffe5b8"/><path d="M34 373L99 254L174 374Z" fill="#529999"/>'+castle([[32,272]],'#ffba79')+arches(59,392,4)],
}
const assets = {}
const marks = {
edinburgh: '<path fill="#343567" d="M0 450Q165 235 360 453Z"/><path fill="#8f6484" d="M75 366V309H96V285H129V308H157V267H176L186 238L195 267H213V316H233V283H270V376L218 357H117Z"/><path d="M180 248V208l29 8-29 11" fill="#ffb24c"/>',
seville: '<path d="M48 451V374H290V451ZM127 421V236H144V196H156L162 161L169 196H181V236H198V421Z" fill="#cb8067"/><path d="M142 237H184M138 275H187M138 288H187" stroke="#ffd484"/><path d="M135 448V387Q160 338 189 387V448" fill="#302753"/>',
lyon: '<path d="M0 459Q200 230 360 461Z" fill="#42316c"/><path d="M77 391V257L96 208L114 257V316L168 276L219 316V256L240 198L259 256V390Z" fill="#e69f92"/><circle cx="168" cy="324" r="15" fill="#ffe38d"/><path d="M160 384V363Q169 346 177 363V384M96 264V281M238 250V272" fill="#433578"/>',
hamburg: '<path d="M57 450V304Q116 345 164 299T285 228V450Z" fill="#79a1dc"/><path d="M57 355H285V449H57Z" fill="#b55b55"/><path d="M58 324L144 355M143 313L219 354M207 266L283 316M246 261L284 284" stroke="#ddeeff"/>',
venice: '<path fill="#d78a6d" d="M215 453V237H244V454Z"/><path fill="#75baae" d="M210 238L230 174L249 238Z"/><path fill="#ffdda1" d="M209 240H251V276H209Z"/><path fill="#eeb084" d="M22 448V399Q143 301 326 404L325 455H286Q168 350 59 455Z"/><path d="M94 361V317L168 272L236 317V366Z" fill="#ffdfa1"/>',
xian: '<path d="M42 459V391H319V459M96 396V304H263V396Z" fill="#a84d4a"/><path d="M52 340Q116 323 128 280H225Q243 326 308 339ZM76 290Q148 272 180 215Q209 272 284 290Z" fill="#38758a"/><path d="M179 217V184M44 340H319M69 290H288" stroke="#ffd580"/><path fill="#22234b" d="M143 457V430Q179 384 215 430V457"/>'
}
const keys=[...Object.keys(marks), ...Object.keys(oldCities)]
for(const [idx,key] of keys.entries()){
 const i=oldCities[key]?.[0] ?? idx; let seed=oldCities[key]?i+56:i+710,rand=()=>((seed=seed*16807%2147483647)/2147483647)
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 590"><defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#0b1037"/><stop offset=".46" stop-color="hsl(${223+i*17%65},55%,45%)"/><stop offset=".68" stop-color="#ef866f"/><stop offset="1" stop-color="#18275a"/></linearGradient></defs><rect width="360" height="590" fill="url(#sky)"/><circle cx="247" cy="182" r="38" fill="#ffde97"/>`
 for(let j=0;j<90;j++)svg+=`<circle cx="${rand()*360}" cy="${rand()*260}" r="${rand()*1.5}" fill="white" opacity=".7"/>`
 for(let k=0;k<2;k++)for(let x=-5;x<360;){
 const y=Math.round(285+rand()*105+k*44),w=22+Math.round(rand()*36)
 svg+=`<rect x="${x}" y="${y}" width="${w}" height="170" fill="${['#423e88','#333470','#191e4c','#20275b'][2*k+(rand()>.5?1:0)]}"/>`
 for(let a=x+6;a<x+w-5;a+=10)for(let b=y+8;b<455;b+=14)if(rand()>.36)svg+=`<rect x="${a}" y="${b}" width="4" height="7" rx="1" fill="${rand()>.55?'#ffcd76':'#888cde'}"/>`
 x+=w
 }
 svg+='<g stroke="#1b2049" stroke-linejoin="round" stroke-width="4">'+(marks[key] || oldCities[key][1])+'</g>'
 const coords={edinburgh:[106,326,8],lyon:[124,349,2],seville:[143,249,3],hamburg:[74,370,13],venice:[112,321,7],xian:[111,356,9]}[key]
 if(coords)for(let j=0;j<coords[2];j++)svg+='<rect x="'+(coords[0]+j*16)+'" y="'+coords[1]+'" width="7" height="14" rx="3" fill="#ffe8a0"/>'
 svg+='<rect y="455" width="360" height="135" fill="#141b46"/>'
 for(let j=0;j<90;j++)svg+=`<rect x="${rand()*360}" y="${458+rand()*132}" width="${rand()*33}" height="2" fill="${rand()>.75?'#ffbc88':'#7b84f7'}" opacity=".46"/>`
 assets['art/'+key+'-720']=svg+'</svg>'
}
console.log(JSON.stringify(assets))
