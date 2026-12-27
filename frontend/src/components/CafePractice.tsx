import { nextPace } from "./CoursePace";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMinimal } from "../lib/presentation";
import { isMuted } from "../lib/sound";
import { haptic } from "../api";
import { chime, speakAloud, stopSpeech } from "../lib/speech";
import type { CafePractice, Story } from "../types";
import type { Completion } from "./StudyCheck";
import { ArrowRight, Check, Coffee, Fire, Lightbulb, SpeakerHigh, Star, Waveform, X } from "./icons";

export function CafeQuestion({ task, voice, choose, repeat, lang, name, picked, select }: {
  lang: string; name: string; picked: string; select: (id: string) => void;
  task: CafePractice; voice: boolean; choose: (answer: string) => void; repeat: () => void;
}) {
  const [hint, setHint] = useState(false);
  const answer = task.options.find(item => item.id === task.answer);
  const order = task.serving?.outcomes[picked];
  const phrase = order?.reply || task.phrase;
  useEffect(() => {
    if (!isMuted()) void speakAloud(phrase, lang);
    return stopSpeech;
  }, [phrase, lang]);
  return <section className={`story-card cafe-question ${task.serving ? "coffee-order" : ""}`}>
    <div className="journey-inline">
      <small><Waveform weight="fill" size={18} /> {name || "Собеседник"}</small>
      <button onClick={() => void speakAloud(phrase, lang)}><SpeakerHigh size={16}/>Ещё раз</button>
      <button aria-label="Послушать медленнее" onClick={() => void speakAloud(phrase, lang, .75)}>0,75×</button>
    </div>
    <h2 aria-live="polite" lang={lang}>{phrase}</h2>
    <p>{order?.explanation || task.translation}</p>
    <fieldset>
      <legend>{task.prompt}</legend>
      {task.options.map((op,i) => <button type="button" className={`choice-btn ${op.id !== picked ? "" : picked === task.answer ? "choice-good" : order ? "choice-on" : "choice-bad"}`}
        aria-pressed={op.id === picked} key={op.id} onClick={() => {
          const correct = op.id === task.answer;
          if (picked === op.id) {
            if (order && !isMuted()) void speakAloud(phrase, lang);
            if (!order && !correct) setHint(true);
            return;
          }
          select(op.id);
          setHint(!correct);
          chime(correct ? "ok" : "bad");
          haptic(correct ? "success" : "light");
        }}>
        <span className="choice-key">{String.fromCharCode(65+i)}</span>
        <span lang={lang}>{op.text}</span>
        {op.id === picked && (picked === task.answer ? <Check /> : order ? <Coffee /> : <X />)}
      </button>)}
    </fieldset>
    <div className="reply-info">
      <span aria-hidden="true">{task.hint}</span>
      {hint ? <p role="status">{task.hint}</p> :
        picked === task.answer && <p role="status" className="reply-meaning"><Check size={17} />{task.meaning}</p>}
    </div>
    {picked === task.answer && answer
      ? <button className="nw-go" onClick={() => choose(answer.text)}>{voice ? "Произнести ответ" : "Дальше"} <ArrowRight size={19}/></button>
      : <div className="cafe-foot">
          <button onClick={() => setHint(!hint)} aria-expanded={hint}><Lightbulb size={17}/>Подсказка</button>
          {order
            ? <button className="cafe-original" onClick={() => { select(""); setHint(false); }}>К вопросу Оливера</button>
            : voice && <button className="cafe-original" onClick={repeat}>{lang === "en" ? "Повторить за Оливером" : "Повторить фразу"}</button>}
        </div>}
  </section>;
}

export function SceneResult({ story, result }: { story: Story; result: Completion }) {
  const navigate = useNavigate();
  const lang = result.user.language;
  const minimal = useMinimal();
  const london = story.id === "en-1-story";
  const task = story.practice;
  const phrase = task?.options.find(op => op.id === task.answer)?.text;
  const next = result.next;
  const stars = result.xp_gained;
  useEffect(() => () => stopSpeech(), []);
  return <main className="journey-result">
    {!minimal && <img className="journey-sky" src={london ? "/journey/street.webp" : `/art/${story.city || "world"}-720.webp`} alt="" />}
    <button className="journey-round close" aria-label="На карту" onClick={() => navigate("/")}><X size={20}/></button>
    <small>{story.city_name || result.user.city} · {story.title}</small>
    <h1>Сцена пройдена</h1>
    <div className="journey-prize">
      <img src={london ? "/journey/coffee.webp" : "/journey/map-book.webp"} alt=""/>
      {Array.from({ length: 10 }, (_,i) => <i key={i} style={{left: (i%2 ? 72 : 8) + (i*11%18)+"%",top: (i*29%85+5)+"%"}}>✦</i>)}
    </div>
    <small>{london ? "Кафе открыто в профиле" : "Диалог завершён"}</small>
    <h2>{london ? "Кафе в Лондоне" : story.title}</h2>
    <div className="journey-metrics">
      <div><b><Star weight="fill" color="#ffce5b"/>+{stars}</b>Опыт</div>
      <div><b>{result.user.level}</b>Уровень</div>
      <div><b><Fire weight="fill" color="#ff8563"/>{result.user.streak}</b>Серия дней</div>
    </div>
    {task && phrase && <div className="journey-phrase">
      <small>{london ? "Фраза из кафе" : "Твоя фраза"}</small>
      <button onClick={() => void speakAloud(phrase, lang)}><strong lang={lang}>{phrase}</strong><SpeakerHigh size={22}/></button>
      <p>{task.meaning}</p>
    </div>}
    {result.pace_change && <p className="pace-change">{nextPace(result.pace_change)}</p>}
    {next && <div className="journey-next"><img src="/journey/passport.webp" alt=""/><div><small>Дальше</small>{next.title}</div></div>}
    <button className="nw-go" onClick={() => navigate(next ? (next.kind === "story" ? "/story/" : "/trial/") + next.id : "/")}>
      {next ? "Дальше по тропе" : "На карту"} <ArrowRight size={20}/>
    </button>
    {london && <button className="journey-extra" onClick={() => navigate("/call?scene=takeaway")}>Поговорить с бариста</button>}
  </main>;
}
