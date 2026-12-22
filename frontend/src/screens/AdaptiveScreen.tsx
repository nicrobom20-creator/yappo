import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, haptic } from "../api";
import { speakAloud, stopSpeech } from "../lib/speech";
import type { CefrCertificate } from "../types";
import { Character } from "../components/Character";
import { useApp } from "../state";

type Task = { level?:string; skill?:string; id: string; type: string; prompt: string; choices: string[]; audio?: string };
type Pack = { id: string; steps: Task[]; total: number; cefr: string };
type Check = { correct: boolean; explanation: string; phrase: string; badge: string; finished: boolean };
type Archive = { items: CefrCertificate[]; eligible: string[] };
const labels: Record<string, string> = {
  build: "Собери фразу", fix: "Выбери фразу без ошибки", cloze: "Заполни пропуск",
  listen: "Что ты слышишь?", blitz: "Найди перевод", dialogue: "Выбери подходящую реплику",
};

export default function AdaptiveScreen() {
  const { user } = useApp();
  const [pack, setPack] = useState<Pack>();
  const [archive, setArchive] = useState<Archive>();
  const [indices, setIndices] = useState<number[]>([]);
  const [index, setIndex] = useState(0);
  const [result, setResult] = useState<Check>();
  const [hinted,setHinted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const focus = useRef<HTMLHeadingElement>(null);
  const step = pack?.steps[index];
  useEffect(() => {
    const controller = new AbortController();
    api<Archive>("/api/certificates", {signal: controller.signal}).then(setArchive).catch(() => {
      if (!controller.signal.aborted) setError("Не удалось открыть список грамот");
    });
    return () => { controller.abort(); stopSpeech(); };
  }, [pack]);
  useEffect(() => { focus.current?.focus(); }, [index, pack]);
  const run = async (action: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setError("");
    try { await action(); }
    catch (e) { setError(e instanceof Error ? e.message : "Проверь соединение"); }
    finally { setBusy(false); }
  };
  const begin = () => run(async () => {
    const next = await api<Pack>("/api/lesson/next", {method:"POST", body:"{}"});
    setIndex(0);
    setPack(next);
  });
  const grade = (answer: string | string[]) => run(async () => {
    if (!pack || !step) return;
    stopSpeech();
    const response = await api<Check>("/api/lesson/answer", {method:"POST",
      body:JSON.stringify({lesson_id:pack.id, step_id:step.id, answer, hinted})});
    setResult(response);
    haptic(response.correct ? "success" : "light");
  });
  function advance() {
    stopSpeech();
    setResult(undefined);
    setIndices([]);
    setHinted(false);
    if (result?.finished) setPack(undefined);
    else setIndex(index+1);
  }
  const issue = (level: string) => run(async () => {
    const paper = await api<CefrCertificate>("/api/certificates/issue", {method:"POST", body:JSON.stringify({level})});
    setArchive(old => old && ({...old, items:[paper,...old.items], eligible:old.eligible.filter(l => l !== level)}));
  });
  return <main className="journey-daily">
    <Link to="/profile">← Профиль</Link>
    <div className="my-4 flex items-center justify-between">
      <h1 className="text-xl font-bold" ref={focus} tabIndex={-1}>Английский · {pack?.cefr || "практика"}</h1>
      <Character studio className="h-20 w-20 shrink-0" mascot={user?.mascot || "parrot"} outfits={user?.outfits}
        pose={result?.correct ? "celebrate" : "wave"} />
    </div>
    <section className="glass-card grid gap-3">
      {error && <p role="alert">{error}</p>}
      {step && pack ? <>
        <p className="fine">{pack.total-pack.steps.length+index+1} / {pack.total} · {step.level && step.level+" · "}{labels[step.type] || "Выбери перевод"}</p>
        {step.audio && <button className="nw-ghost" onClick={() => void speakAloud(step.audio!, "en")}>▶ Послушать</button>}
        {step.audio ? <details key={step.id} onToggle={e=>{ if(e.currentTarget.open) setHinted(true); }}><summary>Подсказка на русском</summary>{step.prompt}</details>
          : <h2 className="text-xl font-semibold">{step.prompt}</h2>}
        {result ? <div role="status" className="grid gap-3">
          <b className="text-gold2">{result.correct ? "Верно" : "Разберём фразу"} · {result.badge}</b>
          <button className="nw-ghost" lang="en" onClick={() => void speakAloud(result.phrase,"en")}>▶ {result.phrase}</button>
          <p>{result.explanation}</p>
          <button className="nw-go" onClick={advance}>{result.finished ? "Завершить практику" : "Дальше"}</button>
        </div> : step.type === "build" ? <>
          <p className="min-h-12" lang="en">{indices.map(i => step.choices[i]).join(" ")}</p>
          <div className="flex flex-wrap gap-2">
            {step.choices.map((word,i) => <button key={i} className="tile-token p-3" lang="en"
              disabled={busy || indices.includes(i)} onClick={() => setIndices(prev => [...prev,i])}>{word}</button>)}
          </div>
          <button disabled={busy || !indices.length} onClick={() => setIndices(indices.slice(0,-1))}>Убрать слово</button>
          <button className="nw-go" disabled={busy || indices.length !== step.choices.length}
            onClick={() => void grade(indices.map(i => step.choices[i]))}>Проверить</button>
        </> : step.choices.map((choice,i) => <button key={i} className="choice-btn p-3 text-left" disabled={busy}
          onClick={() => void grade(choice)}>{choice}</button>)}
      </> : <>
        <h2 className="text-xl font-bold">По твоему уровню</h2>
        <p>Потренируй фразы, грамматику и аудирование. Сохраняем каждый ответ. Практика не расходует лимит уроков.</p>
        <button className="nw-go" disabled={busy} onClick={() => void begin()}>Перейти к заданиям</button>
        <h2 className="text-lg font-bold">Грамоты Yappo</h2>
        <p className="fine">Показывают прогресс внутри курса. По ссылке видны подпись, уровень и дата выдачи.</p>
        {archive?.items.map(c => <Link className="nw-ghost" key={c.code} to={c.verify_path}>Открыть грамоту · {c.level}</Link>)}
        {archive?.eligible.map(level => <button className="nw-ghost" key={level} disabled={busy}
          onClick={() => void issue(level)}>Получить грамоту · {level}</button>)}
      </>}
    </section>
  </main>;
}
