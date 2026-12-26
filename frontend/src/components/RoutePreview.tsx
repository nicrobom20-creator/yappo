import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useMotionPreference } from "../lib/motion";
import { useMinimal } from "../lib/presentation";
import { lessonArt, lessonGoal } from "../lib/routeArt";
import type { WorldStop } from "../lib/world";
import { ArrowRight, LockKey, X } from "./icons";
import "./routePreview.css";

const descriptions: Record<string,string> = {
  vocab: "Словарь", choice:"Выбор ответа", match:"Пары", build:"Сборка фраз", listen:"На слух",
  speak:"Речь", gap:"Пропуски", speed:"На время", dictate:"Диктант", talk:"Диалог",
};

// Five columns of real Blender views. Only download the atlas for the one
// selected object. Reduced motion or a failed transfer keeps the still image.
function ObjectViews({ stop }: {stop: WorldStop}) {
  const { reduced } = useMotionPreference();
  const still = lessonArt(stop);
  const views = still.replace("/map-","/views-");
  const [loaded, setLoaded] = useState(false);
  const [frame, setFrame] = useState(12);
  const [explored, setExplored] = useState(false);
  const drag = useRef<{x:number; frame:number}>();
  const movable = !reduced && views !== still;
  useEffect(() => {
    if (!loaded || explored || !movable) return;
    let id = 0;
    const start = performance.now();
    const turn = (time:number) => {
      const t = Math.min(1, Math.max(time - start,0) / 2100);
      // One gentle turn, then rest at the artwork's original angle.
      setFrame(12 + Math.round(19 * Math.sin(t * Math.PI) * Math.sin(t * 2 * Math.PI)));
      if (t < 1) id = requestAnimationFrame(turn);
    };
    id = requestAnimationFrame(turn);
    return () => cancelAnimationFrame(id);
  }, [loaded, explored, movable]);
  const interactive = movable && loaded;
  const move = (value:number) => {
    setExplored(true);
    setFrame(Math.min(24, Math.max(0, Math.round(value))));
  };
  return <div className="preview-object">
    <div className="preview-angle" {...(interactive ? {
      role:"slider", tabIndex:0, "aria-label":"Повернуть модель", "aria-valuemin":-24, "aria-valuemax":24,
      "aria-valuenow":(frame-12)*2, "aria-valuetext": (frame-12)*2+"°",
    } : {})}
      onKeyDown={e => {
        if (!interactive) return;
        const keys: Record<string,number> = { ArrowLeft:frame-1, ArrowRight:frame+1, Home:0, End:24, Enter:12 };
        if (Object.hasOwn(keys,e.key)) { e.preventDefault(); move(keys[e.key]); }
      }}
      onPointerDown={e => {
        if (!interactive || !e.isPrimary) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        setExplored(true);
        drag.current = { x:e.clientX, frame };
      }}
      onPointerMove={e => {
        if (!interactive || !drag.current || !e.currentTarget.hasPointerCapture(e.pointerId)) return;
        move(drag.current.frame - (e.clientX - drag.current.x) / 4);
      }}
      onLostPointerCapture={() => { drag.current = undefined; }}>
      <img className="object-poster" alt="" src={still} draggable={false}/>
      {movable && <img alt="" src={views} draggable={false} className="view-sheet"
        onLoad={event => {
          const image = event.currentTarget;
          if (image.naturalWidth === image.naturalHeight && image.naturalWidth > 500) setLoaded(true);
        }}
        style={{visibility:interactive?"visible":"hidden",transform:`translate(${-20*(frame%5)}%,${-20*Math.floor(frame/5)}%)`}}/>}
    </div>
    {interactive && <small aria-hidden="true">← &nbsp; Поверни предмет &nbsp; →</small>}
  </div>;
}

export function RoutePreview({ stop, current, onClose, proceed }: {
  stop:WorldStop; current:WorldStop|null; onClose:()=>void; proceed:()=>void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const minimal = useMinimal();
  const [formats,setFormats] = useState<string[]>();
  useEffect(() => {
    const panel = dialog.current!;
    panel.showModal();
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 8000);
    if (stop.kind === "lesson") {
      api<{formats:string[]}>("/api/lessons/" + encodeURIComponent(stop.id) + "/formats", {signal:controller.signal})
        .then(data => {
          if (!controller.signal.aborted) setFormats(data.formats);
        }).catch(() => setFormats([])).finally(() => clearTimeout(timeout));
    }
    return () => {
      clearTimeout(timeout);
      controller.abort();
      panel.close();
    };
  }, [stop.id, stop.kind]);
  const types = [...new Set(formats?.map(k => descriptions[k]).filter(Boolean))];
  const count = formats?.length || 0;
  const name = count%10 === 1 && count%100 !== 11 ? "задание"
    : count%10 >= 2 && count%10 <= 4 && (count%100 < 12 || count%100 > 14) ? "задания" : "заданий";
  return <dialog className="route-preview" ref={dialog} aria-labelledby="preview-title"
    onCancel={onClose} onClick={event => { if (event.target === dialog.current) onClose(); }}>
    <article>
      <header><span><LockKey size={16}/> {stop.kind === "story" ? "Сцена" : "Урок"} {stop.lessonNumber}</span>
        <button type="button" aria-label="Закрыть обзор" onClick={onClose}><X size={20}/></button>
      </header>
      {!minimal && <ObjectViews stop={stop}/>}
      <h2 id="preview-title">{stop.title}</h2>
      <p>{lessonGoal(stop,"Потренируй фразы по теме.")}</p>
      {count > 0 && <div className="preview-formats">
        <b>{count} {name}</b>
        <p>{types.join(" · ")}</p>
      </div>}
      <p className="preview-requires">Откроется после предыдущих тем.{current && <> Сейчас — «{current.title}».</>}</p>
      <button className="nw-go" type="button" onClick={() => { onClose(); proceed(); }}>
        {current ? "Продолжить обучение" : "К доступной теме"} <ArrowRight size={19}/>
      </button>
    </article>
  </dialog>;
}
