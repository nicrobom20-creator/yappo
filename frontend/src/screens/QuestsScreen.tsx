import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { ArrowRight, CaretRight, Check, LockKey, Microphone } from "../components/icons";
import { useMinimal } from "../lib/presentation";
import { useApp } from "../state";
import type { QuestDaily, QuestStory } from "../types";
import "./goals.css";

interface Suggestion { title: string; reason: string; url: string }
type Agenda = { plan: Suggestion[]; daily: QuestDaily[]; story: QuestStory[] };

export function QuestsScreen() {
  const { user } = useApp();
  const minimal = useMinimal();
  const navigate = useNavigate();
  const [agenda, setAgenda] = useState<Agenda>();
  const [failed, setFailed] = useState(false);
  const [attempt, retry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let disposed = false;
    const timeout = window.setTimeout(() => controller.abort(), 15000);
    setFailed(false);
    api<Agenda>("/api/quests", { signal: controller.signal })
      .then(data => { if (!disposed) setAgenda(data); })
      .catch(() => { if (!disposed) setFailed(true); })
      .finally(() => clearTimeout(timeout));
    return () => { disposed = true; clearTimeout(timeout); controller.abort(); };
  }, [attempt,user?.language]);

  if (!agenda) return <div className="map-retry" role="status">{failed
    ? <><p>Не удалось загрузить задания</p><button className="nw-go" onClick={() => retry(attempt+1)}>Попробовать ещё раз</button></>
    : "Загружаем задания…"}</div>;
  const { plan, daily, story } = agenda;
  const done = daily.filter(quest => quest.done).length;
  return <main className="study-plan">
    <header>
      <span>{user?.language_name}</span>
      <h1>Задания</h1>
      {!minimal && <img alt="" src="/journey/map-backpack.webp"/>}
    </header>
    {plan?.length > 0 && <section className="plan-suggest">
      {plan.map(item => <button type="button" key={item.url} onClick={() => navigate(item.url)}>
        <span><small>{item.reason}</small><b>{item.title}</b></span><ArrowRight size={22}/>
      </button>)}
    </section>}
    <section>
      <h2>На сегодня <small>{done} из {daily.length}</small></h2>
      {daily.map(quest => <button type="button" className="daily-task" key={quest.id}
        onClick={() => navigate(quest.id === "talk" ? "/chat" : "/")}>
        <span className={quest.done ? "task-count done" : "task-count"}>
          {quest.done ? <Check size={21}/> : quest.id === "talk" ? <Microphone size={20}/> : quest.progress+"/"+quest.target}
        </span>
        <span><b>{quest.title}</b><small>{quest.text}</small></span>
        <em>{quest.done ? "Готово" : "+"+quest.reward+" XP"}</em>
      </button>)}
    </section>
    {user?.language === "en" && <button className="trip-link" onClick={()=>navigate("/trip", {state:{origin:"quests"}})}>
      {!minimal && <img src="/journey/bus.webp" alt=""/>}
      <span><b>Первый день в Лондоне</b><small>{user.passport?.stamps === 3 ? "Все штампы собраны" : `Штампы · ${user.passport?.stamps ?? 0} из 3`}</small></span>
      <CaretRight size={18}/>
    </button>}
    <section>
      <h2>Главы</h2>
      {story.map(quest => <button type="button" className="chapter-task" key={quest.id}
        onClick={() => navigate("/",{state:{section:quest.id}})}>
        <span><small>{quest.chapter}</small><b>{quest.title}</b></span>
        {quest.unlocked ? <CaretRight size={18}/> : <LockKey size={18}/>}
        <p>{quest.text}</p>
        <progress value={quest.progress} max={quest.target || 1} aria-label={quest.title}/>
        <small>{quest.progress} из {quest.target}</small>
        <em>{quest.done ? "Пройдено" : "+"+quest.reward+" XP"}</em>
      </button>)}
    </section>
  </main>;
}
