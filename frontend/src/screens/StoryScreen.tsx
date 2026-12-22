import { useLessonVoice } from "../lib/lessonVoice";
import { StudyCheck, type Completion } from "../components/StudyCheck";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, haptic } from "../api";
import { CityScene } from "../components/CityScene";
import { Character } from "../components/Character";
import { CafeQuestion, SceneResult } from "../components/CafePractice";
import { ArrowLeft } from "../components/icons";
import { MuteButton } from "../components/Shell";
import { SpeakGate } from "../components/SpeakGate";
import { StarBurst } from "../components/World";
import { markUnlock } from "../lib/motion";
import { chime, speakAloud, stopSpeech } from "../lib/speech";
import { useApp } from "../state";
import type { MascotId, Story } from "../types";

export function StoryScreen() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const talking = useLessonVoice();
  const { user, setUser, notify } = useApp();
  const [story, setStory] = useState<Story | null>(null);
  const [index, setIndex] = useState(0);
  const [listening, setListening] = useState(false);
  const [heardReady, setHeardReady] = useState(false);
  const [burst, setBurst] = useState(0);
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);
  const [done, setDone] = useState<Completion | null>(null);
  const [spoken, setSpoken] = useState("");

  useEffect(() => {
    api<Story>(`/api/stories/${id}`).then(setStory).catch((reason: Error) => setError(reason.message));
  }, [id]);

  const line = story?.lines[index];
  useEffect(() => {
    if (!line || line.speaker === "npc") return;
    setHeardReady(false);
    let active = true;
    void speakAloud(line.text, "ru-RU").then(() => { if (active) setHeardReady(true); });
    return () => { active = false; stopSpeech(); };
  }, [index, line?.text, line?.speaker]);

  if (!user) return null;
  const mascot = (user.mascot || "parrot") as MascotId;
  const gloss = line?.speaker === "npc" ? story?.lines[index + 1] : undefined;

  function finish(result: Completion) {
    setChecking(false);
    setUser(result.user);
    markUnlock(id, result.next?.id);
    haptic("success");
    chime("win");
    setDone(result);

  }

  function next() {
    if (!story || !line) return;
    const glossShown = line.speaker === "npc" && story.lines[index + 1]?.speaker === "mascot";
    const nextIndex = index + (glossShown ? 2 : 1);
    haptic("light");
    if (nextIndex >= story.lines.length) setChecking(true);
    else { setSpoken(""); setIndex(nextIndex); }
  }

  function deferLine() {
    if (!line) return;
    notify("Произношение пропущено. Сцену можно повторить с карты.");
    next();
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
  const cafe = story.id === "en-1-story";
  const reply = foreign && story.practice?.phrase === line.text ? story.practice : null;
  const choosing = reply && !spoken;
  const answering = spoken && spoken !== line.text;

  return (
    <div className={`story-stage journey-story relative flex min-h-dvh flex-col ${cafe ? "in-cafe" : ""}`}>
      {!cafe && <CityScene language={user.language} cityKey={story.city} lesson />}
      <StarBurst token={burst} />
      <header>
        <div className="journey-header">
          <button type="button" className="journey-round" aria-label="На карту" onClick={() => navigate("/")}><ArrowLeft size={20}/></button>
          <div><h1>{story.title}</h1><small>{story.city_name || user.city} · Уровень {user.level}</small></div>
          <MuteButton />
        </div>
        <div className="journey-steps" aria-label="Шаги сцены">
          {story.lines.map((_, n) => <i key={n} className={n <= index ? "filled" : ""}/>)}
          <b>{index+1} / {story.lines.length}</b>
        </div>
      </header>
      <div className="story-guide" aria-hidden="true">
        <Character studio
          className="story-avatar"
          outfits={user.outfits}
          mascot={mascot}
          pose={listening ? "listen" : foreign ? "point" : line.emotion === "wave" ? "wave" : "idle"}
          talking={talking}
        />
      </div>
      <div className="story-dialog relative z-20 flex flex-col items-center px-4 pb-[max(18px,env(safe-area-inset-bottom))]">
        {choosing ? <CafeQuestion task={reply} voice={user.consent_voice}
          choose={text => user.consent_voice ? setSpoken(text) : next()}
          repeat={() => setSpoken(line.text)} /> : <>
        <motion.div
          key={index}
          initial={{ opacity: 0, y: 10 }}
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
            onPass={() => {
              setBurst((value) => value + 1);
              chime("ok");
              haptic("success");
              next();
            }}
            onListening={setListening}
            onDefer={deferLine}
          />
        ) : (
          <button type="button" className="gold-btn mb-4 h-12 w-full" disabled={!heardReady} onClick={next}>
            {heardReady ? "Дальше" : "Слушай…"}
          </button>
        )}
        </>}
      </div>
    </div>
  );
}
