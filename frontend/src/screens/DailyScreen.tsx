import { useLessonVoice } from "../lib/lessonVoice";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, haptic } from "../api";
import { ArrowLeft, SpeakerHigh } from "../components/icons";
import { MuteButton } from "../components/Shell";
import { Character } from "../components/Character";
import { useGesture, useLessonMute } from "../components/LessonStage";
import { chime, speakAloud, stopSpeech } from "../lib/speech";
import { useApp } from "../state";
import type { User } from "../types";
import { useMinimal } from "../lib/presentation";
import "./review.css";

type Task = { repeat?: boolean; source?: string; id: string; context: string; prompt: string } & (
  { kind: "choice"; options: string[] } | { kind: "build"; parts: string[] }
);
interface Practice { language: string; topic: string; tasks: Task[] }
interface Review {
  user: User; correct: number; total: number; xp: number; scene: string; next_topic?: string;
  review: { audio?: string; prompt: string; answer: string; given: string; ok: boolean; hint: string }[];
}

// A replay can pass without new XP, or fail after the day was already credited.
const passedDaily = (result: Review) => result.correct >= 3;

export function DailyScreen() {
  const { user, setUser, notify } = useApp();
  const navigate = useNavigate();
  const talking = useLessonVoice();
  const minimal = useMinimal();
  const [practice, setPractice] = useState<Practice>();
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [order, setOrder] = useState<number[]>([]);
  const [review, setReview] = useState<Review>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [expired, setExpired] = useState(false);
  const [version, setVersion] = useState(0);
  const request = useRef<AbortController>();
  const task = practice?.tasks[index];
  const reaction = useGesture(!review ? "idle" : passedDaily(review) ? "celebrate" : "sad");
  useLessonMute();

  useEffect(() => {
    const controller = new AbortController();
    request.current = controller;
    setError("");
    setBusy(false);
    setPractice(undefined);
    setExpired(false);
    setReview(undefined);
    setIndex(0);
    setAnswers({});
    setOrder([]);
    api<Practice>("/api/daily", { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setPractice(data);
    }).catch(() => {
      if (!controller.signal.aborted) setError("Не удалось загрузить тренировку.");
    });
    return () => { controller.abort(); stopSpeech(); };
  }, [version, user?.language]);

  useLayoutEffect(() => { window.scrollTo(0,0); }, [index, version, review]);

  if (!user) return null;
  const level = user.level;
  const built = task?.kind === "build" ? order.map(i => task.parts[i]).join(practice?.language === "zh" ? "" : " ") : "";
  const ready = task?.kind === "choice" ? Boolean(answers[task.id]) : task && order.length === task.parts.length;

  async function listen(text: string) {
    if (!practice || busy) return;
    if (await speakAloud(text, practice.language) === "unavailable") {
      notify("Озвучка недоступна. Можно продолжить без звука.");
    }
  }

  async function next() {
    if (!practice || !task || busy || !ready) return;
    stopSpeech();
    if (index < practice.tasks.length - 1) {
      setIndex(index + 1);
      return;
    }
    const signal = request.current?.signal;
    setBusy(true);
    setError("");
    let result: Review;
    try {
      result = await api<Review>("/api/daily/complete", {
        method: "POST", signal, body: JSON.stringify({ answers: { ...answers, [task.id]: built } }),
      });
      if (!result.user || !Number.isInteger(result.correct) || !Array.isArray(result.review)) {
        throw new Error("Incomplete daily result");
      }
    } catch (reason) {
      if (!signal?.aborted) {
        setExpired(reason instanceof ApiError && reason.status === 409);
        setError(reason instanceof ApiError ? reason.message : "Проверь связь и повтори отправку. Ответы сохранены на экране.");
      }
      return;
    } finally { if (!signal?.aborted) setBusy(false); }
    if (signal?.aborted) return;
    setUser(result.user);
    setReview(result);
    const passed = passedDaily(result);
    chime(!passed ? "bad" : result.user.level > level ? "level" : result.xp ? "win" : "ok");
    haptic(passed ? "success" : "light");
  }

  return (
    <main className="journey-daily review-page review-daily">
      <div className="journey-header">
        <button className="journey-round" aria-label="На карту" onClick={() => navigate("/")}><ArrowLeft size={20}/></button>
        <h1>Практика дня</h1>
        <MuteButton/>
      </div>
      {practice && (review || !minimal) && <header className="review-intro">
        <div>
          <p className="kicker">{user.language_name} · 2 минуты</p>
          <h2 className="screen-title" aria-live="polite">{review ? `Верно · ${review.correct} из ${review.total}` : index < 2 ? "Разминка" : practice.topic}</h2>
          {review && <p className="review-caption">{review.xp ? `+${review.xp} XP · День засчитан`
            : passedDaily(review) ? "Награда за сегодня уже получена" : "Разбери ошибки и попробуй снова"}</p>}
        </div>
        <Character studio={!minimal} outfits={user.outfits} mascot={user.mascot || "parrot"} className="review-friend shrink-0" talking={talking}
          pose={review ? reaction : busy ? "think" : ready ? "point" : "wave"} />
      </header>}
      {!practice && (error ? <div role="alert" className="review-error">{error}
        <button className="review-link" onClick={() => setVersion(version + 1)}>Обновить</button>
      </div> : <p role="status">Загружаю задания…</p>)}
      {practice && task && !review && (
        <section className="glass-card review-task" key={task.id}>
          <div className="journey-steps" aria-live="polite">{practice.tasks.map((item, i) => <i key={item.id} className={index >= i ? "filled" : ""}/>)}<b>{index + 1} / {practice.tasks.length}</b></div>
          <div className="review-question">
            <div className="review-caption">{task.repeat ? "Повторение из урока" : task.kind === "build" ? "Собери ответ" : task.context ? "Продолжи разговор" : "Выбери перевод"}</div>
            {task.context && <button className="review-listen" lang={practice.language} disabled={busy} onClick={() => void listen(task.context)}>
              <SpeakerHigh size={20}/>{task.context}
            </button>}
            <h2>{task.prompt}</h2>
          </div>
          {task.kind === "choice" ? <div className="review-options">
            {task.options.map((value,i) => (
              <button key={value} aria-pressed={answers[task.id] === value} disabled={busy}
                className={`choice-btn daily-choice ${answers[task.id] === value ? "choice-on" : ""}`}
                onClick={() => setAnswers({ ...answers, [task.id]: value })}>
                {!minimal && <span aria-hidden="true" className="choice-key">{String.fromCharCode(65+i)}</span>}
                {value}
              </button>
            ))}
          </div> : <>
            <div className="review-built" aria-live="polite">
              {order.length ? order.map(i => <button key={i} disabled={busy} aria-label={`Убрать «${task.parts[i]}»`}
                onClick={() => setOrder(current => current.filter(part => part !== i))}>{task.parts[i]}</button>)
                : <span>Выбери части фразы по порядку</span>}
            </div>
            <div className="review-bank">
              {task.parts.map((value, i) => <button key={i} className="choice-btn" disabled={busy || order.includes(i)}
                onClick={() => setOrder([...order, i])}>{value}</button>)}
            </div>
            <button disabled={busy || !order.length} className="review-link" onClick={() => setOrder(order.slice(0, -1))}>Убрать последнюю часть</button>
          </>}
          <div className="review-actions">
            {index === 0 && <p className="review-caption">3 верных ответа сохранят серию. Лимит уроков не расходуется.</p>}
            {error && <div role="alert" className="review-error">{error}</div>}
            <button className="nw-go" disabled={(!ready && !expired) || busy} onClick={() => expired ? setVersion(version + 1) : void next()}>
              {busy ? "Проверяю…" : expired ? "Обновить тренировку" : error ? "Повторить отправку" : index === practice.tasks.length - 1 ? "Проверить" : "Дальше"}
            </button>
          </div>
        </section>
      )}
      {review && practice && <section className="grid gap-3 review-results">
        {review.next_topic && <p className="glass-card text-sm text-gold2">Завтра потренируем диалог по теме «{review.next_topic}».</p>}
        {review.review.map((row, i) => <article key={i} className="glass-card">
          <div className="text-sm text-cream/80">{row.ok ? "Верно" : "Повтори"} · {row.prompt}</div>
          {!row.ok && <div className="my-1 text-sm">Твой ответ · {row.given}</div>}
          {row.audio ? <button className="review-listen" onClick={() => void listen(row.audio!)}><SpeakerHigh size={20}/>{row.answer}</button>
            : <b className="text-gold2">{row.answer}</b>}
          {row.hint && <p className="text-sm">{row.hint}</p>}
        </article>)}
        <button className="nw-go" onClick={() => navigate("/chat?scene=" + encodeURIComponent(review.scene))}>Продолжить разговор</button>
        <button className="review-link" onClick={() => navigate("/journal")}>Мой дневник</button>
        <button className="review-link" onClick={() => setVersion(version + 1)}>Пройти ещё раз</button>
      </section>}
    </main>
  );
}
