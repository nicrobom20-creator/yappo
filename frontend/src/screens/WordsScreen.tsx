import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { ArrowLeft, SpeakerHigh } from "../components/icons";
import { Character } from "../components/Character";
import { useApp } from "../state";
import { speakAloud, stopSpeech } from "../lib/speech";
import { useLessonVoice } from "../lib/lessonVoice";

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
  const { user, notify } = useApp();
  const navigate = useNavigate();
  const [cards, setCards] = useState<Card[]>();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const request = useRef<AbortController>();
  const talking = useLessonVoice();
  const card = cards?.[0];

  useEffect(() => {
    const controller = new AbortController();
    request.current = controller;
    setFailed(false);
    api<{words:Card[]}>("/api/words", {signal:controller.signal}).then(({words}) => {
      if (controller.signal.aborted) return;
      setCards(words);
      setTotal(words.length);
      setOpen(false);
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => { controller.abort(); stopSpeech(); };
  }, [page]);

  async function grade(choice: Grade) {
    if (!card || busy) return;
    stopSpeech();
    setBusy(true);
    try {
      const updated = await api<Card>(`/api/words/${card.id}/grade`, {
        method:"POST", signal:request.current?.signal,
        body: JSON.stringify({ grade:choice, version:card.version })
      });
      if (updated.version !== card.version + 1 || (choice === "again") !== (updated.box === 1)) {
        setPage(n => n+1);
      } else {
        const rest = cards!.slice(1);
        setCards(choice === "again" ? [...rest,updated] : rest);
        if (!rest.length && choice !== "again" && total === 20) setPage(n => n+1);
      }
      setOpen(false);
    } catch (error) {
      if (!request.current?.signal.aborted) notify((error as Error).message);
    } finally { setBusy(false); }
  }

  if (!user) return null;
  const language = card?.language || user.language;
  return <main className="journey-daily recall">
    <div className="journey-header">
      <button className="journey-round" aria-label="В профиль" onClick={() => navigate("/profile")}><ArrowLeft size={20}/></button>
      <h1>Мои слова</h1>
    </div>
    <div className="recall-guide">
      <Character studio outfits={user.outfits} mascot={user.mascot || "parrot"} className="h-36 w-36"
        talking={talking} pose={!cards?.length ? "celebrate" : open ? "point" : "think"} />
    </div>
    {failed ? <button className="nw-go" onClick={() => setPage(n=>n+1)}>Загрузить ещё раз</button>
     : !cards ? <p role="status">Загружаю слова…</p>
     : !card ? <section className="glass-card">
       <h2>{total ? "На сегодня всё!" : "На сегодня нет повторений"}</h2>
       <p>Яппо предложит слова, когда придёт время их вспомнить.</p>
       <button className="nw-go" onClick={() => navigate("/daily")}>Диалог дня</button>
       <button className="mt-4" onClick={() => navigate("/")}>На карту</button>
     </section> : <section className="glass-card" aria-live="polite">
       <small>Повторение · {language?.toUpperCase()} · {total - cards.length + 1} из {total}</small>
       <button className="recall-phrase" lang={language} onClick={() => void speakAloud(card.front,language,1,undefined,"call")}>
         <SpeakerHigh size={24}/>{card.front}
       </button>
       {open ? <>
         <h2>{card.back}</h2>
         <p>Как легко удалось вспомнить?</p>
         <div className="recall-grades">{(Object.keys(grades) as Grade[]).map(key =>
           <button key={key} disabled={busy} onClick={() => void grade(key)}>
             {grades[key]}<span>{card.intervals[key] === 0 ? "в конце" : card.intervals[key] === 1 ? "завтра" : `через ${card.intervals[key]} дн.`}</span>
           </button>)}</div>
       </> : <>
         <p>Вспомни перевод, затем проверь себя.</p>
         <button className="nw-go" onClick={() => setOpen(true)}>Показать перевод</button>
       </>}
     </section>}
  </main>;
}
