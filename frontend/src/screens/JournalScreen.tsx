import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useApp } from "../state";
import { ArrowLeft, ArrowRight } from "../components/icons";
import { Character } from "../components/Character";
import "./trip.css";

interface Journal {
  active:number; lessons:number; calls:number; answered:number; correct:number;
  due:number; why:string; target:string; collection:number;
  trip:{name:string; band:string; clean:number; total:number; text:number}[];
  detail?:{sessions:{day:string; active:boolean}[];
    practice:{label:string; total:number; correct:number}[]};
}

export function JournalScreen() {
  const { user, notify } = useApp();
  const nav = useNavigate();
  const [data,setData] = useState<Journal>();
  const [failed,setFailed] = useState(false);
  const [retry,setRetry] = useState(0);
  const [sharing,setSharing] = useState(false);
  useEffect(()=>{
    const controller = new AbortController();
    setFailed(false);
    api<Journal>("/api/journal",{signal:controller.signal}).then(result=>{
      if(!controller.signal.aborted) setData(result);
    }).catch(()=>{ if(!controller.signal.aborted) setFailed(true); });
    return ()=>controller.abort();
  },[user?.id,user?.language,retry]);

  async function share() {
    if (!data || sharing) return;
    setSharing(true);
    try {
      const file = await (await import("../lib/weekCard")).weekCard(data.active,data.lessons);
      if (navigator.canShare?.({ files:[file] })) {
        await navigator.share({ files:[file], title:"Моя неделя в Yappo" });
      } else {
        const link=document.createElement("a");
        link.href=URL.createObjectURL(file);
        link.download=file.name;
        link.click();
        setTimeout(()=>URL.revokeObjectURL(link.href),30000);
      }
    } catch (reason) {
      if ((reason as Error).name !== "AbortError") notify("Не удалось открыть карточку. Попробуй ещё раз.");
    } finally { setSharing(false); }
  }
  if (!user) return null;
  const london = user.language==="en";
  return <main className="journey-daily journal">
    <div className="journey-header">
      <button className="journey-round" aria-label="В профиль" onClick={()=>nav("/profile")}><ArrowLeft size={20}/></button>
      <h1>Мой дневник</h1>
    </div>
    {!data && (failed ? <button className="nw-go" onClick={()=>setRetry(n=>n+1)}>Загрузить ещё раз</button> : <p role="status">Собираю результаты…</p>)}
    {data && <>
      <section className="journal-home">
        <Character studio outfits={user.outfits} mascot={user.mascot || "parrot"} pose="wave" className="journal-host"/>
        <div><small>Последние 7 дней</small><h2>Дней занятий<br/><strong>{data.active} из 7</strong></h2></div>
      </section>
      <section className="glass-card">
        <div className="journal-score">
          <div><b>{data.lessons}</b>Новых этапов</div>
          <div><b>{data.calls}</b>Попыток в звонке</div>
          <div><b>{data.due}</b>Слов на сегодня</div>
        </div>
        {data.answered>0 && <p>В диалогах дня с первой попытки верно {data.correct} из {data.answered}.</p>}
        <button className="journal-next" onClick={()=>nav(data.target)}>
          <span><small>Твой следующий шаг</small>{data.why}</span><ArrowRight size={22}/>
        </button>
      </section>
      {london && <section className="glass-card">
        <small>Городские истории</small>
        <h2>Первый день в Лондоне</h2>
        <p>Сувениры за три остановки</p>
        <div className="journal-collection">{["passport","bus","badge"].map((item,i)=>
          <div key={item} className={data.collection>i ? "earned" : ""}>
            <img src={`/journey/${item}.webp`} alt={["Паспорт","Автобус","Значок"][i]}/>
            <span>{data.collection>i ? "Получено" : ["Аэропорт","Автобус","Отель"][i]}</span>
          </div>)}</div>
        {data.trip.some(s=>s.total) && <>
          <p>С первой попытки без подсказки</p>
          {data.trip.map(s=><div className="journal-skill" key={s.name}><span>{s.name}<small>{s.band}</small></span>
            <b>{s.total ? s.clean + " из " + s.total : "—"}</b></div>)}
          {!!data.trip[0].text && <p>С текстом вместо звука — {data.trip[0].text}. Это не оценка слуха.</p>}
        </>}
        <button className="nw-go" onClick={()=>nav("/trip")}>{data.collection===3 ? "К поездке" : data.trip.length ? "Продолжить" : "Начать поездку"}</button>
      </section>}
      {data.detail && <section className="glass-card">
        <small>Premium · за неделю</small>
        <h2>Что даётся легче</h2>
        <div className="journal-calendar">{data.detail.sessions.map(d=><span key={d.day} className={d.active ? "earned" : ""} aria-label={d.day+(d.active ? " занятие" : "")}>{d.day.slice(-2)}</span>)}</div>
        <p>{data.answered ? "Первые ответы в диалогах дня" : "Здесь появится разбор после первого диалога дня."}</p>
        {data.detail.practice.filter(p=>p.total).map(p=><div className="journal-skill" key={p.label}>
          <span>{p.label}</span><b>{p.correct} из {p.total}</b>
        </div>)}
      </section>}
      <nav>
        <button onClick={()=>nav("/daily")}>Диалог дня</button>
        <button onClick={()=>nav("/words")}>Повторить слова</button>
        {london && <button onClick={()=>nav("/adaptive")}>Тренировка по уровню</button>}
        <button onClick={()=>nav("/shop")}>Гардероб</button>
        {!user.kids_mode && user.home?.age_band==="adult" && <>
          <button onClick={()=>nav("/duel")}>Дуэль с другом</button>
          {data.active > 0 && <button disabled={sharing} onClick={()=>void share()}>Карточка недели ↗</button>}
        </>}
      </nav>
    </>}
  </main>;
}
