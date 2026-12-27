import { nextPace } from "../components/CoursePace";
import { WrittenAnswer, SampleAnswer } from "../components/WrittenAnswer";
import { useMinimal } from "../lib/presentation";
import { gapParts, reviewWriting, writingMatch } from "../lib/writing";
import { LessonStage, Options } from "../components/LessonStage";
import { isMuted } from "../lib/sound";
import { StudyCheck, type Completion } from "../components/StudyCheck";
import { motion } from "framer-motion";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Fire, Lightbulb, Check, Star } from "../components/icons";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError, api, haptic } from "../api";
import { CityScene } from "../components/CityScene";
import { Character } from "../components/Character";
import { Companion } from "../components/Companion";
import { GoalRing, TopStats } from "../components/Shell";
import { SentenceGame } from "../components/SentenceGame";
import { SpeakGate } from "../components/SpeakGate";
import { GoldButton } from "../components/World";
import { StarsPayActions, StarsPlanTiles, useStarsCheckout, useStarsPrices } from "../components/StarsCheckout";
import type { StarsPlan } from "../lib/stars";
import { lessonLimitBlocked } from "../lib/lessonGate";
import { lessonCards, scheduleRecall, type LessonCard } from "../lib/lessonRecall";
import { markUnlock, prefersReducedMotion } from "../lib/motion";
import { chime, forgetLessonAudio, preloadSpeech, speakAloud, stopSpeech } from "../lib/speech";
import { completeBubble, daysWord } from "../lib/world";
import { useApp } from "../state";
import type { Lesson, MascotId, Step } from "../types";

export function TrialScreen() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { user, setUser, notify } = useApp();
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [cards, setCards] = useState<LessonCard[]>([]);
  const [blocked, setBlocked] = useState("");
  const [index, setIndex] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [checked, setChecked] = useState(false);
  const [matched, setMatched] = useState<number[]>([]);
  const [pair, setPair] = useState<{ side: "left" | "right"; index: number } | null>(null);
  const minimal = useMinimal();
  const [writing, setWriting] = useState(false);
  const [typed, setTyped] = useState("");
  const [note, setNote] = useState("");
  const [hintText, setHintText] = useState("");
  const [hintStage, setHintStage] = useState(0);
  const [hintsLeft, setHintsLeft] = useState<number | null>(null);
  const [hidden, setHidden] = useState<number[]>([]);
  const [hintPair, setHintPair] = useState<number | null>(null);
  const [combo, setCombo] = useState(0);
  const [hearts, setHearts] = useState(5);
  const [praise, setPraise] = useState("");
  const [clock, setClock] = useState(0);
  const [checking, setChecking] = useState(false);
  const [done, setDone] = useState<{ xp: number; extra: number; paceNote?: string; replay?: boolean; next?: { id: string; kind: string; title: string } | null } | null>(null);
  const [forceLoad, setForceLoad] = useState(0);
  const loadedFor = useRef("");
  const speedTimer = useRef(0);
  const nextTimer = useRef(0);
  const nextAudio = useRef(0);
  const hintRequest = useRef<AbortController | null>(null);
  const forceSeen = useRef(0);

  useEffect(() => {
    let cancel = false;
    const limited = lessonLimitBlocked(user);
    setBlocked("");
    const bumped = forceLoad !== forceSeen.current;
    if (bumped) forceSeen.current = forceLoad;
    if (!bumped && loadedFor.current === id) {
      if (limited && !lesson?.replay && !done) setBlocked("limit");
      return () => {
        cancel = true;
      };
    }
    loadedFor.current = "";
    setLesson(null);
    setCards([]);
    setChecking(false);
    setIndex(0);
    setDone(null);
    api<Lesson>(`/api/lessons/${id}`)
      .then((data) => {
        if (cancel) return;
        if (limited && !data.replay) {
          setBlocked("limit");
          return;
        }
        loadedFor.current = id;
        setLesson(data);
        setCards(lessonCards(data.steps));
        setBlocked("");
        setCombo(0);
        setHearts(5);
      })
      .catch((error: ApiError) => {
        if (cancel) return;
        loadedFor.current = "";
        setBlocked(error.message);
      });
    return () => {
      cancel = true;
    };
  }, [id, user?.premium, user?.usage?.lessons_limit, forceLoad]);

  useEffect(() => forgetLessonAudio, [id]);
  const card = cards[index];
  const step = card?.step;
  const rightOrder = useMemo(() => (step?.type === "match" ? shuffle(step.pairs?.map((_, i) => i) || []) : []), [step]);

  useLayoutEffect(() => {
    setPraise("");
    setPicked(null);
    setChecked(false);
    setMatched([]);
    setPair(null);
    setTyped("");
    setWriting(false);
    setNote("");
    setHintText("");
    setHintStage(0);
    setHidden([]);
    setHintPair(null);
    if (!isMuted() && (step?.type === "vocab" || step?.type === "listen" || step?.type === "dictate")) {
      const next = cards[index + 1]?.step;
      if (next) {
        const lang = lesson?.tts || "en-US";
        // Start the current line first so a pending preload can be reused.
        const timer = window.setTimeout(() => {
          if (!isMuted()) preloadSpeech(next.tts || next.word || next.phrase || "", lang);
        }, 280);
        nextAudio.current = timer;
      }
    }
    if (step?.type === "speed") {
      let remaining = step.seconds || 8;
      setClock(remaining);
      speedTimer.current = window.setInterval(() => {
        setClock(--remaining);
        if (remaining <= 0) {
          window.clearInterval(speedTimer.current);
          setChecked(true);
          setCombo(0);
          setPraise("Время вышло");
        }
      }, 1000);
    }
    return () => {
      window.clearInterval(speedTimer.current);
      window.clearTimeout(nextTimer.current);
      window.clearTimeout(nextAudio.current);
      hintRequest.current?.abort();
      hintRequest.current = null;
      stopSpeech();
    };
  }, [step]);

  if (!user) return null;
  const learner = user;
  const mascot: MascotId = user.mascot || "parrot";

  function finish(result: Completion) {
    setChecking(false);
    setUser(result.user);
    markUnlock(id, result.next?.id);
    if (result.unlocked_achievements?.length) notify(result.unlocked_achievements[0].title);
    chime(result.user.level > learner.level ? "level" : "win");
    haptic("success");
    const extra = (result.quests || []).reduce((total, item) => total + item.xp, 0);
    setDone({ xp: result.xp_gained + extra, extra, paceNote: nextPace(result.pace_change), replay: result.replay, next: result.next });

  }

  function advance() {
    if (!lesson) return;
    if (index + 1 >= cards.length) {
      stopSpeech();
      hintRequest.current?.abort();
      setChecking(true);
    } else setIndex(value => value === index ? index + 1 : value);
  }

  function wrong(line = "Разберём вместе") {
    setCombo(0);
    setPraise(line);
    chime("bad");
    haptic("light");
    if (step && !card.recall && ["choice", "gap", "speed"].includes(step.type) && typeof step.answer === "number") {
      const back = step.options?.[step.answer];
      if (step.prompt && back) {
        void api("/api/words", { method: "POST", body: JSON.stringify({ front: step.prompt, back }) }).catch(() => undefined);
      }
    }
  }

  function right(line?: string) {
    setCombo(value => value + 1);
    setPraise(line || "Верно!");
    chime("ok");
    haptic("success");
  }

  function pickOption(index: number) {
    haptic("select");
    setPicked(index);
  }

  function goNext() {
    haptic("light");
    if (checked && !combo) setCards(scheduleRecall(cards, index, picked));
    advance();
  }

  function checkChoice(selection: number | null) {
    if (!step || selection == null || checked) return;
    setPicked(selection);
    window.clearInterval(speedTimer.current);
    setChecked(true);
    stopSpeech();
    if (selection === (step.context?.answer ?? step.answer)) right();
    else wrong();
  }

  function pickPair(side: "left" | "right", index: number) {
    if (!step?.pairs || matched.includes(index)) return;
    if (!pair || pair.side === side) {
      setPair(pair?.index === index ? null : { side, index });
      setPraise("");
      haptic("select");
      return;
    }
    if (pair.index === index) {
      setMatched((value) => [...value, index]);
      right();
      if (matched.length + 1 >= step.pairs.length) nextTimer.current = window.setTimeout(advance, 450);
    } else wrong("Попробуйте другую пару");
    setPair(null);
  }

  function deferPhrase(front: string, back: string) {
    if (front && back) {
      void api("/api/words", { method: "POST", body: JSON.stringify({ front, back }) })
        .then(() => notify("Фраза сохранена в словаре для повторения."))
        .catch(() => notify("Фразу не удалось сохранить. Повтори урок с карты."));
    }
    advance();
  }

  function pickTalk(beatIndex: number) {
    const beat = step?.beats?.[beatIndex];
    if (!beat || checked) return;
    stopSpeech();
    setChecked(true);
    setNote(beat.note);
    setPicked(beatIndex);
    if (beat.best) right();
    else wrong();
  }

  /**
   * Hints depend on the step type and never show the first letter of a translation.
   * The server is only asked to spend one of today's hints; the text is built here
   * so it fits what the player is looking at.
   * Returns false when there is no hint left.
   */
  async function askHint(): Promise<boolean> {
    if (!lesson || !step || hintRequest.current) return false;
    const controller = new AbortController();
    hintRequest.current = controller;
    try {
      const result = await api<{ text: string; remaining: number }>("/api/hints", {
        method: "POST", signal: controller.signal,
        body: JSON.stringify({ lesson_id: lesson.id, step_index: card.source, stage: Math.min(3, hintStage + 1) }),
      });
      if (controller.signal.aborted) return false;
      const stage = Math.min(3, hintStage + 1);
      setHintStage(stage);
      setHintsLeft(result.remaining);
      const tts = lesson.tts;
      const spoken = step.tts || step.phrase || step.word || "";
      const options = step.options || [];
      const wrongLeft = () => options.map((_, i) => i).filter((i) => i !== step.answer && !hidden.includes(i));
      const dropWrong = (count: number) => {
        const pool = shuffle(wrongLeft());
        const gone = pool.slice(0, Math.max(0, Math.min(count, pool.length - 1)));
        if (!gone.length) return 0;
        setHidden((items) => [...items, ...gone]);
        setPicked(current => current != null && gone.includes(current) ? null : current);
        return gone.length;
      };
      if (step.type === "listen") {
        if (stage === 1) {
          void speakAloud(spoken, tts, 0.7);
          setHintText("Играю медленнее. Слушай слово за словом.");
        } else if (stage === 2) {
          setHintText(`Звучит так: «${step.phrase || step.tts || step.word || ""}»`);
        } else {
          const removed = dropWrong(2);
          setHintText(removed ? "Осталось вариантов · " + (options.length - hidden.length - removed)
            : step.explain || "Послушай фразу ещё раз.");
        }
      } else if (step.type === "choice" || step.type === "gap" || step.type === "speed") {
        const gone = dropWrong(1);
        const left = options.length - hidden.length - gone;
        setHintText(gone ? `Убрал один неверный вариант. Осталось ${left}.` : step.explain || "Неверных вариантов больше не убрать, выбирай.");
      } else if (step.type === "dictate") {
        const words = (step.phrase || "").split(/\s+/).filter(Boolean);
        if (stage === 1) {
          void speakAloud(step.phrase || "", tts, 0.7);
          setHintText(`Играю медленнее. В фразе ${words.length} ${wordsWord(words.length)}.`);
        } else if (stage === 2) {
          setHintText(`Начало: ${words.slice(0, Math.min(2, Math.max(1, words.length - 1))).join(" ")} …`);
        } else {
          setHintText(words.map((word, i) => (i === 0 || i === words.length - 1 ? word : "_".repeat(Math.min(5, word.length)))).join(" "));
        }
      } else if (step.type === "match" && step.pairs) {
        const open = step.pairs.map((_, i) => i).filter((i) => !matched.includes(i));
        const next = open.find((i) => i !== hintPair) ?? open[0];
        if (next === undefined) return true;
        setHintPair(next);
        setPair(null);
        setHintText(`Подсветил пару: «${step.pairs[next].left}» и её перевод.`);
      } else if (step.type === "talk" && step.beats) {
        const wrongBeats = step.beats.map((_, i) => i).filter((i) => !step.beats?.[i].best && !hidden.includes(i));
        if (wrongBeats.length) setHidden((items) => [...items, wrongBeats[Math.floor(Math.random() * wrongBeats.length)]]);
        setHintText("Убрал одну реплику. Проверь, что ответ подходит к ситуации.");
      } else {
        setHintText(step.hint || result.text);
      }
      return true;
    } catch (error) {
      if (controller.signal.aborted) return false;
      if (error instanceof ApiError && error.status === 429) {
        setHintText("Подсказки на сегодня закончились.");
        setHintsLeft(0);
        notify("В Premium — 10 подсказок в день.");
      } else notify(error instanceof Error ? error.message : "Подсказка не открылась");
      return false;
    } finally {
      if (hintRequest.current === controller) hintRequest.current = null;
    }
  }

  if (blocked === "limit") {
    return (
      <LimitNote
        text="На сегодня бесплатные испытания закончились. Premium открывает путь без лимита."
        onBack={() => navigate("/")}
        onPaid={() => {
          setBlocked("");
          loadedFor.current = "";
          setForceLoad((value) => value + 1);
        }}
      />
    );
  }
  if (blocked) {
    return (
      <div className="grid min-h-dvh place-content-center gap-4 px-6 text-center">
        <h1 className="screen-title" role="alert">{blocked}</h1>
        <button type="button" className="nw-go" onClick={() => navigate("/")}>На карту</button>
      </div>
    );
  }
  if (!lesson || !step) {
    return <div className="grid min-h-dvh place-items-center text-cream/70">Открываем урок…</div>;
  }

  if (checking) return <StudyCheck id={id} kind="lessons" onDone={finish} onLimit={() => { setChecking(false); setBlocked("limit"); }} />;

  const difficulty = { pace: lesson.pace, onChange: () => setForceLoad(value => value + 1) };
  if (!done && step.type === "speak") {
    const total = Math.max(1, cards.length);
    return (
      <SpeakGate
        key={index}
        variant="stage"
        difficulty={difficulty}
        city={lesson.city}
        phrase={step.phrase || ""}
        translation={step.translation || ""}
        lang={lesson.tts}
        title={lesson.title}
        kicker={`${(lesson.city_name || user.city || "Город").toUpperCase()} · ТЕМА ${index + 1}`}
        xp={lesson.xp}
        stepIndex={index}
        stepCount={total}
        onClose={() => navigate("/")}
        onPass={() => {
          right();
          nextTimer.current = window.setTimeout(advance, 450);
        }}
        onDefer={() => deferPhrase(step.phrase || "phrase", step.translation || "")}
      />
    );
  }


  const still = minimal || prefersReducedMotion();
  if (done) return (
    <div className="relative min-h-dvh overflow-hidden">
      {!minimal && <CityScene language={user.language} cityKey={lesson.city} lesson />}
      <TopStats
        title={"Урок пройден"}
        subtitle={`${lesson.city_name || user.city || "Путь"} · Уровень ${user.level}`}
        xp={user.xp}
        streak={user.streak}
        onBack={() => navigate("/")}
      />
        <motion.div
          className="complete-screen"
          initial={still ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
        >
          <motion.div
            className="mb-3 h-48 w-48"
            initial={still ? false : { y: 8, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: .22 }}
          >
            {still
              ? <Character className="h-full w-full" outfits={user.outfits} mascot={mascot} pose="celebrate" />
              : <Companion studio outfits={user.outfits} mascot={mascot} pose="celebrate" />}
          </motion.div>
          <p className="complete-bubble">{completeBubble(learner.streak)}</p>
          <div className="flat-card complete-card">
            <div className="flat-kicker">Урок пройден</div>
            <div className="complete-xp">+{done.xp} <Star size={40} weight="fill" className="text-sun" aria-label="опыта" /></div>
            {done.extra > 0 && <p className="text-sm text-gold2">Из них {done.extra} XP за задания дня</p>}
            {done.paceNote && <p className="pace-change">{done.paceNote}</p>}
            {done.replay && <p className="text-sm text-gold2">Урок уже зачтён. Повтор не расходует лимит.</p>}
            <div className="complete-tiles">
              <div className="complete-tile">
                <strong><Fire size={20} weight="fill" className="text-coral" aria-hidden /> {learner.streak}</strong>
                <span>{daysWord(learner.streak)} подряд</span>
              </div>
              <div className="complete-tile complete-tile-goal">
                <GoalRing
                  value={learner.usage?.studied_minutes || 0}
                  goal={learner.daily_goal || 0}
                  size={28}
                  tone={(learner.usage?.studied_minutes || 0) >= (learner.daily_goal || 0) ? "gold" : "green"}
                  complete={(learner.daily_goal || 0) > 0 && (learner.usage?.studied_minutes || 0) >= learner.daily_goal}
                />
                <div>
                  <strong>Цель дня</strong>
                  <span>
                    {(learner.daily_goal || 0) > 0 && (learner.usage?.studied_minutes || 0) >= learner.daily_goal
                      ? `${learner.usage.studied_minutes} из ${learner.daily_goal} мин`
                      : `≈ ${learner.usage?.studied_minutes || 0} из ${learner.daily_goal || 0} мин`}
                  </span>
                </div>
              </div>
            </div>
            <GoldButton
              onClick={() => {
                haptic("light");
                if (!done.next) navigate("/");
                else navigate(done.next.kind === "story" ? `/story/${done.next.id}` : `/trial/${done.next.id}`);
              }}
            >
              {done.next ? "Дальше по тропе" : "На карту"}
            </GoldButton>
          </div>
        </motion.div>
    </div>
  );

  // Running out of time isn't an incorrect answer.
  const timedOut = step.type === "speed" && checked && clock === 0;
  const pose = timedOut ? "think" : praise ? (combo > 0 ? "celebrate" : "sad")
    : picked !== null || pair || typed.length ? "listen"
    : hintText ? "point" : index === 0 ? "wave" : "idle";
  const hintsRemain = hintsLeft ?? Math.max(0, (user.usage.hints_limit ?? 5) - (user.usage.hints ?? 0));
  const vocabulary = step.type === "vocab";
  const context = step.context;
  const dialogue = step.type === "talk" && step.cue;
  const line = dialogue && checked && picked !== null ? step.beats?.[picked]?.reply : dialogue;
  const listening = step.type === "listen" || step.type === "dictate";
  const audio = line ? { phrase: line, lang: lesson.tts, listening: false, auto: true }
    : (vocabulary && (!writing || checked)) || listening
    ? { phrase: step.tts || step.word || step.phrase || "", lang: lesson.tts, listening, auto: !writing }
    : undefined;
  const options = context?.options || step.options || step.beats?.map(beat => beat.text) || [];
  const answer = context?.answer ?? (typeof step.answer === "number" ? step.answer : step.beats?.findIndex(beat => beat.best));
  const timed = step.type === "speed";
  const canRetry = checked && !combo && !timed && (step.type !== "talk" || !!dialogue);
  const prompt = context?.prompt || (vocabulary ? step.translation : step.prompt);
  const detail = context ? context.explanation : step.type === "dictate" ? step.phrase : note || step.explain;
  const task = step.type;
  const gap = task === "gap" ? gapParts(step.prompt) : null;
  const target = task === "dictate" ? step.phrase : vocabulary ? step.word : gap && answer != null ? options[answer] : undefined;
  const write = writing && !!target;
  const textPractice = write || task === "dictate";
  const kind = task === "dictate" ? "dictation" : gap ? "gap" : "translation";
  const feedback = checked && textPractice && target
    ? reviewWriting(typed,target,lesson.language || lesson.tts,kind) : undefined;
  const direct = task === "choice" || task === "gap" || task === "match" ||
    (minimal && !dialogue && (task === "talk" || task === "listen"));
  const instruction = write ? (gap ? "Дополните перевод" : "Напишите перевод")
    : task === "build" ? "Соберите фразу" : vocabulary ? context ? "Вспомните значение" : "Слово и перевод"
    : task === "match" ? "Найдите пары" : task === "dictate" ? "Запишите на слух" : listening ? "Послушайте фразу"
    : task === "gap" ? "Заполните пропуск" : dialogue ? "Продолжите разговор" : "Выберите ответ";
  const answerLang = lesson.language || lesson.tts;
  const keyboardToggle = target && task !== "dictate" && !checked && (
    <button type="button" className="write-toggle" aria-pressed={write} onClick={() => {
      stopSpeech();
      setWriting(!writing);
      setPicked(null);
      setHintText("");
    }}>{write ? "Вернуться к заданию" : "Ввести с клавиатуры"}</button>
  );
  function checkWriting() {
    if (!target || checked || !typed.trim()) return;
    setChecked(true);
    stopSpeech();
    const result = reviewWriting(typed, target, answerLang, kind);
    if (result.correct) right(result.message);
    else wrong(result.message);
  }
  return <LessonStage title={card.recall ? "Вспомним ещё раз" : minimal ? instruction : lesson.title} city={lesson.city} cafe={id === "en-1-vocab"}
    index={index} count={cards.length} pose={pose} audio={audio}
    difficulty={timed && !checked ? undefined : difficulty}
    speech={write ? <strong>{gap ? step.ru || "Дополните фразу" : step.translation}</strong>
      : line ? <strong lang={lesson.language} aria-live="polite">{line}</strong>
      : task === "match" ? <span aria-live="polite">
        {pair ? pair.side === "left" ? "Найдите пару справа" : "Найдите пару слева"
          : matched.length ? `Найдено пар · ${matched.length} из ${step.pairs?.length}` : "Начните с любой стороны"}
      </span>
      : direct && prompt ? <strong>{prompt}</strong>
      : minimal && task === "dictate" ? null
      : minimal && task === "build" ? <strong>{step.ru}</strong>
      : vocabulary ? <>
      <strong lang={lesson.language}>{step.word}</strong>
      {step.reading && <small>{step.reading}</small>}
    </> : timed ? <strong>{clock} с</strong> : stepHelp(task)}
    actions={task !== "build" && <div className={context && !write ? checked ? "learn-response" : "learn-response learn-prompt" : "contents"} key={index}>
      {checked && <div role="status" className={`learn-feedback ${combo ? "is-right" : ""}`}>
        <b>{combo ? <Check weight="bold"/> : <Lightbulb weight="fill" />}{praise}</b>
        {feedback && target ? <>
          {feedback.alternative && <small>В уроке эта фраза звучит так</small>}
          {(!feedback.correct || feedback.alternative) &&
            <SampleAnswer target={target} focus={feedback.focus} lang={lesson.language || lesson.tts}/>}
          {task === "dictate" && step.translation && <p>{step.translation}</p>}
        </> : <>
          {context && <strong>{step.word} — {step.translation}</strong>}
          {detail && <p>{detail}</p>}
        </>}
      </div>}
      {!checked && !write && !vocabulary && !card.recall && hintsRemain > 0 &&
        <button type="button" className="learn-hint" onClick={() => void askHint()}>
          <Lightbulb size={17} weight="fill" />{hintStage ? "Ещё подсказка" : "Подсказка"} · {hintsRemain}
        </button>}
      {write && keyboardToggle}
      {!checked && hintText && <p className="learn-note" role="status">{hintText}</p>}
      {checked ? <div className="learn-buttons">
        {canRetry && <button className="learn-repeat" onClick={() => {
          setPicked(null); setChecked(false); setPraise(""); setNote("");
        }}>Ещё раз</button>}
        <button className="nw-go" onClick={goNext}>Дальше</button>
      </div> : textPractice ? <button className="nw-go" disabled={!typed.trim()} onClick={checkWriting}>Проверить</button>
      : context ?
        <details className="learn-translation"><summary>Показать перевод</summary>{step.translation}</details>
      : vocabulary ? <button className="nw-go" onClick={goNext}>Запомнил</button>
      : task !== "match" && task !== "talk" && <button className="nw-go" disabled={picked == null} onClick={() => checkChoice(picked)}>Проверить</button>}
    </div>}>
    {index === 0 && !checked && !write && !timed && lesson.adaptation?.note &&
      <p className="learn-note">{lesson.adaptation.note}</p>}
    {task === "build" ?
      <SentenceGame step={step} tts={lesson.tts} combo={combo} hearts={hearts}
        onPass={right} onMiss={line => { wrong(line); setHearts(value => Math.max(0, value - 1)); }}
        onRetry={() => setPraise("")}
        onNext={advance} hintsLeft={hintsRemain} onHint={askHint} />
      : <fieldset>
        <legend className={direct || write ? "sr-only" : ""}>{write ? gap ? "Дополните фразу" : "Напишите перевод" : prompt}</legend>
        {gap && !write && step.ru && <p className="learn-note">{step.ru}</p>}
        {!write && !minimal && step.sub && step.sub !== step.ru && step.sub !== prompt &&
          step.sub !== "Как бы ты сказал?" && <p className="learn-note">{step.sub}</p>}
        {textPractice ? <WrittenAnswer value={typed} update={setTyped} check={checkWriting}
          checked={checked} gap={gap} kind={kind} lang={lesson.language || lesson.tts}/>
          : task === "match" ?
          <Match step={step} matched={matched} selected={pair} pick={pickPair}
            rightOrder={rightOrder} hintPair={hintPair} />
          : vocabulary && !context ?
          step.example && !writingMatch(step.example, step.word || "") &&
            <p className="learn-note"><span lang={answerLang}>{step.example}</span><br/>{step.example_ru}</p>
          : <Options options={options} hidden={hidden} selected={picked}
              pictures={context?.pictures} pick={context ? checkChoice : task === "talk" ? pickTalk : pickOption} reveal={checked ? answer : undefined} />}
        {!write && keyboardToggle}
        {task === "match" && praise && <p className="learn-note" role="status">{praise}</p>}
      </fieldset>}
  </LessonStage>;
}

function Match(props: {
  step: Step;
  matched: number[];
  selected: { side: "left" | "right"; index: number } | null;
  pick: (side: "left" | "right", index: number) => void;
  rightOrder: number[];
  hintPair: number | null;
}) {
  const pairs = props.step.pairs;
  if (!pairs) return null;
  function tile(side: "left" | "right", index: number) {
    const done = props.matched.includes(index);
    const picked = props.selected?.side === side && props.selected.index === index;
    const state = done ? "is-matched" : picked ? "choice-on" : props.hintPair === index ? "is-hint" : "";
    return <button key={index} type="button" className={`choice-btn match-btn ${state}`}
      disabled={done} aria-pressed={picked} onClick={() => props.pick(side, index)}>{pairs?.[index][side]}</button>;
  }
  return <div className="practice-pairs mt-3 grid grid-cols-2 gap-2">
    <div className="grid gap-2">{pairs.map((_, i) => tile("left", i))}</div>
    <div className="grid gap-2">{props.rightOrder.map(i => tile("right", i))}</div>
  </div>;
}

function stepHelp(type: Step["type"]) {
  switch (type) {
    case "listen": return "Узнаёшь фразу на слух?";
    case "build": return "Выбранное слово можно вернуть.";
    case "dictate": return "Запишите фразу на слух.";
    case "talk": return "Как ответишь собеседнику?";
  }
}

function wordsWord(count: number) {
  const mod10 = count % 10, mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) return "слово";
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return "слова";
  return "слов";
}

function LimitNote({ text, onBack, onPaid }: { text: string; onBack: () => void; onPaid?: () => void }) {
  const { user } = useApp();
  const [plan, setPlan] = useState<StarsPlan>("year");
  const [left, setLeft] = useState(() => formatReset(user?.timezone || "Europe/Moscow"));
  const { starsPrices, starsPricesState } = useStarsPrices();
  const { busy, starsNote, checking, pay, payStars } = useStarsCheckout(plan, onPaid);

  useEffect(() => {
    const tick = () => setLeft(formatReset(user?.timezone || "Europe/Moscow"));
    tick();
    const timer = window.setInterval(tick, 30000);
    return () => window.clearInterval(timer);
  }, [user?.timezone]);

  return (
    <div className="relative grid min-h-dvh place-items-end px-4 pb-8">
      <CityScene language={user?.language || "world"} />
      <div className="relative z-10 w-full max-w-sm">
        <div className="pointer-events-none absolute -top-28 left-1 h-36 w-32 -rotate-6">
          <Companion studio mascot={(user?.mascot || "parrot") as MascotId} pose="idle" className="h-full w-full" />
        </div>
        <div className="flat-card p-5 text-center">
          <h1 className="font-display text-3xl leading-tight">На сегодня уроки кончились</h1>
          <p className="mt-2 text-sm text-cream/75">{text}</p>
          <p className="mt-2 text-xs text-gold2">сброс лимита через {left}</p>
          {onPaid && (
            <>
              {starsNote && (
                <div className="mt-3 text-sm text-cream" role="status">
                  {starsNote}
                </div>
              )}
              <div className="mt-5 text-left">
                <StarsPlanTiles plan={plan} onPlan={setPlan} starsPrices={starsPrices} starsPricesState={starsPricesState} />
              </div>
              <StarsPayActions
                plan={plan}
                busy={busy}
                checking={checking}
                onStars={() => void payStars()}
                onCard={() => void pay()}
              />
            </>
          )}
          <div className="mt-3 grid gap-2">
            <button onClick={onBack} className="text-sm text-gold2">Вернуться на карту</button>
          </div>
        </div>
      </div>
    </div>
  );
}

function formatReset(timeZone: string) {
  const now = new Date();
  let hour = 0;
  let minute = 0;
  let second = 0;
  try {
    const parts = new Intl.DateTimeFormat("en-US", {
      timeZone,
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    }).formatToParts(now);
    const read = (type: string) => Number(parts.find((part) => part.type === type)?.value || 0);
    hour = read("hour") % 24;
    minute = read("minute");
    second = read("second");
  } catch {
    hour = now.getHours();
    minute = now.getMinutes();
    second = now.getSeconds();
  }
  const left = 24 * 3600 - (hour * 3600 + minute * 60 + second);
  const h = Math.floor(left / 3600);
  const m = Math.floor((left % 3600) / 60);
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

function shuffle<T>(items: T[]): T[] {
  const copy = [...items];
  for (let index = copy.length - 1; index > 0; index -= 1) {
    const swap = Math.floor(Math.random() * (index + 1));
    [copy[index], copy[swap]] = [copy[swap], copy[index]];
  }
  return copy;
}
