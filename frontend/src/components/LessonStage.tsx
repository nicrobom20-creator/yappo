import { PacePicker, type PaceProps } from "./CoursePace";
import { useMinimal } from "../lib/presentation";
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { useLessonVoice } from "../lib/lessonVoice";
import { isMuted } from "../lib/sound";
import { speakAloud, stopSpeech } from "../lib/speech";
import { useApp } from "../state";
import type { Pose, Step } from "../types";
import { Character } from "./Character";
import { cityOf } from "./CityScene";
import { ArrowLeft, Check, SpeakerHigh, X } from "./icons";
import { MuteButton } from "./Shell";
import "./lessonPractice.css";

// A gesture should finish even if the learner spends a long time reading.
export function useGesture(pose: Pose) {
  const [finished, setFinished] = useState(false);
  useLayoutEffect(() => {
    setFinished(false);
    const reaction = pose === "celebrate" || pose === "sad";
    if (!reaction && pose !== "wave" && pose !== "point") return;
    const timer = window.setTimeout(() => setFinished(true), reaction ? 1100 : 2500);
    return () => window.clearTimeout(timer);
  }, [pose]);
  return finished ? "idle" : pose;
}

export function useLessonMute() {
  useEffect(() => {
    const sync = () => { if (isMuted()) stopSpeech(); };
    window.addEventListener("yappo-sound", sync);
    return () => window.removeEventListener("yappo-sound", sync);
  }, []);
}

type ReplayProps = { phrase: string; lang: string; listening: boolean; auto: boolean };

export function Replay({ phrase, lang, listening, auto }: ReplayProps) {
  const [state, setState] = useState<"idle" | "loading" | "playing" | "failed">("idle");
  const [reveal, setReveal] = useState(false);
  const version = useRef(0);
  async function play(rate = 1) {
    const id = ++version.current;
    setReveal(false);
    setState("loading");
    const result = await speakAloud(phrase,lang,rate,() => {
      if (version.current === id) setState("playing");
    }, "exercise");
    if (version.current === id) setState(result === "unavailable" ? "failed" : "idle");
  }
  useEffect(() => {
    if (auto && !isMuted()) void play();
    return () => { version.current++; stopSpeech(); };
  }, [phrase,lang,auto]);
  return <>
    <div className={`learn-replay replay-${state}`}>
      <button type="button" aria-label="Послушать" onClick={() => void play()}>
        <SpeakerHigh size={23} weight="fill" />
      </button>
      <button type="button" aria-label="Послушать медленнее" onClick={() => void play(.75)}>0,75×</button>
    </div>
    {state === "loading" && <span className="sr-only" role="status">Загружаю озвучку</span>}
    {state === "failed" && <div className="audio-help">
      <small role="status">Звук недоступен. Попробуйте ещё раз.</small>
      {listening && (reveal ? <strong lang={lang}>{phrase}</strong> :
        <button type="button" onClick={() => setReveal(true)}>Показать фразу</button>)}
    </div>}
  </>;
}

interface StageProps {
  title: string;
  city?: string;
  cafe?: boolean;
  index: number;
  count: number;
  pose: Pose;
  speech: ReactNode;
  audio?: ReplayProps;
  difficulty?: PaceProps;
  children: ReactNode;
  actions?: ReactNode;
}

export function LessonStage({ title, city, cafe, index, count, pose, speech, audio, difficulty, children, actions }: StageProps) {
  const minimal = useMinimal();
  const { user } = useApp();
  const navigate = useNavigate();
  const talking = useLessonVoice();
  const gesture = useGesture(pose);
  useLessonMute();
  useLayoutEffect(() => { window.scrollTo(0, 0); }, [index]);
  const location = city || cityOf(user?.language || "");
  const image = cafe ? "/journey/london-window.webp" : location === "london" ? "/journey/street.webp" : `/art/${location}-720.webp`;
  return <main className="learning">
    <div className={`learn-scene ${cafe ? "learn-counter" : ""}`} style={minimal ? undefined : { backgroundImage: `url(${image})` }}>
      <header className="journey-header">
        <button className="journey-round" aria-label="На карту" onClick={() => navigate("/")}><ArrowLeft size={20}/></button>
        <div>
          <h1>{title}</h1>
          {count > 0 && <div className="learn-meter">
            <progress aria-label="Шаг урока" value={index+1} max={count} />
            <b>{index+1} / {count}</b>
          </div>}
        </div>
        {difficulty && <PacePicker {...difficulty} />}
        <MuteButton />
      </header>
      {!minimal && cafe && <div className="learn-bar" aria-hidden="true" />}
      <div className="learn-guide">
        <Character studio={!minimal} className="lesson-actor" mascot={user?.mascot || "parrot"} outfits={user?.outfits}
          pose={gesture} talking={talking} />
        <div key={index} className={`learn-bubble${speech ? "" : " replay-only"}`}>
          {speech}
          {audio && <Replay {...audio} />}
        </div>
      </div>
    </div>
    <section className="learn-panel">
      <div className="learn-task" key={index}>{children}</div>
      {actions && <div className="learn-actions">{actions}</div>}
    </section>
  </main>;
}

export function Options({ options, selected, pick, reveal, pictures, hidden = [] }: {
  pictures?: NonNullable<Step["context"]>["pictures"];
  options: string[]; selected?: number | null; pick: (index: number) => void; reveal?: number; hidden?: number[];
}) {
  return <div className={`learn-options ${pictures ? "learn-pictures" : options.length === 2 ? "two-choices" : ""}`}>
    {options.map((option, i) => {
      if (hidden.includes(i)) return null;
      const chosen = selected === i;
      const good = i === reveal;
      const bad = reveal != null && chosen && !good;
      return <button key={i} type="button" disabled={reveal != null} aria-pressed={chosen}
        className={`choice-btn ${good ? "choice-good" : bad ? "choice-bad" : chosen ? "choice-on" : ""}`}
        onClick={() => pick(i)}>
        {pictures?.[i] ? <img src={`/journey/${pictures[i]}.webp`} alt="" draggable="false" />
          : <span aria-hidden className="choice-key">{String.fromCharCode(65+i)}</span>}
        <span className="choice-text">{option}</span>
        {good ? <Check aria-label="Верный ответ" /> : bad ? <X aria-label="Ошибочный ответ" /> : null}
      </button>;
    })}
  </div>;
}
