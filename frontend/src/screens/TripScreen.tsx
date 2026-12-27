import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api, ApiError, haptic } from "../api";
import { londonStops, Stamp, TravelPassport } from "../components/TravelPassport";
import { useGesture, useLessonMute } from "../components/LessonStage";
import { MuteButton } from "../components/Shell";
import { Character } from "../components/Character";
import { ArrowLeft, SpeakerHigh } from "../components/icons";
import { useLessonVoice } from "../lib/lessonVoice";
import { useMotionPreference } from "../lib/motion";
import { useMinimal } from "../lib/presentation";
import { chime, forgetLessonAudio, speakAloud, stopSpeech } from "../lib/speech";
import type { User } from "../types";
import { useApp } from "../state";
import "./trip.css";

interface Trip {
  user?:User;
  passport?:User["passport"];
  position:number; total:number; stop:number; title:string; goal:string; token:string;
  scene:string; done:number; first:string[];
  task?: { skill:"listen"|"write"|"dialogue"; level:number; label:string; band:string;
    cue:string; transcript:boolean; options:string[]; prompt:string };
  feedback?: { ok:boolean; answer:string; note:string };
}
type Action = "open" | "answer" | "text" | "easier" | "harder" | "restart";

export function TripScreen() {
  const { user, setUser } = useApp();
  const navigate = useNavigate();
  const origin = useLocation().state?.origin;
  const back = origin === "world" ? "/" : origin === "quests" ? "/quests" : origin === "profile" ? "/profile" : "/journal";
  useLessonMute();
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
  const earned = !!(feedback?.ok && next && trip && next.done > trip.done);
  const reaction = useGesture(!feedback ? "point" : feedback.ok ? "celebrate" : "sad");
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
      else if (result.passport) {
        setUser(current => current && current.id === user?.id && current.language === "en"
          ? { ...current, passport: result.passport } : current);
      }
      if (result.feedback) {
        setNext(result);
        const stamp = trip && result.done > trip.done;
        chime(!result.feedback.ok ? "bad" : stamp ? (result.task ? "win" : "level") : "ok");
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
      <button className="journey-round" aria-label={back === "/" ? "На карту" : back === "/quests" ? "К заданиям" : back === "/profile" ? "В профиль" : "В дневник"}
        onClick={()=>navigate(back)}><ArrowLeft size={20}/></button>
      <h1>Лондон<small>Паспорт путешественника</small></h1>
      <MuteButton/>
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
        <small>{!task ? "Поездка завершена" : trip.done === 3 ? "Повторение" :
          trip.position ? `Остановка ${trip.stop + 1} из 3 · ${londonStops[trip.stop].title}` : "3 остановки · 9 заданий"}</small>
        <h2>{task ? "Первый день в Лондоне" : "Ты на месте!"}</h2>
        <p>{!task ? "Теперь попробуй позвонить в отель или нажми на штамп, чтобы вспомнить фразу."
          : trip.position ? `${trip.goal} Продолжим с задания ${trip.position + 1} из ${trip.total}.`
          : "Доберись из аэропорта в отель. За каждые три задания получишь штамп в паспорт."}</p>
        <TravelPassport key={trip.token} stamps={trip.done} position={trip.position} />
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
        <Character studio outfits={user.outfits} mascot={user.mascot || "parrot"} pose={reaction} talking={talking} className="trip-friend"/>
        <div><small>{londonStops[trip.stop].title} · {task.label}</small><h2>{trip.title}</h2><p>{trip.goal}</p></div>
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
          {earned && <div className="trip-stamped">
            <Stamp index={trip.stop} earned fresh/>
            <div><b>Штамп {next!.done} из 3 · {londonStops[trip.stop].title}</b>
              <p>{next!.done === 3 ? "«Крылья Лондона» в гардеробе" : `Дальше · ${londonStops[next!.stop].title.toLowerCase()}`}</p>
            </div>
          </div>}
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
