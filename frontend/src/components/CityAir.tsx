import { useEffect, useRef } from "react";
import { useMotionPreference } from "../lib/motion";
import { useMinimal } from "../lib/presentation";
import "./cityAir.css";

// Co-ordinates refer to the unscaled 508 x 1024 London illustration. The
// overlay and its backdrop both use a centered "cover" crop.
function Thames() {
  return <svg className="river-light" viewBox="0 0 508 1024" preserveAspectRatio="xMidYMid slice">
    {[[374,284],[438,284],[319,296],[475,283],[180,244],[149,239],[72,233]].map(([x,y],i) =>
      <g key={x} transform={`translate(${x} ${y})`}>
        <path className="river-ripple" style={{animationDelay:-i*.61+"s"}}
          d="M-8 0h15m-12 6H5M-11 13H7m-12 5h9m-17 5h17m-11 5H8m-11 5h16"
          fill="none" stroke="#fff2b7" strokeWidth="1.7" strokeLinecap="round"/>
      </g>)}
    {[[269,445],[176,521],[443,133],[337,601],[73,705],[418,586]].map(([x,y],i) =>
      <circle className="window-lamp" key={x} cx={x} cy={y} r={i===2?13:18} style={{animationDelay:-i*.82+"s"}} fill="#ffb748"/>)}
  </svg>;
}

function StreetLife({ london, indoors, rain }: {london:boolean; indoors:boolean; rain:boolean}) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const target = box.current;
    if (!target) return;
    const app = window.Telegram?.WebApp;
    let active = !(app && "isActive" in app && app.isActive === false);
    let visible = true;
    const sync = () => target.classList.toggle("sleeping", document.hidden || !active || !visible);
    const wake = () => { active = true; sync(); };
    const sleep = () => { active = false; sync(); };
    const watch = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; sync(); });
    watch.observe(target);
    document.addEventListener("visibilitychange", sync);
    app?.onEvent?.("deactivated", sleep);
    app?.onEvent?.("activated", wake);
    sync();
    return () => {
      watch.disconnect();
      document.removeEventListener("visibilitychange", sync);
      app?.offEvent?.("deactivated", sleep);
      app?.offEvent?.("activated", wake);
    };
  }, []);
  return <div ref={box} aria-hidden="true" className="city-air">
    {london && <Thames/>}
    {rain && <i className="light-rain"/>}
    {!indoors && <>
      <div className="sky-flight">
        {[0,1,2].map(n => <svg key={n} viewBox="0 0 35 18">
          <g className="gull"><path d="M0 1Q11 -1 17.5 8Q25 -1 35 1Q25 2 17.5 12Q11 3 0 1Z"/></g>
        </svg>)}
      </div>
      {!rain && [0,1,2].map(n => <span className="city-leaf" key={n}>
        <svg viewBox="0 0 18 32">
          <path fill="#d78a3c" d="M17 0C14 6 18 24 2 28C-4 14 7 11 17 0"/>
          <path fill="#ffcd60" d="M17 0C14 6 18 24 2 28L7 19Z"/>
          <path fill="none" stroke="#ffe293" d="M1 31Q4 22 13 10"/>
        </svg>
      </span>)}
    </>}
    {[8,18,35,62,81,91].map((x,i) => <span className="lamplight" key={x} style={{
      left:x+"%", top: (indoors?75:61) - ((i*11)%24)+"%", animationDelay:-(i*2.7)+"s",
    }}/>)}
  </div>;
}

export function CityAir({ london = false, indoors = false, rain = false }) {
  const { reduced } = useMotionPreference();
  const minimal = useMinimal();
  return minimal || reduced ? null : <StreetLife london={london} indoors={indoors} rain={rain}/>;
}
