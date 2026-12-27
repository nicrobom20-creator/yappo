import { PacePicker } from "../components/CoursePace";
import { useMinimal } from "../lib/presentation";
import { useLessonVoice } from "../lib/lessonVoice";
import { StudyCheck, type Completion } from "../components/StudyCheck";
import { motion } from "framer-motion";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, haptic } from "../api";
import { CityScene } from "../components/CityScene";
import { Character } from "../components/Character";
import { LondonDoorway } from "../components/LondonDoorway";
import { CafeQuestion, SceneResult } from "../components/CafePractice";
import { ArrowLeft, ArrowRight, SpeakerHigh } from "../components/icons";
import { MuteButton } from "../components/Shell";
import { SpeakGate } from "../components/SpeakGate";
import { useGesture, useLessonMute } from "../components/LessonStage";
import { isMuted } from "../lib/sound";
import { markUnlock, prefersReducedMotion } from "../lib/motion";
import { chime, doorbell, speakAloud, stopSpeech } from "../lib/speech";
import { useApp } from "../state";
import type { MascotId, Story } from "../types";

export function StoryScreen() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const talking = useLessonVoice();
  const { user, setUser, notify } = useApp();
  const minimal = useMinimal();
  // Both sides of the window share one time of day through the entire exchange.
  const [day] = useState(() => {
    const hour = new Date().getHours();
    return hour >= 6 && hour < 17;
  });
  const stage = useRef<HTMLDivElement>(null);
  const [revision, setRevision] = useState(0);
  const [story, setStory] = useState<Story | null>(null);
  const [index, setIndex] = useState(0);
  const [listening, setListening] = useState(false);
  const [reaction, setReaction] = useState<"sad" | "celebrate">();
  const voiceActivity = useCallback((active: boolean) => {
    if (active) setReaction(undefined);
    setListening(active);
  }, []);
  useLessonMute();
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);
  const [done, setDone] = useState<Completion | null>(null);
  const [spoken, setSpoken] = useState("");
  const [picked, setPicked] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setStory(null);
    setError("");
    setChecking(false);
    setDone(null);
    setReaction(undefined);
    setIndex(0);
    setSpoken("");
    setPicked("");
    api<Story>(`/api/stories/${id}`, {signal: controller.signal})
      .then(data => { if (!controller.signal.aborted) setStory(data); })
      .catch((reason: Error) => { if (!controller.signal.aborted) setError(reason.message); });
    return () => controller.abort();
  }, [id, revision]);

  const line = story?.lines[index];
  const gesture = useGesture(listening ? "listen" : reaction ||
    (line?.speaker === "npc" ? "point" : line?.emotion === "wave" ? "wave" : "idle"));
  useEffect(() => {
    if (!line || line.speaker === "npc" || checking || done || isMuted()) return;
    void speakAloud(line.text, "ru-RU");
    return stopSpeech;
  }, [line, checking, done]);

  // Measure at the tap, after assets have loaded and the WebView has settled.
  // Read every box before writing any transforms.
  const layout = useRef(new Map<HTMLElement, DOMRect>());
  function prepareTransition() {
    const root = stage.current;
    if (!root?.classList.contains("in-cafe") || prefersReducedMotion()) return;
    const elements = root.querySelectorAll<HTMLElement>(".story-avatar, .london-counter, .london-backdrop, .story-dialog");
    layout.current = new Map(Array.from(elements, el => [el, el.getBoundingClientRect()]));
    // Let the dialogue move up in front of the camera without squashing the shot.
    const doorway = root.querySelector<HTMLElement>(".london-doorway");
    if (doorway) doorway.style.height = doorway.getBoundingClientRect().height + "px";
  }

  useLayoutEffect(() => {
    const boxes = Array.from(layout.current, ([el, from]) => ({ el, from, to: el.getBoundingClientRect() }));
    layout.current.clear();
    if (prefersReducedMotion()) return;
    for (const { el, from, to } of boxes) {
      if (!el.isConnected || !from.height || !to.height || !el.animate) continue;
      const scale = el.classList.contains("story-dialog") ? 1 : from.height / to.height;
      const axis = el.classList.contains("story-avatar") ? "scale" : "scaleY";
      const transform = `translateY(${from.top - to.top}px) ${axis}(${scale})`;
      el.animate([{ transform }, { transform: "none" }], {
        duration: 300, easing: "cubic-bezier(.22,.7,.25,1)",
      });
    }
  }, [index, spoken]);

  function rehearse(text: string) {
    prepareTransition();
    setReaction(undefined);
    if (text === line?.text) setPicked("");
    setSpoken(text);
  }

  if (!user) return null;
  const level = user.level;
  const mascot = (user.mascot || "parrot") as MascotId;
  const gloss = line?.speaker === "npc" ? story?.lines[index + 1] : undefined;

  function finish(result: Completion) {
    setChecking(false);
    setUser(result.user);
    markUnlock(id, result.next?.id);
    haptic("success");
    chime(result.user.level > level ? "level" : "win");
    setDone(result);
  }

  function next() {
    if (!story || !line) return;
    stopSpeech();
    if (welcome && cafe && !isMuted()) doorbell();
    setPicked("");
    setReaction(undefined);
    const glossShown = line.speaker === "npc" && story.lines[index + 1]?.speaker === "mascot";
    const nextIndex = index + (glossShown ? 2 : 1);
    haptic("light");
    if (nextIndex >= story.lines.length) setChecking(true);
    else { prepareTransition(); setSpoken(""); setIndex(nextIndex); }
  }

  if (error) {
    return (
      <div className="grid min-h-dvh place-items-center px-6 text-center">
        <div>
          <p>{error}</p>
          <button className="mt-4 text-gold2" onClick={() => navigate("/")}>На карту</button>
        </div>
      </div>
    );
  }
  if (!story || !line) return <div className="grid min-h-dvh place-items-center text-cream/70">Сцена собирается…</div>;

  if (done) return <SceneResult story={story} result={done} />;
  if (checking) return <StudyCheck id={id} kind="stories" onDone={finish} />;

  const foreign = line.speaker === "npc";
  const london = story.id === "en-1-story";
  const cafe = !minimal && london;
  const welcome = london && index === 0 && !foreign;
  const localScene = !minimal && !cafe && story.practice && story.city;
  const reply = foreign && story.practice?.phrase === line.text ? story.practice : null;
  const vessel = reply?.serving?.outcomes[picked]?.vessel;
  const choosing = reply && !spoken;
  const positions = story.lines.flatMap((item, i) =>
    item.speaker === "mascot" && story.lines[i-1]?.speaker === "npc" ? [] : [i]);
  const answering = spoken && spoken !== line.text;
  function finishSpeaking(passed: boolean) {
    // Repeating the barista's prompt is a rehearsal, not the learner's order.
    if (reply && !answering) {
      rehearse("");
    } else {
      if (!passed) notify("Произношение пропущено. Сцену можно повторить с карты.");
      next();
    }
    if (passed) {
      setReaction("celebrate");
      chime("ok");
      haptic("success");
    }
  }
  const progress = <div className="journey-steps" aria-label="Шаги сцены">
    {positions.map(n => <i key={n} className={n <= index ? "filled" : ""}/>)}
    <b>{positions.indexOf(index)+1} / {positions.length}</b>
  </div>;

  return (
    <div ref={stage} className={`story-stage journey-story relative flex min-h-dvh flex-col ${welcome ? "coffee-opening" : ""} ${cafe ? "in-cafe" : localScene ? "local-scene" : ""}`}>
      {localScene && <img className="story-painting" src={`/art/${story.city}-720.webp`} alt="" />}
      {!minimal && !localScene && !cafe && <CityScene language={user.language} cityKey={story.city} lesson />}
      <header>
        <div className="journey-header">
          <button type="button" className="journey-round" aria-label="На карту" onClick={() => navigate("/")}><ArrowLeft size={20}/></button>
          {cafe || minimal ? progress : <div><h1>{story.title}</h1><small>{story.city_name || user.city} · Уровень {user.level}</small></div>}
          {!listening && <PacePicker pace={story.pace} onChange={() => setRevision(n => n+1)} />}
          <MuteButton />
        </div>
        {!minimal && !cafe && progress}
      </header>
      {minimal && <h1 className="focus-heading">{welcome ? "В кафе" : choosing ? "Выберите ответ" : foreign ? "Повторите фразу" : story.title}</h1>}
      <div className="story-guide" aria-hidden="true">
        {cafe && <img className="london-backdrop" alt="" src={day ? "/journey/london-window-day.webp" : "/journey/london-window.webp"} />}
        {cafe && <LondonDoorway outside={welcome} day={day} />}
        <Character studio={!minimal}
          className="story-avatar"
          outfits={user.outfits}
          mascot={mascot}
          pose={gesture}
          talking={talking}
        />
        {cafe && <div className="london-counter">
          {vessel && <div key={vessel} className={`coffee-serving ${vessel}`}>
            <img alt="" src={vessel === "cup" ? "/journey/for-here.webp" : "/journey/to-go.webp"} />
          </div>}
        </div>}
      </div>
      <div className="story-dialog relative z-20 flex flex-col items-center px-4 pb-[max(18px,env(safe-area-inset-bottom))]">
        {welcome ? <section className="story-card coffee-welcome">
          <div className="coffee-label">
            <svg viewBox="0 0 36 24" width="25" aria-hidden="true">
              <rect width="36" height="24" fill="#223f96"/>
              <path d="M0 0L36 24M36 0L0 24" stroke="white" strokeWidth="5"/>
              <path d="M0 0L36 24M36 0L0 24" stroke="#f74957" strokeWidth="2"/>
              <path d="M18 0V24M0 12H36" stroke="white" strokeWidth="8"/>
              <path d="M18 0V24M0 12H36" stroke="#f74957" strokeWidth="5"/>
            </svg>
            {story.title} · Уровень {user.level}
          </div>
          <h1>
            <button type="button" onClick={() => void speakAloud("Hello, London!", "en-GB")} aria-label="Послушать Hello, London!">
              <span lang="en">Hello, <em>London!</em></span>
              <SpeakerHigh size={19} weight="fill" />
            </button>
          </h1>
          <p>{line.text}</p>
          <button type="button" className="nw-go" onClick={next}>
            Начать диалог <ArrowRight size={22} />
          </button>
        </section> : choosing ? <CafeQuestion task={reply} voice={user.consent_voice} lang={user.language} name={line.name}
          picked={picked} select={id => {
            stopSpeech();
            setPicked(id);
            setReaction(!id ? undefined : id === reply.answer ? "celebrate" : "sad");
          }}
          choose={text => user.consent_voice ? rehearse(text) : next()}
          repeat={() => rehearse(line.text)} /> : <>
        <motion.div
          key={index}
          initial={prefersReducedMotion() ? false : { opacity: 0, y: 5 }}
          transition={{ duration: .18 }}
          animate={{ opacity: 1, y: 0 }}
          className="story-card mb-4 w-full text-left"
        >
          <div className="mb-2">
            <div className="text-xs uppercase tracking-[0.16em] text-gold2">{answering ? "Твой ответ" : foreign ? line.name || "Собеседник" : user.mascot_name || "Спутник"}</div>
          </div>
          <div className={`story-line break-words font-display text-[28px] leading-tight ${foreign ? "italic" : ""}`}>{spoken || line.text}</div>
          {foreign && gloss?.speaker === "mascot" && (
            <div className="mt-2 text-sm text-cream/75">{answering ? reply?.meaning : gloss.text}</div>
          )}
        </motion.div>
        {foreign ? (
          <SpeakGate
            phrase={spoken || line.text}
            lang={user.language}
            translation={answering ? reply?.meaning : gloss?.text}
            onPass={() => finishSpeaking(true)}
            onListening={voiceActivity}
            onMiss={() => setReaction("sad")}
            onDefer={() => finishSpeaking(false)}
          />
        ) : (
          <button type="button" className="gold-btn mb-4 h-12 w-full" onClick={next}>
            Дальше
          </button>
        )}
        </>}
      </div>
    </div>
  );
}
