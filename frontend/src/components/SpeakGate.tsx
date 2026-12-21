import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { coachTip, paintWords } from "../lib/speakPaint";
import { clock, phraseHit, speakAloud, startCapture, stopSpeech, type Capture } from "../lib/speech";
import { MicButton } from "./World";

export function SpeakGate({
  phrase,
  lang,
  onPass,
  onDefer,
  variant = "dock",
  translation = "",
  title = "",
  kicker = "",
  xp = 0,
  stepIndex = 0,
  stepCount = 1,
  onClose,
}: {
  phrase: string;
  lang: string;
  onPass: (heard: string) => void;
  onDefer: () => void;
  variant?: "dock" | "stage";
  translation?: string;
  title?: string;
  kicker?: string;
  xp?: number;
  stepIndex?: number;
  stepCount?: number;
  onClose?: () => void;
}) {
  const [phase, setPhase] = useState<"hear" | "ready" | "listen" | "miss">("hear");
  const [heard, setHeard] = useState("");
  const [tries, setTries] = useState(0);
  const [note, setNote] = useState("Слушай фразу до конца");
  const liveCapture = useRef<Capture | null>(null);

  useEffect(() => {
    let live = true;
    setPhase("hear");
    setHeard("");
    setTries(0);
    setNote("Слушай фразу до конца");
    void speakAloud(phrase, lang).then(() => {
      if (!live) return;
      setPhase("ready");
      setNote("Теперь скажи её вслух");
    });
    return () => {
      live = false;
      liveCapture.current?.stop();
      liveCapture.current = null;
      stopSpeech();
    };
  }, [phrase, lang]);

  async function go() {
    if (phase === "hear") return;
    if (phase === "listen" && liveCapture.current) {
      liveCapture.current.stop();
      return;
    }
    setPhase("listen");
    setNote("Включаю микрофон…");
    const capture = startCapture(lang, (ms) => {
      setNote(`Говори. Запись ${clock(ms)}. Остановится сама, когда замолчишь.`);
    });
    liveCapture.current = capture;
    try {
      const text = await capture.result;
      liveCapture.current = null;
      setHeard(text);
      if (text && phraseHit(text, phrase)) {
        setNote("Есть. Идём дальше.");
        onPass(text);
        return;
      }
      const next = tries + 1;
      setTries(next);
      setPhase("miss");
      setNote(text ? `Слышу: «${text}». Ещё раз.` : "Не разобрал. Ещё раз.");
      void api("/api/mistakes", {
        method: "POST",
        body: JSON.stringify({ phrase, translation, ok: false }),
      }).catch(() => undefined);
    } catch (error) {
      liveCapture.current = null;
      if (error instanceof Error && error.message === "abort") return;
      setTries((value) => value + 1);
      setPhase("miss");
      setNote(error instanceof Error ? error.message : "Микрофон не ответил. Попробуй ещё раз.");
    }
  }

  if (variant === "stage") {
    const marks = paintWords(phrase, heard);
    const tip = coachTip(phrase, heard);
    return (
      <div className="speak-stage">
        <img className="speak-bg" src="/art/london-720.webp" alt="" />
        <div className="speak-shade" />
        <header className="speak-top">
          <button type="button" className="nw-icon" onClick={onClose} aria-label="Закрыть">×</button>
          <div className="speak-meter" aria-hidden>
            {Array.from({ length: Math.max(stepCount, 1) }).map((_, index) => (
              <i key={index} className={index <= stepIndex ? "is-on" : ""} />
            ))}
          </div>
          <span className="nw-pill">★ +{xp}</span>
        </header>
        <p className="speak-kicker">{kicker}</p>
        <h1 className="speak-title">{title}</h1>
        <img className="speak-parrot" src="/mascots/parrot-point.webp" alt="" />
        <div className="speak-ask">
          <div>
            <button type="button" className="speak-ask-en" onClick={() => void speakAloud(phrase, lang)}>{phrase}</button>
            {translation && <p>{translation}</p>}
          </div>
          <button type="button" className="speak-ask-play" aria-label="Послушать вопрос" onClick={() => void speakAloud(phrase, lang)}>♪</button>
        </div>
        <section className="speak-task">
          <div className="speak-task-row">
            <span>СКАЖИТЕ ВСЛУХ</span>
            {translation && <em>{translation}</em>}
          </div>
          <p className="speak-words">
            {marks.map((mark, index) => (
              <span key={`${mark.word}-${index}`} className={`is-${mark.state}`}>{mark.word}</span>
            ))}
          </p>
          <p className="speak-heard"><i />{heard ? `Слышу: «${heard}»` : note}</p>
        </section>
        <p className="speak-tip"><img src="/mascots/parrot-idle.webp" alt="" /><span>{tip}</span></p>
        <div className={`speak-wave ${phase === "listen" ? "is-live" : ""}`} aria-hidden>
          {Array.from({ length: 32 }).map((_, index) => <i key={index} style={{ animationDelay: `${(index % 8) * 0.08}s` }} />)}
        </div>
        <div className="speak-mic-row">
          <button type="button" className="speak-side" onClick={() => void speakAloud(phrase, lang)}>
            <span>♪</span>Послушать
          </button>
          <button type="button" className={`speak-mic ${phase === "listen" ? "is-live" : ""}`} onClick={() => void go()} aria-label="Говорить">
            <span />
          </button>
          <button type="button" className="speak-side" onClick={() => void speakAloud(phrase, lang, 0.72)}>
            <span>🐢</span>Медленно
          </button>
        </div>
        <p className="speak-foot">
          {phase === "listen" ? "Говорите — я слушаю и сама остановлюсь, когда вы замолчите" : note}
        </p>
        {tries >= 3 && (
          <button type="button" className="speak-later" onClick={onDefer}>Повторить позже</button>
        )}
      </div>
    );
  }

  return (
    <div className="mb-2 flex flex-col items-center">
      <div className="mb-2 flex gap-3">
        <button type="button" className="text-xs text-gold2" onClick={() => void speakAloud(phrase, lang)}>▶ ещё раз</button>
        <button type="button" className="text-xs text-gold2" onClick={() => void speakAloud(phrase, lang, 0.75)}>медленно</button>
      </div>
      <MicButton live={phase === "listen"} onClick={() => void go()} />
      <div className="mt-2 max-w-xs text-center text-xs text-cream/80">{note}</div>
      {heard && phase === "miss" && <div className="mt-1 max-w-xs text-center text-xs text-gold2">{heard}</div>}
      {tries >= 3 && (
        <button type="button" className="mt-3 text-xs text-gold2 underline" onClick={onDefer}>
          Повторить позже
        </button>
      )}
    </div>
  );
}
