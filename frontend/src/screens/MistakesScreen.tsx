import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ArrowLeft } from "../components/icons";
import "./review.css";

interface Mistake { phrase: string; translation: string; misses: number }

export function MistakesScreen() {
  const [items, setItems] = useState<Mistake[]>();
  const [at, setAt] = useState(0);
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [error, setError] = useState("");
  const request = useRef<AbortController>();

  useEffect(() => {
    const controller = new AbortController();
    request.current = controller;
    setError("");
    api<{ items: Mistake[] }>("/api/mistakes", {signal: controller.signal})
      .then(data => { if (!controller.signal.aborted) setItems(data.items); })
      .catch(() => { if (!controller.signal.aborted) setError("Не удалось загрузить ошибки."); });
    return () => controller.abort();
  }, [attempt]);

  const card = items?.[at];
  async function grade(ok: boolean) {
    if (!card || busy) return;
    const signal = request.current?.signal;
    setBusy(true);
    setError("");
    try {
      await api("/api/mistakes/grade", { method:"POST", signal, body:JSON.stringify({ phrase:card.phrase, ok }) });
      if (signal?.aborted) return;
      setShow(false);
      setAt(value => value + 1);
      window.scrollTo(0, 0);
    } catch {
      if (!signal?.aborted) setError("Нет подтверждения. Проверь связь и повтори выбор.");
    } finally { if (!signal?.aborted) setBusy(false); }
  }

  return <main className="journey-daily recall review-page miss-screen">
    <div className="journey-header">
      <Link to="/profile" className="journey-round" aria-label="В профиль"><ArrowLeft size={20}/></Link>
      <h1>Мои ошибки</h1>
    </div>
    {!items ? error ? <section role="alert" className="glass-card review-empty">
      <p>{error}</p><button className="nw-go" onClick={() => setAttempt(n => n+1)}>Загрузить ещё раз</button>
    </section> : <p role="status">Загружаю фразы…</p>
    : !card ? <section className="glass-card review-empty">
      <h2>{items.length ? "Все фразы повторены" : "Нет ошибок для повтора"}</h2>
      <p>{items.length ? "Фразы, которые ещё нужно закрепить, останутся в этом разделе." : "Здесь появятся фразы из уроков, которые стоит повторить."}</p>
      <Link className="nw-go" to="/daily">Практика дня</Link>
      <Link className="review-link" to="/">На карту</Link>
    </section> : <>
      <div className="review-progress">
        <progress value={at+1} max={items.length} aria-label="Фраза"/>
        <b>{at+1} / {items.length}</b>
      </div>
      <section className="glass-card review-face" key={at}>
        <div className="review-content" aria-live="polite">
          <h2 className="review-term">{card.phrase}</h2>
          {show && <div className="review-answer">{card.translation || "Перевод для этой фразы не сохранён."}</div>}
        </div>
        {error && <div className="review-error" role="alert">{error}</div>}
        {!show && card.translation ?
          <button className="nw-go" onClick={() => setShow(true)}>Показать перевод</button>
          : <>
            <p>{card.translation ? "Удалось вспомнить?" : "Помнишь значение этой фразы?"}</p>
            <div className="review-pair" aria-busy={busy}>
              <button className="review-later" disabled={busy} onClick={() => void grade(false)}>Пока нет</button>
              <button className="nw-go" disabled={busy} onClick={() => void grade(true)}>Помню</button>
            </div>
          </>}
      </section>
    </>}
  </main>;
}
