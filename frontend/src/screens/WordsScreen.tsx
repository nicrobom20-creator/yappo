import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { ArrowLeft, SpeakerHigh } from "../components/icons";
import { Character } from "../components/Character";
import { useApp } from "../state";
import { speakAloud, stopSpeech } from "../lib/speech";
import { useMinimal } from "../lib/presentation";
import "./review.css";

const grades = { again: "Снова", hard: "Трудно", good: "Знаю", easy: "Легко" };
type Grade = keyof typeof grades;
interface Card {
  id: number;
  front: string;
  back: string;
  version: number; box: number;
  language?: string;
  intervals: Record<Grade, number>;
}

export function WordsScreen() {
  const { user } = useApp();
  const minimal = useMinimal();
  const [message, setMessage] = useState("");
  const navigate = useNavigate();
  const [cards, setCards] = useState<Card[]>();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const request = useRef<AbortController>();
  const [voice, setVoice] = useState<"idle" | "loading" | "speaking">("idle");
  const playback = useRef(0);
  const card = cards?.[0];

  useEffect(() => {
    const controller = new AbortController();
    request.current = controller;
    setFailed(false);
    setCards(undefined);
    setMessage("");
    api<{words:Card[]}>("/api/words", {signal:controller.signal}).then(({words}) => {
      if (controller.signal.aborted) return;
      setCards(words);
      setTotal(words.length);
      setOpen(false);
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => { controller.abort(); playback.current++; stopSpeech(); };
  }, [page]);

  async function grade(choice: Grade) {
    if (!card || busy) return;
    playback.current++;
    stopSpeech();
    setVoice("idle");
    setMessage("");
    setBusy(true);
    const signal = request.current?.signal;
    try {
      const updated = await api<Card>(`/api/words/${card.id}/grade`, {
        method:"POST", signal,
        body: JSON.stringify({ grade:choice, version:card.version })
      });
      if (signal?.aborted) return;
      window.scrollTo(0,0);
      if (updated.version !== card.version + 1 || (choice === "again") !== (updated.box === 1)) {
        setPage(n => n+1);
      } else {
        const rest = cards!.slice(1);
        setCards(choice === "again" ? [...rest,updated] : rest);
        if (!rest.length && choice !== "again" && total === 20) setPage(n => n+1);
      }
      setOpen(false);
    } catch {
      if (!signal?.aborted) setMessage("Оценка не подтверждена. Повтори выбор.");
    } finally { if (!signal?.aborted) setBusy(false); }
  }

  if (!user) return null;
  const language = card?.language || user.language;
  async function listen() {
    if (!card || busy) return;
    setMessage("");
    const token = ++playback.current;
    if (voice !== "idle") {
      stopSpeech();
      setVoice("idle");
      return;
    }
    setVoice("loading");
    const result = await speakAloud(card.front, language, 1, () => {
      if (token === playback.current) setVoice("speaking");
    }, "call");
    if (token !== playback.current) return;
    setVoice("idle");
    if (result === "unavailable") setMessage("Озвучка недоступна. Можно продолжить без звука.");
  }

  return <main className="journey-daily recall review-page">
    <div className="journey-header">
      <button className="journey-round" aria-label="В профиль" onClick={() => navigate("/profile")}><ArrowLeft size={20}/></button>
      <h1>Мои слова</h1>
    </div>
    {cards && card && <div className="review-progress">
      <small>{language?.toUpperCase()}</small>
      <progress value={total - cards.length + 1} max={total} aria-label="Слово"/>
      <b>{total - cards.length + 1} / {total}</b>
    </div>}
    {!minimal && <div className="recall-guide">
      <Character studio outfits={user.outfits} mascot={user.mascot || "parrot"} className="h-36 w-36"
        talking={voice === "speaking"} pose={!cards?.length ? "celebrate" : open ? "point" : "think"} />
    </div>}
    {failed ? <button className="nw-go" onClick={() => setPage(n=>n+1)}>Загрузить ещё раз</button>
     : !cards ? <p role="status">Загружаю слова…</p>
     : !card ? <section className="glass-card review-empty">
       <h2>{total ? "На сегодня всё!" : "На сегодня нет повторений"}</h2>
       <p>Яппо предложит слова, когда придёт время их вспомнить.</p>
       <button className="nw-go" onClick={() => navigate("/daily")}>Практика дня</button>
       <button className="review-link" onClick={() => navigate("/")}>На карту</button>
     </section> : <section className="glass-card review-face" key={card.id}>
       <div className="review-content" aria-live="polite">
         <button className="recall-phrase review-term" aria-busy={voice !== "idle"}
           aria-label={`${voice === "idle" ? "Послушать" : "Остановить"} · ${card.front}`} disabled={busy} onClick={() => void listen()}>
           <SpeakerHigh size={24}/><span lang={language}>{card.front}</span>
         </button>
         {open && <div className="review-answer">{card.back}</div>}
       </div>
       {message && <div className="review-error" role="status">{message}</div>}
       {open ? <>
         <p>Как легко удалось вспомнить?</p>
         <div className="recall-grades" aria-busy={busy}>{(Object.keys(grades) as Grade[]).map(key =>
           <button key={key} disabled={busy} onClick={() => void grade(key)}>
             {grades[key]}<span>{card.intervals[key] === 0 ? "в конце" : card.intervals[key] === 1 ? "завтра" : `через ${card.intervals[key]} дн.`}</span>
           </button>)}</div>
       </> : <>
         <p>Вспомни перевод и проверь себя.</p>
         <button className="nw-go" onClick={() => setOpen(true)}>Показать перевод</button>
       </>}
     </section>}
  </main>;
}
