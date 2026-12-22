import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, haptic } from "../api";
import { Character } from "../components/Character";
import { ArrowLeft, SpeakerHigh } from "../components/icons";
import { useLessonVoice } from "../lib/lessonVoice";
import { useMotionPreference } from "../lib/motion";
import { useMinimal } from "../lib/presentation";
import { forgetLessonAudio, speakAloud, stopSpeech } from "../lib/speech";
import type { User } from "../types";
import { useApp } from "../state";
import "./trip.css";

interface Trip {
  user?:User;
  position:number; total:number; stop:number; title:string; goal:string; token:string;
  scene:string; done:number; first:string[];
  task?: { skill:"listen"|"write"|"dialogue"; level:number; label:string; band:string;
    cue:string; transcript:boolean; options:string[]; prompt:string };
  feedback?: { ok:boolean; answer:string; note:string };
}
const stops = ["Аэропорт", "Автобус", "Отель"];
const icons = ["passport", "bus", "badge"];
type Action = "open" | "answer" | "text" | "easier" | "harder" | "restart";

export function TripScreen() {
  const { user, setUser } = useApp();
  const navigate = useNavigate();
  const minimal = useMinimal();
  const { reduced } = useMotionPreference();
  const talking = useLessonVoice();
  const [trip, setTrip] = useState<Trip>();
  const [next, setNext] = useState<Trip>();
  const [intro, setIntro] = useState(true);
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [heard,setHeard] = useState(false);
  const [audio, setAudio] = useState("");
  const [busy, setBusy] = useState(false);
  const request = useRef<AbortController>();
  const sound = useRef(0);
  const task = trip?.task;
  const feedback = next?.feedback;
  const earned = feedback?.ok && next && next.position % 3 === 0;
  const world = !minimal && !reduced;
  const waitForAudio = task?.skill === "listen" && !task.transcript && !heard;

  function quiet() {
    sound.current++;
    stopSpeech();
    setAudio("");
  }
  async function play(rate = 1) {
    if (!task) return;
    quiet();
    const id = sound.current;
    setAudio("Загружаю звук…");
    const result = await speakAloud(task.cue,"en",rate,() => { setHeard(true); setAudio(""); },"exercise");
    if (sound.current === id) setAudio(result === "unavailable" ? "Сейчас нет звука. Можно прочитать реплику." : "");
  }
  function change(data:Trip) {
    quiet();
    setTrip(data);
    setHeard(false);
    setNext(undefined);
    setAnswer("");
    window.scrollTo(0,0);
  }
  async function act(action: Action) {
    if (request.current && !request.current.signal.aborted) return;
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setError("");
    quiet();
    try {
      const result = await api<Trip>("/api/trip",{method:"POST",signal:controller.signal,
        body: JSON.stringify({action,token:trip?.token,answer:action==="answer" ? answer : ""})});
      if (controller.signal.aborted) return;
      if (result.user) setUser(result.user);
      if (result.feedback) {
        setNext(result);
        haptic(result.feedback.ok ? "success" : "light");
      } else {
        change(result);
        if (action === "restart") setIntro(false);
      }
    } catch (reason) {
      if (!controller.signal.aborted) setError(reason instanceof ApiError ? reason.message : "Проверь связь. Открой сохранённое задание.");
    } finally {
      if (request.current === controller) {
        request.current=undefined;
        setBusy(false);
      }
    }
  }

  useEffect(() => {
    void act("open");
    const hide = () => { if (document.hidden) quiet(); };
    document.addEventListener("visibilitychange", hide);
    return () => {
      request.current?.abort();
      sound.current++;
      stopSpeech();
      forgetLessonAudio();
      document.removeEventListener("visibilitychange", hide);
    };
  },[user?.id,user?.language]);

  if (!user) return null;
  const showIntro = intro && !!task;
  return <main className="journey-daily london-trip">
    <div className="journey-header">
      <button className="journey-round" aria-label="В дневник" onClick={()=>navigate("/journal")}><ArrowLeft size={20}/></button>
      <h1>Лондон<small>Городские истории</small></h1>
    </div>
    {error && <p className="trip-error" role="alert">{error} <button className="text-gold2 underline" onClick={()=>void act("open")}>Обновить</button></p>}
    {!trip && !error && <p className="mt-10 text-center" role="status">Открываю маршрут…</p>}
    {trip && (showIntro || !task ? <>
      <div className="trip-cover">
        {world ? <video playsInline muted autoPlay poster="/journey/london-trip.webp" src="/journey/london-trip.mp4" aria-hidden="true" />
          : !minimal && <img src="/journey/london-trip.webp" alt=""/>}
        <Character studio outfits={user.outfits} mascot={user.mascot || "parrot"} pose={task ? "wave" : "celebrate"} className="trip-host"/>
      </div>
      <section className="trip-intro">
        <small>{task ? "3 остановки  ·  9 заданий" : "Поездка завершена"}</small>
        <h2>{task ? "Первый день в Лондоне" : "Ты на месте!"}</h2>
        <p>{task ? "Доберись из аэропорта в отель. Яппо поможет понять объявления и ответить по-английски."
          : "Ты нашёл выход, добрался до центра и заселился в отель. Попробуй теперь поговорить с администратором."}</p>
        <ol>{stops.map((title,i)=><li key={title} className={i<trip.done ? "earned" : ""}>
          <div><img src={`/journey/${icons[i]}.webp`} alt=""/></div>
          {title}{i<trip.done && " ✓"}
        </li>)}</ol>
        {task ? <button className="nw-go" disabled={busy} onClick={()=>setIntro(false)}>{trip.position ? "Продолжить поездку" : "Поехали"}</button> :
          <>
            <button className="nw-go" onClick={()=>navigate("/call?scene=practice-room")}>Позвонить в отель</button>
            <button className="trip-link" onClick={()=>navigate("/journal")}>Мои результаты</button>
            <button className="trip-link" disabled={busy} onClick={()=>void act("restart")}>Пройти снова</button>
          </>}
      </section>
    </> : <>
      <div className="journey-steps">{Array.from({length:trip.total},(_,i)=>
        <i key={i} className={i<=trip.position ? "filled" : ""}/>)}<b>{trip.position+1} / {trip.total}</b></div>
      <div className="trip-scene">
        <Character studio outfits={user.outfits} mascot={user.mascot || "parrot"} pose={feedback?.ok ? "celebrate" : "point"} talking={talking} className="trip-friend"/>
        <div><small>{stops[trip.stop]} · {task.label}</small><h2>{trip.title}</h2><p>{trip.goal}</p></div>
      </div>
      <section className="glass-card trip-task" key={trip.token}>
        {!feedback ? <>
          <small>{task.band}</small>
          <h2>{task.prompt}</h2>
          {task.skill !== "write" ? <>
            <div className="trip-sound">
              <button onClick={()=>void play()} disabled={busy}><SpeakerHigh size={19}/>{talking ? "Ещё раз" : "Слушать"}</button>
              <button onClick={()=>void play(.74)} disabled={busy}>Медленно</button>
              {task.skill==="listen" && !task.transcript && <button onClick={()=>void act("text")} disabled={busy}>Текст</button>}
            </div>
            {audio && <p role="status">{audio}</p>}
            {(task.skill!=="listen" || task.transcript) && <p className="trip-quote" lang="en">{task.cue}</p>}
            {task.options.map((value,i)=><button key={value} aria-pressed={answer===value} disabled={busy}
              className={`choice-btn daily-choice ${value===answer ? "choice-on" : ""}`} onClick={()=>setAnswer(value)}>
              <span className="choice-key" aria-hidden="true">{String.fromCharCode(i+65)}</span>{value}
            </button>)}
          </> : <>
            <p className="trip-quote" lang="en">{task.cue}</p>
            <input lang="en" aria-label="Пропущенное слово" className="field" placeholder="Впиши слово" maxLength={45}
              autoCorrect="off" autoCapitalize="none" spellCheck={false} autoComplete="off" value={answer} disabled={busy}
              onChange={e=>setAnswer(e.target.value)} onKeyDown={e=>{ if(e.key==="Enter" && !e.nativeEvent.isComposing && answer.trim()) void act("answer"); }}/>
          </>}
          <button className="nw-go" disabled={!answer.trim() || busy || !!error || waitForAudio} onClick={()=>void act("answer")}>{waitForAudio && answer ? "Послушай или открой текст" : "Проверить"}</button>
        </> : <div className="trip-review" role="status">
          <small>{feedback.ok ? earned ? "Остановка пройдена" : "Верно" : "Давай разберём"}</small>
          {earned && <img src={`/journey/${icons[trip.stop]}.webp`} alt="Сувенир за остановку"/>}
          <h2>{feedback.answer}</h2>
          {task.skill!=="write" && <button className="trip-link" onClick={()=>void play(.75)}>▶ {task.cue}</button>}
          <p>{feedback.note}</p>
          <button className="nw-go" onClick={()=>change(next!)}>{!feedback.ok ? "Попробовать ещё раз" : next?.task ? "Дальше" : "Завершить поездку"}</button>
        </div>}
      </section>
      {!feedback && <div className="trip-pace">
        <button disabled={busy || task.level===0} onClick={()=>void act("easier")}>Мне сложно</button>
        <button disabled={busy || task.level===2} onClick={()=>void act("harder")}>Слишком легко</button>
      </div>}
    </>)}
  </main>;
}
