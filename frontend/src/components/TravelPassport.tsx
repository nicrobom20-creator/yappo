import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useApp } from "../state";
import { CaretRight, Check } from "./icons";
import { Replay } from "./LessonStage";
import { LondonWings } from "./LondonWings";
import "./travelPassport.css";

export const londonStops = [
  { title: "Аэропорт", icon: "passport", skill: "Найди выход на посадку.",
    phrases: [
      ["Где выход на посадку?", "Where is the boarding gate?"],
      ["Когда начинается посадка?", "When does boarding start?"],
      ["Мой рейс задерживается?", "Is my flight delayed?"],
    ] },
  { title: "Автобус", icon: "bus", skill: "Доберись до центра на автобусе.",
    phrases: [
      ["Билет до центра, пожалуйста.", "A ticket to the city centre, please."],
      ["Этот автобус останавливается у вокзала?", "Does this bus stop at the station?"],
      ["Где мне выйти?", "Where should I get off?"],
    ] },
  { title: "Отель", icon: "badge", skill: "Заселись в отель и договорись о завтраке.",
    phrases: [
      ["Во сколько завтрак?", "What time is breakfast?"],
      ["Завтрак включён в стоимость?", "Is breakfast included?"],
      ["Можно оставить здесь багаж?", "Can I leave my luggage here?"],
    ] },
];

export function Stamp({ index, earned, fresh = false }: { index: number; earned: boolean; fresh?: boolean }) {
  return <span aria-hidden="true" className={`passport-seal seal-${index}${earned ? " inked" : ""}${fresh ? " stamping" : ""}`}>
    <img alt="" draggable={false} src={`/journey/${londonStops[index].icon}.webp`}/>
    {earned && <span><Check size={14} weight="bold"/></span>}
  </span>;
}

// The server owns both stamps and wardrobe access. Opening a souvenir
// only reveals a recall prompt and never grants another reward.
export function TravelPassport({ stamps, position, onSaved }: { stamps: number; position: number; onSaved?: () => void }) {
  const navigate = useNavigate();
  const { user } = useApp();
  const [picked, setPicked] = useState<number>();
  const [revealed, setRevealed] = useState(false);
  const [offset, setOffset] = useState(0);
  const [saved, setSaved] = useState<string[]>([]);
  const [saving, setSaving] = useState("");
  const [failed, setFailed] = useState("");
  const current = Math.floor(position / 3);
  const complete = stamps === londonStops.length;
  const selected = picked === undefined ? undefined : londonStops[picked];
  // The server supplies the local study date. The learner can always browse all phrases.
  const day = Math.floor(Date.parse(user?.usage.day || "") / 86400000) || 0;
  const [back, front] = selected ? selected.phrases[(day + offset) % selected.phrases.length] : ["", ""];
  async function save() {
    if (saving || !front || saved.includes(front)) return;
    setSaving(front);
    setFailed("");
    try {
      await api("/api/words", { method:"POST", body:JSON.stringify({front, back, keep_existing:true}) });
      setSaved(previous=>[...previous, front]);
      onSaved?.();
    } catch { setFailed(front); }
    finally { setSaving(""); }
  }
  return <section className="travel-passport" aria-label="Паспорт путешественника">
    <div className="passport-heading"><b>Мой паспорт</b><span>Штампы · {stamps} из 3</span></div>
    <div className="journal-collection">
      {londonStops.map((place, i) => <button key={place.icon} type="button"
        className={i < stamps ? "earned" : undefined} aria-current={current === i ? "step" : undefined}
        aria-expanded={picked === i} aria-label={`${place.title} · ${i < stamps ? "штамп получен, повторить фразу" : "как получить штамп"}`}
        onClick={() => { setPicked(picked === i ? undefined : i); setRevealed(false); setOffset(0); }}>
        <Stamp index={i} earned={i < stamps} />
        {place.title}
      </button>)}
    </div>
    {selected && picked !== undefined && <div className="passport-recall" aria-live="polite">
      {picked < stamps ? <>
        <div className="passport-prompt">Скажи по-английски · {offset % selected.phrases.length + 1} из {selected.phrases.length}</div>
        {back}
        {revealed && <>
          <strong lang="en">{front}</strong>
          <div className="passport-audio">
            <Replay phrase={front} lang="en" auto={false} listening={false}/>
            <button type="button" disabled={!!saving || saved.includes(front)} onClick={()=>void save()}>
              {saved.includes(front) ? "В словаре ✓" : saving === front ? "Сохраняю…" : "+ В словарь"}
            </button>
          </div>
          {failed === front && <span role="alert">Не удалось сохранить. Попробуй ещё раз.</span>}
        </>}
        <div className="passport-actions">
          {!revealed && <button type="button" onClick={()=>setRevealed(true)}>Показать фразу</button>}
          <button type="button" onClick={()=>{ setOffset(i=>i+1); setRevealed(false); }}>Ещё фраза <CaretRight size={14}/></button>
        </div>
      </> : <>{selected.skill} {current === picked ? `Пройдено ${position % 3} из 3 заданий.` : "Сначала пройди предыдущие остановки."}</>}
    </div>}
    <button className="passport-reward" type="button" onClick={()=>navigate("/shop?pin=london-trip")}>
      <LondonWings className="passport-wings" />
      <span><b>Крылья Лондона</b><span>{complete ? "В гардеробе · примерить" : "Значок за 3 штампа"}</span></span>
      <CaretRight size={17} />
    </button>
  </section>;
}
