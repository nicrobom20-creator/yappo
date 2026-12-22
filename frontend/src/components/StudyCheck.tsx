import { Character } from "./Character";
import { useApp } from "../state";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, haptic } from "../api";
import type { User } from "../types";

type Check = { token: string; goal: string; questions: { prompt: string; options: string[] }[] };
type Feedback = { index: number; explanation: string };
export type Completion = {
  user: User;
  xp_gained: number;
  quests?: { id: string; xp: number }[];
  replay?: boolean;
  next: { id: string; kind: string; title: string } | null;
  unlocked_achievements: { title: string }[];
};

export function StudyCheck({ id, kind, onDone, onLimit }: {
  id: string;
  kind: "stories" | "lessons";
  onDone: (result: Completion) => void;
  onLimit?: () => void;
}) {
  const navigate = useNavigate();
  const { user } = useApp();
  const [check, setCheck] = useState<Check>();
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [feedback, setFeedback] = useState<Feedback[]>([]);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const [busy, setBusy] = useState(false);
  const submission = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    setCheck(undefined);
    setBusy(false);
    setAnswers({});
    setFeedback([]);
    api<Check>(`/api/study/${id}/check`, { method: "POST", signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setCheck(data); })
      .catch(() => { if (!controller.signal.aborted) setError("Проверка не загрузилась"); });
    return () => {
      controller.abort();
      submission.current?.abort();
      submission.current = null;
    };
  }, [id, retry]);

  async function submit() {
    if (!check || busy || submission.current) return;
    const controller = new AbortController();
    submission.current = controller;
    setBusy(true);
    setError("");
    try {
      const result = await api<Completion>(`/api/${kind}/${id}/complete`, {
        method: "POST", signal: controller.signal,
        body: JSON.stringify({ token: check.token, answers: check.questions.map((_, i) => answers[i]) }),
      });
      if (!controller.signal.aborted) onDone(result);
    } catch (reason) {
      if (controller.signal.aborted) return;
      if (reason instanceof ApiError) {
        const errors = (reason.detail as { errors?: Feedback[] })?.errors;
        if (reason.status === 429 && onLimit && (reason.detail as {code?: string})?.code === "limit") return onLimit();
        if (reason.status === 409) setCheck(undefined);
        if (errors) {
          setFeedback(errors);
          const remaining = { ...answers };
          errors.forEach(item => delete remaining[item.index]);
          setAnswers(remaining);
          haptic("error");
          window.scrollTo(0, 0);
        }
      }
      setError(reason instanceof ApiError ? reason.message : "Нет связи. Ответы сохранены на экране.");
    } finally {
      if (submission.current === controller) {
        submission.current = null;
        setBusy(false);
      }
    }
  }

  return (
    <main className="min-h-dvh px-4 py-8">
      <button type="button" className="text-sm" onClick={() => navigate("/")}>← На карту</button>
      <div className="lesson-coach">
        <Character studio outfits={user?.outfits} mascot={user?.mascot || "parrot"} className="lesson-actor"
          pose={feedback.length || busy ? "think" : Object.keys(answers).length ? "listen" : "wave"} />
        <div>
          <h1 className="screen-title">Проверка понимания</h1>
          <p className="mt-2">{check?.goal || (!error && "Загружаем…")}</p>
        </div>
      </div>
      {check?.questions.map((q, i) => (
        <fieldset key={i} className="glass-card" disabled={busy}>
          <legend className="font-bold">{q.prompt}</legend>
          {q.options.map((option, j) => (
            <button type="button" key={j} aria-pressed={answers[i] === j}
              className={`choice-btn mt-2 w-full p-3 ${answers[i] === j ? "choice-on" : ""}`}
              onClick={() => { setAnswers({ ...answers, [i]: j }); haptic("select"); }}>
              {option}
            </button>
          ))}
          {feedback.filter(item => item.index === i).map(item =>
            <p key={i} className="mt-3 text-gold2">{item.explanation}</p>)}
        </fieldset>
      ))}
      {error && <p className="my-3" role="alert">{error}</p>}
      {check ? <button className="nw-go mt-4" disabled={busy || check.questions.some((_, i) => answers[i] == null)}
        onClick={() => void submit()}>{busy ? "Проверяем…" : "Проверить"}</button>
        : error && <button className="nw-go" onClick={() => setRetry(value => value + 1)}>Ещё раз</button>}
    </main>
  );
}
