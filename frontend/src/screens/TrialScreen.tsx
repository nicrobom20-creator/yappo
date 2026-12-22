import { useLessonVoice } from "../lib/lessonVoice";
import { StudyCheck, type Completion } from "../components/StudyCheck";
import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useMemo, useRef, useState } from "react";
import { Fire, Lightbulb, Play, Star } from "../components/icons";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError, api, haptic } from "../api";
import { CityScene } from "../components/CityScene";
import { Character } from "../components/Character";
import { Companion } from "../components/Companion";
import { GoalRing, TopStats } from "../components/Shell";
import { SentenceGame } from "../components/SentenceGame";
import { SpeakGate } from "../components/SpeakGate";
import { GoldButton, StarBurst } from "../components/World";
import { StarsPayActions, StarsPlanTiles, useStarsCheckout, useStarsPrices } from "../components/StarsCheckout";
import type { StarsPlan } from "../lib/stars";
import { lessonLimitBlocked } from "../lib/lessonGate";
import { markUnlock, prefersReducedMotion } from "../lib/motion";
import { gentleLine, praiseLine } from "../lib/praise";
import { chime, phraseHit, preloadSpeech, speakAloud, stopSpeech } from "../lib/speech";
import { completeBubble, daysWord } from "../lib/world";
import { useApp } from "../state";
import type { Lesson, MascotId, Step } from "../types";

export function TrialScreen() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const talking = useLessonVoice();
  const { user, setUser, notify } = useApp();
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [blocked, setBlocked] = useState("");
  const [index, setIndex] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [checked, setChecked] = useState(false);
  const [matched, setMatched] = useState<number[]>([]);
  const [leftPick, setLeftPick] = useState<number | null>(null);
  const [built, setBuilt] = useState<string[]>([]);
  const [pool, setPool] = useState<string[]>([]);
  const [heard, setHeard] = useState("");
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
  const [burst, setBurst] = useState(0);
  const [checking, setChecking] = useState(false);
  const [done, setDone] = useState<{ xp: number; extra: number; replay?: boolean; next?: { id: string; kind: string; title: string } | null } | null>(null);
  const [forceLoad, setForceLoad] = useState(0);
  const loadedFor = useRef("");
  const speedTimer = useRef(0);
  const nextTimer = useRef(0);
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

  const step = lesson?.steps[index];
  const rightOrder = useMemo(() => (step?.type === "match" ? shuffle(step.pairs?.map((_, i) => i) || []) : []), [step]);

  useEffect(() => {
    setPraise("");
    setPicked(null);
    setChecked(false);
    setMatched([]);
    setLeftPick(null);
    setBuilt([]);
    setHeard("");
    setTyped("");
    setNote("");
    setHintText("");
    setHintStage(0);
    setHidden([]);
    setHintPair(null);
    if (step?.type === "build") {
      setPool(shuffle([...(step.answer as string[]), ...(step.extra || [])]));
    }
    if (step?.type === "vocab" || step?.type === "listen" || step?.type === "dictate") {
      const spoken = step.tts || step.word || step.phrase || "";
      void speakAloud(spoken, lesson?.tts || "en-US");
      const upcoming = lesson?.steps[index + 1];
      if (upcoming) preloadSpeech(upcoming.tts || upcoming.word || upcoming.phrase || "", lesson?.tts || "en-US");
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
    setBurst((value) => value + 1);
    chime(result.user.level > learner.level ? "level" : "win");
    haptic("success");
    const extra = (result.quests || []).reduce((total, item) => total + item.xp, 0);
    setDone({ xp: result.xp_gained + extra, extra, replay: result.replay, next: result.next });

  }

  function advance() {
    if (!lesson) return;
    if (index + 1 >= lesson.steps.length) {
      stopSpeech();
      hintRequest.current?.abort();
      setChecking(true);
    } else setIndex(value => value === index ? index + 1 : value);
  }

  function wrong(line = gentleLine(learner.name)) {
    setCombo(0);
    setPraise(line);
    chime("bad");
    haptic("error");
    if (step && ["choice", "gap", "speed"].includes(step.type) && typeof step.answer === "number") {
      const back = step.options?.[step.answer];
      if (step.prompt && back) {
        void api("/api/words", { method: "POST", body: JSON.stringify({ front: step.prompt, back }) }).catch(() => undefined);
      }
    }
  }

  function right(line?: string) {
    setCombo(value => value + 1);
    setPraise(line || praiseLine(combo + 1, learner.name));
    setBurst((value) => value + 1);
    chime("ok");
    haptic("success");
  }

  function pickOption(index: number) {
    haptic("select");
    setPicked(index);
  }

  function goNext() {
    haptic("light");
    advance();
  }

  function checkChoice() {
    if (!step || picked == null || checked) return;
    window.clearInterval(speedTimer.current);
    setChecked(true);
    if (picked === step.answer) right();
    else wrong();
  }

  function onMatchRight(rightIndex: number) {
    if (leftPick == null || !step?.pairs) return;
    if (leftPick === rightIndex) {
      setMatched((value) => [...value, leftPick]);
      right();
      if (matched.length + 1 >= step.pairs.length) nextTimer.current = window.setTimeout(advance, 450);
    } else wrong();
    setLeftPick(null);
  }

  function deferPhrase(front: string, back: string) {
    if (front && back) {
      void api("/api/words", { method: "POST", body: JSON.stringify({ front, back }) })
        .then(() => notify("Фраза сохранена в словаре для повторения."))
        .catch(() => notify("Фразу не удалось сохранить. Повтори урок с карты."));
    }
    advance();
  }

  function checkTyped() {
    if (!step?.phrase) return;
    setChecked(true);
    if (phraseHit(typed, step.phrase)) right();
    else {
      setNote(step.translation || "Послушай ещё раз и напиши ближе к фразе.");
      wrong();
    }
  }

  function pickTalk(beatIndex: number) {
    const beat = step?.beats?.[beatIndex];
    if (!beat) return;
    setChecked(true);
    setNote(beat.note);
    if (beat.best) right();
    else wrong(beat.note);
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
        body: JSON.stringify({ lesson_id: lesson.id, step_index: index, stage: Math.min(3, hintStage + 1) }),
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
        setLeftPick(null);
        setHintText(`Подсветил пару: «${step.pairs[next].left}» и её перевод.`);
      } else if (step.type === "talk" && step.beats) {
        const wrongBeats = step.beats.map((_, i) => i).filter((i) => !step.beats?.[i].best && !hidden.includes(i));
        if (wrongBeats.length) setHidden((items) => [...items, wrongBeats[Math.floor(Math.random() * wrongBeats.length)]]);
        setHintText("Убрал один неподходящий ответ. Выбери тот, что вежливее и по делу.");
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

  if (!done && step.type === "speak") {
    const total = Math.max(1, lesson.steps.length);
    return (
      <SpeakGate
        variant="stage"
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

  const pose = done || (praise && combo > 0) ? "celebrate" : praise ? "think"
    : picked !== null || leftPick !== null || typed.length ? "listen"
    : hintText || talking ? "point" : index === 0 ? "wave" : "idle";
  const hintsRemain = hintsLeft ?? Math.max(0, (user.usage.hints_limit ?? 5) - (user.usage.hints ?? 0));

  return (
    <div className="relative min-h-dvh overflow-hidden">
      <CityScene language={user.language} cityKey={lesson.city} lesson />
      <StarBurst token={burst} />
      <TopStats
        title={done ? "Урок пройден" : lesson.title}
        subtitle={`${lesson.city_name || user.city || "Путь"} · Уровень ${user.level}`}
        xp={user.xp}
        streak={user.streak}
        onBack={() => navigate("/")}
      />
      {done && (
        <motion.div
          className="complete-screen"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
        >
          {!prefersReducedMotion() && <Confetti />}
          <motion.div
            className="mb-3 h-48 w-48"
            initial={prefersReducedMotion() ? false : { x: -160, y: 30 }}
            animate={{ x: 0, y: 0 }}
            transition={{ type: "spring", stiffness: 70, damping: 14 }}
          >
            <Companion studio outfits={user.outfits} mascot={mascot} pose="celebrate" />
          </motion.div>
          <p className="complete-bubble">{completeBubble(learner.streak)}</p>
          <div className="flat-card complete-card">
            <div className="flat-kicker">Урок пройден</div>
            <div className="complete-xp">+{done.xp} <Star size={40} weight="fill" className="text-sun" aria-label="опыта" /></div>
            {done.extra > 0 && <p className="text-sm text-gold2">Из них {done.extra} XP за задания дня</p>}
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
      )}
      <div className={done ? "hidden" : "lesson-dock absolute inset-x-0 bottom-0 z-20 flex flex-col items-center px-3 pb-[max(16px,env(safe-area-inset-bottom))]"}>
        <AnimatePresence mode="wait">
          <motion.div
            key={done ? "done" : index}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="play-card mb-3 w-full"
          >
            {lesson.boss && !done && (
              <div className="mb-2 text-center text-[11px] uppercase tracking-[0.16em] text-gold2">Финал города</div>
            )}
            {combo > 1 && !done && (
              <div className="combo-pop mb-2 text-center text-sm text-gold2">Серия {combo}</div>
            )}
            <div className="lesson-coach">
              <Character studio outfits={user.outfits} mascot={mascot} pose={pose} talking={talking} className="lesson-actor" />
              <div className={praise ? (combo > 0 ? "result-ok" : "result-bad") : "text-sm text-cream/80"} aria-live="polite">
                {praise || stepHelp(step.type)}
              </div>
            </div>
            {done ? (
              <div className="text-center">
                <div className="font-display text-2xl">+{done.xp} XP</div>
                <p className="mt-1 text-sm text-cream/75">Дальше — следующий урок на карте.</p>
              </div>
            ) : step.type === "speed" ? (
              <div>
                <div className="mb-2 text-center text-sm text-gold2">{clock} с</div>
                <StepBody
                  step={step}
                  picked={picked}
                  checked={checked}
                  onPick={pickOption}
                  matched={matched}
                  leftPick={leftPick}
                  onLeft={setLeftPick}
                  rightOrder={rightOrder}
                  onRight={onMatchRight}
                  built={built}
                  pool={pool}
                  onTake={(token) => {
                    setPool((items) => items.filter((item) => item !== token));
                    setBuilt((items) => [...items, token]);
                  }}
                  onDrop={(token) => {
                    setBuilt((items) => items.filter((item) => item !== token));
                    setPool((items) => [...items, token]);
                  }}
                  heard={heard}
                  hidden={hidden}
                  hintPair={hintPair}
                  onPlay={() => speakAloud(step.tts || step.word || step.phrase || "", lesson.tts)}
                  onSlow={() => speakAloud(step.tts || step.word || step.phrase || "", lesson.tts, 0.75)}
                />
              </div>
            ) : step.type === "dictate" ? (
              <div>
                <div className="font-display text-xl leading-tight">{step.prompt}</div>
                <div className="mt-2 flex gap-3">
                  <button type="button" className="text-xs text-gold2" onClick={() => void speakAloud(step.phrase || "", lesson.tts)}><Play size={12} weight="fill" className="inline" /> ещё раз</button>
                  <button type="button" className="text-xs text-gold2" onClick={() => void speakAloud(step.phrase || "", lesson.tts, 0.75)}>медленно</button>
                </div>
                <input
                  className="field mt-3"
                  value={typed}
                  onChange={(event) => setTyped(event.target.value)}
                  placeholder="Напиши, что слышишь"
                  autoCapitalize="off"
                  autoCorrect="off"
                />
                {note && <p className="mt-2 text-sm text-cream/75">{note}</p>}
              </div>
            ) : step.type === "talk" ? (
              <div>
                <div className="font-display text-xl leading-tight">{step.prompt}</div>
                <div className="mt-3 grid gap-2">
                  {step.beats?.map((beat, beatIndex) => hidden.includes(beatIndex) ? null : (
                    <button
                      key={beat.text}
                      type="button"
                      disabled={checked}
                      onClick={() => pickTalk(beatIndex)}
                      className={`choice-btn px-3 py-3 text-left ${checked && beat.best ? "choice-good" : ""}`}
                    >
                      {beat.text}
                    </button>
                  ))}
                </div>
                {note && <p className="mt-3 text-sm text-cream/75">{note}</p>}
              </div>
            ) : step.type === "build" ? (
              <SentenceGame
                step={step}
                tts={lesson.tts}
                mascot={mascot}
                combo={combo}
                hearts={hearts}
                onPass={(line) => right(line)}
                onMiss={(line) => {
                  wrong(line);
                  setHearts(value => Math.max(0, value - 1));
                }}
                onNext={advance}
                hintsLeft={hintsRemain}
                onHint={askHint}
              />
            ) : (
              <StepBody
                step={step}
                picked={picked}
                checked={checked}
                onPick={pickOption}
                matched={matched}
                leftPick={leftPick}
                onLeft={setLeftPick}
                rightOrder={rightOrder}
                onRight={onMatchRight}
                built={built}
                pool={pool}
                onTake={(token) => {
                  setPool((items) => items.filter((item) => item !== token));
                  setBuilt((items) => [...items, token]);
                }}
                onDrop={(token) => {
                  setBuilt((items) => items.filter((item) => item !== token));
                  setPool((items) => [...items, token]);
                }}
                heard={heard}
                hidden={hidden}
                hintPair={hintPair}
                onPlay={() => speakAloud(step.tts || step.word || step.phrase || "", lesson.tts)}
                onSlow={() => speakAloud(step.tts || step.word || step.phrase || "", lesson.tts, 0.75)}
              />
            )}
          </motion.div>
        </AnimatePresence>
        {done ? (
          <div className="mb-3 w-full">
            <GoldButton
              onClick={() => {
                if (!done.next) navigate("/");
                else navigate(done.next.kind === "story" ? `/story/${done.next.id}` : `/trial/${done.next.id}`);
              }}
            >
              {done.next ? "Дальше по тропе" : "На карту"}
            </GoldButton>
          </div>
        ) : step.type === "speak" ? (
          <SpeakGate
            phrase={step.phrase || ""}
            lang={lesson.tts}
            onPass={() => {
              right();
              nextTimer.current = window.setTimeout(advance, 450);
            }}
            onDefer={() => deferPhrase(step.phrase || "phrase", step.translation || "")}
          />
        ) : step.type === "build" ? null : (
          <div className="mb-3 w-full">
            {(step.type === "choice" || step.type === "gap" || step.type === "speed") && !checked && (
              <GoldButton disabled={picked == null} onClick={checkChoice}>Проверить</GoldButton>
            )}
            {(step.type === "choice" || step.type === "gap" || step.type === "speed") && checked && <GoldButton onClick={goNext}>Дальше</GoldButton>}
            {step.type === "vocab" && <GoldButton onClick={advance}>Запомнил</GoldButton>}
            {step.type === "listen" && !checked && (
              <GoldButton disabled={picked == null} onClick={checkChoice}>Проверить</GoldButton>
            )}
            {step.type === "listen" && checked && <GoldButton onClick={goNext}>Дальше</GoldButton>}
            {step.type === "dictate" && !checked && (
              <GoldButton disabled={!typed.trim()} onClick={checkTyped}>Проверить</GoldButton>
            )}
            {step.type === "dictate" && checked && <GoldButton onClick={goNext}>Дальше</GoldButton>}
            {step.type === "talk" && checked && <GoldButton onClick={goNext}>Дальше</GoldButton>}
            {!checked && step.type !== "vocab" && hintsRemain > 0 && (
              <button type="button" className="hint-btn" onClick={() => void askHint()}>
                <Lightbulb size={16} weight="fill" />
                Подсказка{hintStage > 0 ? " ещё" : ""} · осталось {hintsRemain}
              </button>
            )}
            {hintText && <p className="hint-text" aria-live="polite">{hintText}</p>}
            {hintsRemain === 0 && (
              <button type="button" className="mt-2 w-full text-center text-xs text-gold2 underline" onClick={() => navigate("/premium")}>
                Подсказки кончились. Купить Premium — 10 в день
              </button>
            )}
          </div>
        )}
        <div className="lesson-progress mb-2 w-full">
          <div
            className="lesson-progress-fill"
            style={{ width: `${((done ? lesson.steps.length : index + Number(checked)) / lesson.steps.length) * 100}%` }}
          />
        </div>
        <div className="mb-2 text-[11px] font-extrabold text-cream/70">
          {done ? lesson.steps.length : index + 1} / {lesson.steps.length}
        </div>
      </div>
    </div>
  );
}

function StepBody(props: {
  step: Step;
  picked: number | null;
  checked: boolean;
  onPick: (index: number) => void;
  matched: number[];
  leftPick: number | null;
  onLeft: (index: number) => void;
  rightOrder: number[];
  onRight: (index: number) => void;
  built: string[];
  pool: string[];
  onTake: (token: string) => void;
  onDrop: (token: string) => void;
  heard: string;
  hidden: number[];
  hintPair: number | null;
  onPlay: () => void;
  onSlow?: () => void;
}) {
  const { step } = props;
  if (step.type === "vocab") {
    return (
      <div className="text-center">
        <div className="flex justify-center gap-3">
          <button onClick={props.onPlay} className="text-xs font-extrabold text-gold2"><Play size={12} weight="fill" className="inline" /> послушать</button>
          {props.onSlow && <button onClick={props.onSlow} className="text-xs text-gold2">медленно</button>}
        </div>
        <div className="break-words px-1 font-display text-3xl leading-tight">{step.word}</div>
        {step.reading && <div className="text-gold2">{step.reading}</div>}
        <div className="mt-1 text-cream/80">{step.translation}</div>
        {step.example && step.example !== step.word && <div className="mt-2 text-sm italic text-cream/70">{step.example}</div>}
      </div>
    );
  }
  if (step.type === "choice" || step.type === "listen" || step.type === "gap" || step.type === "speed") {
    return (
      <div>
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="font-display text-xl leading-tight">{step.prompt}</div>
            <div className="text-xs text-cream/60">{step.sub || (step.type === "listen" ? "Сначала послушай" : "")}</div>
          </div>
          {step.type === "listen" && (
            <div className="flex gap-1">
              <button onClick={props.onPlay} className="flat-pill is-icon" aria-label="Послушать"><Play size={16} weight="fill" /></button>
              {props.onSlow && <button onClick={props.onSlow} className="flat-pill">0.75</button>}
            </div>
          )}
        </div>
        <div className="mt-3 grid gap-2">
          {step.options?.map((option, optionIndex) => {
            if (props.hidden.includes(optionIndex)) return null;
            const chosen = props.picked === optionIndex;
            const good = props.checked && optionIndex === step.answer;
            const bad = props.checked && chosen && optionIndex !== step.answer;
            return (
              <button
                key={option}
                disabled={props.checked}
                onClick={() => props.onPick(optionIndex)}
                className={`choice-btn break-words px-3 py-3 text-left ${
                  good ? "choice-good" : bad ? "choice-bad" : chosen ? "choice-on" : ""
                }`}
              >
                <span className="choice-key">{String.fromCharCode(65 + optionIndex)}</span>
                {option}
                {good && <span className="float-right ml-2" aria-label="Верный ответ">✓</span>}
                {bad && <span className="float-right ml-2" aria-label="Ошибочный ответ">✕</span>}
              </button>
            );
          })}
        </div>
        {props.checked && step.explain && <p className="mt-3 text-sm text-cream/75">{step.explain}</p>}
      </div>
    );
  }
  if (step.type === "match" && step.pairs) {
    return (
      <div>
        <div className="font-display text-xl">{step.prompt}</div>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <div className="grid gap-2">
            {step.pairs.map((pair, pairIndex) => (
              <button
                key={pair.left}
                disabled={props.matched.includes(pairIndex)}
                onClick={() => props.onLeft(pairIndex)}
                className={`choice-btn match-btn ${
                  props.matched.includes(pairIndex) ? "is-matched" : props.leftPick === pairIndex ? "choice-on" : props.hintPair === pairIndex ? "is-hint" : ""
                }`}
              >
                {pair.left}
              </button>
            ))}
          </div>
          <div className="grid gap-2">
            {props.rightOrder.map((pairIndex) => (
              <button
                key={step.pairs?.[pairIndex].right}
                disabled={props.matched.includes(pairIndex)}
                onClick={() => props.onRight(pairIndex)}
                className={`choice-btn match-btn ${props.matched.includes(pairIndex) ? "is-matched" : props.hintPair === pairIndex ? "is-hint" : ""}`}
              >
                {step.pairs?.[pairIndex].right}
              </button>
            ))}
          </div>
        </div>
      </div>
    );
  }
  if (step.type === "build") {
    return (
      <div>
        <div className="font-display text-xl">{step.prompt}</div>
        <div className="text-sm text-cream/70">{step.ru}</div>
        <div className="build-slot mt-3">
          <div className="flex flex-wrap gap-2">
            {props.built.map((token, tokenIndex) => (
              <button key={`${token}-${tokenIndex}`} onClick={() => props.onDrop(token)} className="tile-token tile-token-lit max-w-full break-words">
                {token}
              </button>
            ))}
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {props.pool.map((token, tokenIndex) => (
            <button key={`${token}-${tokenIndex}`} onClick={() => props.onTake(token)} className="tile-token max-w-full break-words">
              {token}
            </button>
          ))}
        </div>
      </div>
    );
  }
  return (
    <div className="text-center">
      <div className="text-xs uppercase tracking-[0.16em] text-gold2">Скажи вслух</div>
      <div className="mt-1 break-words px-1 font-display text-3xl leading-tight">{step.phrase}</div>
      <div className="text-cream/75">{step.translation}</div>
      {step.hint && <div className="mt-2 text-sm text-cream/60">{step.hint}</div>}
      {props.heard && <div className="mt-2 text-sm text-gold2">Слышу: {props.heard}</div>}
    </div>
  );
}

/** One-line "what to do" for the companion, by step type. */
function stepHelp(type: Step["type"]) {
  switch (type) {
    case "listen": return "Нажми ▶, послушай и выбери перевод.";
    case "choice": return "Выбери правильный вариант.";
    case "gap": return "Выбери слово, которое подходит в пропуск.";
    case "speed": return "Отвечай быстро: таймер идёт.";
    case "match": return "Нажми слово слева, потом его перевод справа.";
    case "build": return "Собери фразу из слов по порядку.";
    case "dictate": return "Послушай и напиши, что услышал.";
    case "talk": return "Выбери лучший ответ в разговоре.";
    case "speak": return "Нажми на микрофон и скажи фразу вслух.";
    case "vocab": return "Послушай слово и запомни его.";
    default: return "Давай разберёмся вместе.";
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

function Confetti() {
  const colors = ["#FF6159", "#FFC22E", "#79D13C", "#4FA3FF"];
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden>
      {Array.from({ length: 18 }).map((_, index) => (
        <span
          key={index}
          className="confetti-bit"
          style={{
            left: `${6 + (index * 5) % 88}%`,
            animationDelay: `${(index % 6) * 0.08}s`,
            background: colors[index % colors.length],
            borderRadius: index % 3 === 0 ? 999 : 3,
          }}
        />
      ))}
    </div>
  );
}

function shuffle<T>(items: T[]): T[] {
  const copy = [...items];
  for (let index = copy.length - 1; index > 0; index -= 1) {
    const swap = Math.floor(Math.random() * (index + 1));
    [copy[index], copy[swap]] = [copy[swap], copy[index]];
  }
  return copy;
}
