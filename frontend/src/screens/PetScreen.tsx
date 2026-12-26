import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, haptic } from "../api";
import { CityAir } from "../components/CityAir";
import { ArrowLeft, Coins, SpeakerHigh, TShirt } from "../components/icons";
import { useMotionPreference } from "../lib/motion";
import { useMinimal } from "../lib/presentation";
import { shortCount } from "../lib/routeArt";
import { speakAloud, stopSpeech } from "../lib/speech";
import { useApp } from "../state";
import type { PetHome, User } from "../types";
import "./pet.css";

const stages = [
  ["egg","Яйцо"], ["chick","Птенец"], ["teen","Подросток"], ["captain","Капитан"],
] as const;
const phrases: Record<string,readonly [string,string,string,string]> = {
  en:["Hello!", "I'm hungry.", "Let's fly!", "Welcome aboard!"],
  es:["¡Hola!", "Tengo hambre.", "¡Vamos a volar!", "¡Bienvenido a bordo!"],
  fr:["Bonjour !", "J’ai faim.", "On s’envole !", "Bienvenue à bord !"],
  de:["Hallo!", "Ich habe Hunger.", "Fliegen wir los!", "Willkommen an Bord!"],
  zh:["你好！", "我饿了。", "我们一起飞吧！", "欢迎登船！"],
  it:["Ciao!", "Ho fame.", "Voliamo!", "Benvenuto a bordo!"],
};
const translations = ["Привет!", "Я хочу есть.", "Полетели!", "Добро пожаловать на борт!"];
const asset = (code:string) => "/journey/pet-" + code;

function Portrait({ code, reaction }: {code:string; reaction:number}) {
  const { reduced } = useMotionPreference();
  const minimal = useMinimal();
  const [unavailable, setUnavailable] = useState(false);
  const [ready, setReady] = useState(false);
  const sheet = useRef<HTMLImageElement>(null);
  const animate = reaction > 0 && !minimal && !reduced && !unavailable;
  // Fetch only a requested reaction. Move the sheet without re-rendering the
  // page or accumulating callbacks on rapid taps. A still covers slow transfers.
  useEffect(() => {
    const node = sheet.current;
    if (!node || !animate || !ready || document.hidden) return;
    let id = 0;
    let prev = -1;
    const start = performance.now();
    const reset = () => {
      cancelAnimationFrame(id);
      node.hidden = true;
    };
    const play = (time:number) => {
      const frame = Math.max(0, Math.floor((time-start)/50));
      if (frame >= 25 || document.hidden) { reset(); return; }
      if (frame !== prev) {
        node.style.transform = "translate(" + (-20*(frame%5)) + "%," + (-20*Math.floor(frame/5)) + "%)";
        node.hidden = false;
        prev = frame;
      }
      id = requestAnimationFrame(play);
    };
    id = requestAnimationFrame(play);
    const app = window.Telegram?.WebApp;
    app?.onEvent?.("deactivated", reset);
    document.addEventListener("visibilitychange", reset);
    return () => {
      reset();
      app?.offEvent?.("deactivated", reset);
      document.removeEventListener("visibilitychange", reset);
    };
  },[animate, ready, reaction]);
  return <span className="pet-portrait" aria-hidden="true">
    {animate && <img className="pet-joy" ref={sheet} src={asset(code)+"-joy.webp"}
      onLoad={event => {
        const {naturalWidth:w,naturalHeight:h} = event.currentTarget;
        setReady(w === h && w >= 1000 && w % 5 === 0);
      }} alt="" draggable={false} hidden/>}
    <img className="pet-still" src={unavailable ? "/mascots/parrot-idle.webp" : asset(code)+".webp"}
      alt="" onError={() => setUnavailable(true)} draggable={false}/>
  </span>;
}

type HomeResult = { pet:PetHome; user:User };
export function PetScreen() {
  const { user, setUser } = useApp();
  const navigate = useNavigate();
  const minimal = useMinimal();
  const [pet,setPet] = useState<PetHome|null>(user?.home?.pet || null);
  const [attempt, retry] = useState(0);
  const [loading,setLoading] = useState(true);
  const [failed,setFailed] = useState(false);
  const [feeding,setFeeding] = useState(false);
  const [note,setNote] = useState("");
  const [peek,setPeek] = useState<number>();
  const [reaction,react] = useState(0);
  const [playing,setPlaying] = useState(false);
  const playback = useRef(0);
  const feedRequest = useRef<AbortController|null>(null);
  const language = user?.language || "en";

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 10000);
    let stale = false;
    setLoading(true);
    setFailed(false);
    setNote("");
    api<HomeResult>("/api/pet",{signal:controller.signal}).then(data => {
      if (stale) return;
      setPet(data.pet);
      setUser(current => current?.id === data.user.id ? {...current,home:{...current.home,pet:data.pet}} : current);
    }).catch(() => {
      if (!stale) setFailed(true);
    }).finally(() => {
      clearTimeout(timer);
      if (!stale) setLoading(false);
    });
    return () => {
      stale = true;
      controller.abort();
      clearTimeout(timer);
      feedRequest.current?.abort();
      feedRequest.current = null;
      playback.current++;
      stopSpeech();
    };
  }, [setUser,attempt]);

  const current = Math.max(0, stages.findIndex(([code]) => code === pet?.code));
  const index = peek ?? current;
  const [code,label] = stages[index];
  const preview = index !== current;
  const phrase = phrases[language]?.[index];
  function silence() {
    playback.current++;
    stopSpeech();
    setPlaying(false);
  }
  async function greet() {
    silence();
    if (playing || !phrase) return;
    const id = playback.current;
    react(n => n+1);
    setPlaying(true);
    setNote("");
    const sound = await speakAloud(phrase,language);
    if (id !== playback.current) return;
    setPlaying(false);
    if (sound === "unavailable") setNote("Звук недоступен. Попробуй послушать позже.");
  }
  async function feed() {
    if (feedRequest.current || loading || failed || !pet?.crackers || preview) return;
    const controller = new AbortController();
    feedRequest.current = controller;
    const timer = window.setTimeout(() => controller.abort(), 12000);
    setFeeding(true);
    setNote("");
    try {
      const data = await api<HomeResult>("/api/pet/feed", {
        method:"POST",signal:controller.signal,body:JSON.stringify({expected_crackers:pet.crackers}),
      });
      if (feedRequest.current !== controller) return;
      setPet(data.pet);
      setUser(current => current?.id === data.user.id ? {...current, home:{...current.home,pet:data.pet}} : current);
      setNote("Яппо съел крекер!");
      react(n => n+1);
      haptic("success");
    } catch (error) {
      if (feedRequest.current !== controller) return;
      // The server might already have consumed the cracker. Require a GET
      // before allowing another feed, never retry a write on a lost response.
      if (error instanceof ApiError && error.status === 400) setNote(error.message);
      else setFailed(true);
    } finally {
      clearTimeout(timer);
      if (feedRequest.current === controller) {
        setFeeding(false);
        feedRequest.current = null;
      }
    }
  }

  return <main className="pet-home">
    <header>
      <button onClick={() => navigate(-1)} aria-label="Назад"><ArrowLeft size={22}/></button>
      <h1>Дом Яппо</h1>
      <button onClick={() => navigate("/shop")} aria-label={"Гардероб · монеты · "+user?.coins}>
        <Coins size={19} color="#ffce5b" weight="fill"/>{shortCount(user?.coins || 0)}
      </button>
    </header>
    {pet && <>
      <button type="button" className="pet-stage" onClick={greet} aria-pressed={playing}
          aria-label={playing ? "Остановить озвучку" : "Послушать фразу Яппо"}>
        {!minimal && <CityAir indoors/>}
        <Portrait key={code} code={code} reaction={reaction}/>
        {phrase && <span className="pet-line">
          <SpeakerHigh size={24} weight="fill"/><span><b lang={language}>{phrase}</b><small>{translations[index]}</small></span>
        </span>}
      </button>
      <section className="pet-info">
        <h2>{label}<small>{preview ? "Предпросмотр" : "Дружба · уровень "+pet.friendship}</small></h2>
        <p role="status">{note || (preview ? "Сейчас Яппо на этапе «"+pet.title+"»." : pet.line)}</p>
        <div className="pet-meters">
          {([["Радость",pet.joy,"#ff98ba"],["Сытость",pet.full,"#ffd367"],["Энергия",pet.energy,"#67eac5"]] as const).map(([name,value,color]) =>
            <div key={name}><span>{name}</span> <b>{value}%</b>
              <span className="pet-track" aria-hidden="true"><i style={{width:value+"%",background:color}}/></span>
            </div>)}
        </div>
      </section>
    </>}
    {failed ? <section role="alert" className="pet-sync">
      <p>Не удалось обновить данные. Проверь связь и загрузи их ещё раз.</p>
      <button className="nw-go" onClick={() => retry(n=>n+1)}>Обновить</button>
    </section> : !pet ? <p role="status">Открываем дом…</p> :
    <div className="pet-actions">
      {preview ? <button className="nw-go" onClick={() => { silence(); setPeek(undefined); react(0); setNote(""); }}>К моему Яппо</button>
        : pet.crackers > 0 ? <button className="nw-go" disabled={feeding || loading} onClick={feed}>
          {feeding ? "Угощаю…" : "Покормить · ×"+pet.crackers}</button>
        : <button className="nw-go" onClick={() => navigate("/")}>К урокам</button>}
      <button className="nw-ghost" onClick={() => navigate("/shop")}><TShirt size={19}/>Наряды</button>
    </div>}
    {pet && <section className="pet-growth">
      <h2>Как растёт Яппо</h2>
      <div role="group" aria-label="Этапы роста">
        {stages.map(([id,title],n) => <button key={id} type="button" aria-pressed={index===n}
          aria-current={current===n ? "step" : undefined} disabled={feeding}
          onClick={() => { silence(); setNote(""); setPeek(n===current ? undefined : n); react(0); }}>
            <img src={asset(id)+".webp"} alt="" onError={e => {e.currentTarget.hidden=true;}}/>{title}
        </button>)}
      </div>
      <p>{pet.next_title ? "До этапа «"+stages[current+1]?.[1]+"» ещё "+pet.days_to_next+" дн. " : ""}Крекеры можно получить за уроки.</p>
    </section>}
  </main>;
}
