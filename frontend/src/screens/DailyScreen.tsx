import { useLessonVoice } from "../lib/lessonVoice";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, haptic } from "../api";
import { ArrowLeft } from "../components/icons";
import { MuteButton } from "../components/Shell";
import { Character } from "../components/Character";
import { speakAloud, stopSpeech } from "../lib/speech";
import { useApp } from "../state";
import type { User } from "../types";

type Task = { repeat?: boolean; source?: string; id: string; context: string; prompt: string } & (
  { kind: "choice"; options: string[] } | { kind: "build"; parts: string[] }
);
interface Practice { language: string; topic: string; tasks: Task[] }
interface Review {
  user: User; correct: number; total: number; xp: number; scene: string; next_topic?: string;
  review: { audio?: string; prompt: string; answer: string; given: string; ok: boolean; hint: string }[];
}

export function DailyScreen() {
  const { user, setUser } = useApp();
  const navigate = useNavigate();
  const talking = useLessonVoice();
  const [practice, setPractice] = useState<Practice>();
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [order, setOrder] = useState<number[]>([]);
  const [review, setReview] = useState<Review>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0);
  const request = useRef<AbortController>();
  const task = practice?.tasks[index];

  useEffect(() => {
    const controller = new AbortController();
    request.current = controller;
    setError("");
    setPractice(undefined);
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

  if (!user) return null;
  const built = task?.kind === "build" ? order.map(i => task.parts[i]).join(practice?.language === "zh" ? "" : " ") : "";
  const ready = task?.kind === "choice" ? Boolean(answers[task.id]) : task && order.length === task.parts.length;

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
    try {
      const result = await api<Review>("/api/daily/complete", {
        method: "POST", signal, body: JSON.stringify({ answers: { ...answers, [task.id]: built } }),
      });
      if (signal?.aborted) return;
      setUser(result.user);
      setReview(result);
      if (result.xp > 0) haptic("success");
    } catch (reason) {
      if (!signal?.aborted) setError(reason instanceof ApiError ? reason.message : "Проверь связь и повтори отправку. Ответы сохранены на экране.");
    } finally { if (!signal?.aborted) setBusy(false); }
  }

  return (
    <main className="journey-daily">
      <div className="journey-header">
        <button className="journey-round" aria-label="На карту" onClick={() => navigate("/")}><ArrowLeft size={20}/></button>
        <h1>Практика дня</h1>
        <MuteButton/>
      </div>
      <header className="my-4 flex items-center justify-between gap-2">
        <div>
          <p className="kicker">{user.language_name} · 2 минуты</p>
          <h2 className="screen-title" aria-live="polite">{review ? `Верно · ${review.correct} из ${review.total}` : practice ? index < 2 ? "Разминка" : practice.topic : "Две минуты"}</h2>
          <p className="mt-2 text-sm text-cream/80">{review
            ? review.xp ? `+${review.xp} XP · День засчитан` : review.correct >= 3 ? "Награда за сегодня уже получена" : "Разбери ошибки и попробуй снова"
            : "Три верных ответа сохранят серию. Лимит уроков не расходуется."}</p>
        </div>
        <Character studio outfits={user?.outfits} mascot={user.mascot || "parrot"} className="h-24 w-24 shrink-0" talking={talking}
          pose={review ? (review.correct >= 3 ? "celebrate" : "think") : busy ? "think" : ready ? "point" : "wave"} />
      </header>
      {error && <div role="alert" className="my-4">{error} <button className="text-gold2 underline" onClick={() => setVersion(version + 1)}>Обновить</button></div>}
      {!error && !practice && <p role="status">Загружаю задания…</p>}
      {practice && task && !review && (
        <section className="glass-card grid gap-3" key={task.id}>
          <div className="journey-steps" aria-live="polite">{practice.tasks.map((item, i) => <i key={item.id} className={index >= i ? "filled" : ""}/>)}<b>{index + 1} / {practice.tasks.length}</b></div>
          <div className="text-sm text-cream/80">{task.repeat ? "Из твоих ошибок · вспомни ответ" : task.kind === "choice" ? "Выбери перевод" : "Собери ответ"}</div>
          {task.context && <button className="text-left text-gold2" onClick={() => void speakAloud(task.context, practice.language)}>▶ {task.context}</button>}
          <h2 className="mb-1 text-xl font-bold">{task.prompt}</h2>
          {task.kind === "choice" ? task.options.map((value,i) => (
            <button key={value} aria-pressed={answers[task.id] === value}
              className={`choice-btn daily-choice min-h-12 px-3 py-2 ${answers[task.id] === value ? "choice-on" : ""}`}
              onClick={() => setAnswers({ ...answers, [task.id]: value })}><span aria-hidden="true" className="choice-key">{String.fromCharCode(65+i)}</span>{value}</button>
          )) : <>
            <div className="min-h-12 border-b border-white/30 text-lg" aria-live="polite">{built || "… "}</div>
            {task.parts.map((value, i) => <button key={i} className="choice-btn min-h-12 px-3 py-2 disabled:opacity-40" disabled={busy || order.includes(i)}
              onClick={() => setOrder([...order, i])}>{value}</button>)}
            <button disabled={busy || !order.length} className="py-1 text-gold2" onClick={() => setOrder(order.slice(0, -1))}>Убрать последнюю часть</button>
          </>}
          <button className="nw-go disabled:opacity-50" disabled={!ready || busy} onClick={() => void next()}>
            {busy ? "Проверяю…" : index === practice.tasks.length - 1 ? "Проверить" : "Дальше"}
          </button>
        </section>
      )}
      {review && practice && <section className="grid gap-3">
        {review.next_topic && <p className="glass-card text-sm text-gold2">Завтра потренируем диалог по теме «{review.next_topic}».</p>}
        {review.review.map((row, i) => <article key={i} className="glass-card">
          <div className="text-sm text-cream/80">{row.ok ? "Верно" : "Повтори"} · {row.prompt}</div>
          {!row.ok && <div className="my-1 text-sm">Твой ответ · {row.given}</div>}
          {row.audio ? <button className="my-1 text-left text-lg font-bold text-gold2" onClick={() => void speakAloud(row.audio!, practice.language)}>▶ {row.answer}</button>
            : <b className="text-gold2">{row.answer}</b>}
          {row.hint && <p className="text-sm">{row.hint}</p>}
        </article>)}
        <button className="nw-go" onClick={() => navigate("/chat?scene=" + encodeURIComponent(review.scene))}>Продолжить разговор</button>
        <button className="py-2 text-gold2" onClick={() => navigate("/journal")}>Мой дневник</button>
        <button className="py-2 text-gold2" onClick={() => setVersion(version + 1)}>Пройти ещё раз</button>
      </section>}
    </main>
  );
}
