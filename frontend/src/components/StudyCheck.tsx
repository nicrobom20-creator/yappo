import { LessonStage, Options } from "./LessonStage";
import { useMinimal } from "../lib/presentation";
import { chime } from "../lib/speech";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, haptic } from "../api";
import type { User, CoursePace } from "../types";

type Check = { token: string; goal: string; questions: { prompt: string; options: string[] }[] };
type Feedback = { index: number; explanation: string };
export type Completion = {
  pace_change?: CoursePace;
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
  const minimal = useMinimal();
  const [cursor, setCursor] = useState(0);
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
    setCursor(0);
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
        // Only a graded response can flag an answer. Transport errors and
        // schema validation failures must leave the learner's choices intact.
        if (reason.status === 422 && Array.isArray(errors) && errors.length && errors.every(item =>
          Number.isInteger(item?.index) && !!check.questions[item.index] && typeof item.explanation === "string")) {
          setCursor(0);
          setFeedback(errors);
          const remaining = { ...answers };
          errors.forEach(item => delete remaining[item.index]);
          setAnswers(remaining);
          chime("bad");
          haptic("light");
          window.scrollTo(0, 0);
          return;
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

  if (!check) return <main className="grid min-h-dvh place-content-center gap-6 px-6 text-center">
    <p role={error ? "alert" : "status"}>{error || "Загружаем вопросы…"}</p>
    {error && <button className="nw-go" onClick={() => setRetry(value => value + 1)}>Ещё раз</button>}
    <button onClick={() => navigate("/")}>На карту</button>
  </main>;

  // Always submit in the original order, including correct answers kept during a retry.
  const indices = feedback.length ? feedback.map(item => item.index) : check.questions.map((_, i) => i);
  const index = indices[cursor];
  const question = check.questions[index];
  const last = cursor === indices.length - 1;
  const selected = answers[index];
  const direct = minimal && !feedback.length;
  return <LessonStage title={feedback.length ? "Ещё одна попытка" : "Проверка понимания"}
    index={cursor} count={indices.length}
    pose={busy ? "think" : selected != null ? "listen" : feedback.length ? "sad" : "idle"}
    speech={direct ? <strong>{question.prompt}</strong> : feedback[cursor]?.explanation || check.goal}
    actions={<>
      {error && <p className="learn-note" role="alert">{error}</p>}
      <div className="learn-buttons">
        {cursor > 0 && <button className="learn-repeat" disabled={busy} onClick={() => setCursor(cursor - 1)}>Назад</button>}
        <button className="nw-go" disabled={busy || selected == null}
          onClick={() => last ? void submit() : setCursor(cursor + 1)}>
          {busy ? "Проверяем…" : last ? "Проверить" : "Дальше"}
        </button>
      </div>
    </>}>
    <fieldset key={index} disabled={busy}>
      <legend className={direct ? "sr-only" : undefined}>{question.prompt}</legend>
      <Options options={question.options} selected={selected}
        pick={j => { setAnswers({ ...answers, [index]: j }); haptic("select"); }} />
    </fieldset>
  </LessonStage>;
}
