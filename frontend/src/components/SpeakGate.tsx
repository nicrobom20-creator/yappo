import { PacePicker, type PaceProps } from "./CoursePace";
import { Microphone, SpeakerHigh } from "./icons";
import { useMinimal } from "../lib/presentation";
import { isMuted } from "../lib/sound";
import { useLessonVoice } from "../lib/lessonVoice";
import { useEffect, useRef, useState } from "react";
import { useApp } from "../state";
import { api } from "../api";
import { coachTip, paintWords } from "../lib/speakPaint";
import { clock, phraseHit, speakAloud, startCapture, stopSpeech, type Capture } from "../lib/speech";
import { Character } from "./Character";
import { MicButton } from "./World";

export function SpeakGate({
  phrase,
  city = "london",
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
  difficulty,
  onListening,
}: {
  phrase: string;
  city?: string;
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
  difficulty?: PaceProps;
  onListening?: (listening: boolean) => void;
}) {
  const minimal = useMinimal();
  const { user } = useApp();
  const talking = useLessonVoice();
  const [phase, setPhase] = useState<"ready" | "listen" | "miss">("ready");
  const [level, setLevel] = useState<number>();
  const [recording, setRecording] = useState(false);
  const [heard, setHeard] = useState("");
  const [note, setNote] = useState("Послушай или нажми, чтобы говорить");
  const playback = useRef(0);
  const liveCapture = useRef<Capture | null>(null);

  useEffect(() => {
    onListening?.(phase === "listen" && recording);
    return () => onListening?.(false);
  }, [phase, recording, onListening]);

  useEffect(() => {
    setRecording(false);
    setHeard("");
    setLevel(undefined);
    setPhase("ready");
    setNote("Скажите фразу вслух");
    if (!isMuted()) void listenTo(phrase, 1, "");
    return () => {
      playback.current++;
      liveCapture.current?.cancel();
      liveCapture.current = null;
      stopSpeech();
    };
  }, [phrase, lang]);

  async function listenTo(text = phrase, rate = 1, transcript = heard) {
    if (liveCapture.current) return;
    const id = ++playback.current;
    setNote("Загружаю озвучку…");
    const result = await speakAloud(text,lang,rate,() => {
      if (id === playback.current) setNote("Слушайте образец");
    }, variant === "stage" ? "exercise" : "lesson");
    if (id !== playback.current) return;
    setNote(result === "unavailable" ? "Звук недоступен. Попробуйте ещё раз или прочитайте фразу." :
      transcript ? `Распознано «${transcript}»` : "Скажите фразу целиком");
  }

  async function go() {
    if (!user?.consent_voice) {
      setNote("Чтобы говорить, разреши обработку голоса в настройках.");
      return;
    }
    if (phase === "listen" && liveCapture.current) {
      liveCapture.current.stop();
      return;
    }
    playback.current++;
    stopSpeech();
    setLevel(undefined);
    setHeard("");
    setRecording(false);
    setPhase("listen");
    setNote("Включаю микрофон…");
    const capture = startCapture(lang, (ms, amplitude) => {
      setLevel(amplitude);
      setRecording(true);
      setNote(`Запись ${clock(ms)} · Нажми, чтобы закончить`);
    }, () => {
      setRecording(false);
      setNote("Распознаю речь…");
    });
    liveCapture.current = capture;
    try {
      const text = await capture.result;
      if (liveCapture.current !== capture) return;
      liveCapture.current = null;
      setRecording(false);
      setHeard(text);
      if (text && phraseHit(text, phrase)) {
        setNote("Есть. Идём дальше.");
        onPass(text);
        return;
      }
      setPhase("miss");
      setNote(text ? `Распознано «${text}»` : "Не удалось расслышать. Попробуйте ещё раз.");
      if (text) void api("/api/mistakes", {
        method: "POST",
        body: JSON.stringify({ phrase, translation, ok: false }),
      }).catch(() => undefined);
    } catch (error) {
      if (liveCapture.current !== capture) return;
      liveCapture.current = null;
      setRecording(false);
      if (error instanceof Error && error.message === "abort") {
        setPhase("ready");
        setNote("Запись отменена. Можно попробовать ещё раз.");
        return;
      }
      setPhase("miss");
      setNote(error instanceof Error ? error.message : "Микрофон не ответил. Попробуй ещё раз.");
    }
  }

  const cancel = phase === "listen" && (
    <button type="button" className="mt-2 text-sm text-gold2 underline" onClick={() => {
      liveCapture.current?.cancel();
      liveCapture.current = null;
      setRecording(false);
      setPhase("ready");
      setNote("Запись отменена.");
    }}>Отменить запись</button>
  );

  const marks = paintWords(phrase,heard);
  const correction = !!heard && phase === "miss";
  const weak = correction && marks.find(mark => mark.state !== "good" && mark.key);
  const help = correction && <div className="say-help">
    <p>{coachTip(phrase, heard, marks)}</p>
    {weak && <button type="button" className="say-word"
      aria-label={`Послушать отдельно «${weak.key}»`} onClick={() => void listenTo(weak.key,.82)}>
      <SpeakerHigh size={19} weight="fill" /><span lang={lang}>{weak.key}</span>
    </button>}
  </div>;

  if (variant === "stage") {
    return (
      <div className="speak-stage">
        {!minimal && <img className="speak-bg" src={`/art/${city}-720.webp`} alt="" />}
        <div className="speak-shade" />
        <header className="speak-top">
          <button type="button" className="nw-icon" onClick={onClose} aria-label="Закрыть">×</button>
          <div className="speak-meter" aria-hidden>
            {Array.from({ length: Math.max(stepCount, 1) }).map((_, index) => (
              <i key={index} className={index <= stepIndex ? "is-on" : ""} />
            ))}
          </div>
          {phase !== "listen" && difficulty && <PacePicker {...difficulty}/>}
          <span className="nw-pill">★ +{xp}</span>
        </header>
        {!minimal && <p className="speak-kicker">{kicker}</p>}
        <h1 className="speak-title">{minimal ? "Повторите вслух" : title}</h1>
        <Character studio={!minimal} outfits={user?.outfits} className="speak-parrot aspect-square" talking={talking} mascot={user?.mascot || "parrot"} pose={phase === "listen" ? "listen" : phase === "miss" ? "think" : "point"} />
        <section className="speak-task">
          {!minimal && <p className="speak-task-row">Повторите вслух</p>}
          <button type="button" className="speak-words" lang={lang} disabled={phase === "listen"}
            aria-label={`Послушать фразу «${phrase}»`} onClick={() => void listenTo()}>
            {marks.map((mark, index) => (
              <span key={`${mark.word}-${index}`} className={`is-${mark.state}`}>{mark.word}</span>
            ))}
          </button>
          {translation && <p className="say-meaning">{translation}</p>}
          {help}
        </section>

        <div className="speak-wave" aria-hidden>
          {Array.from({ length: 32 }).map((_, index) => <i key={index} style={{ height: recording && level != null ? 4 + level * (43 - Math.abs(index - 15.5) * 2.4) : 4 }} />)}
        </div>
        <div className="speak-mic-row">
          <button type="button" className="speak-side" disabled={phase === "listen"} onClick={() => void listenTo()}>
            <span><SpeakerHigh size={20} /></span>Послушать
          </button>
          <button type="button" className={`speak-mic ${phase === "listen" && recording ? "is-live" : ""}`} onClick={() => void go()} disabled={phase === "listen" && !recording} aria-label={phase === "listen" && recording ? "Остановить запись" : "Говорить"}>
            {recording ? <span style={{ borderRadius: 4, height: 18 }} /> : <Microphone size={34} weight="fill" />}
          </button>
          <button type="button" className="speak-side" disabled={phase === "listen"} onClick={() => void listenTo(phrase,.75)}>
            <span>0,75×</span>Медленно
          </button>
        </div>
        <p className="speak-foot" role="status">
          {note}
        </p>
        {cancel}
        {phase !== "listen" && (
          <button type="button" className="speak-later" onClick={onDefer}>Повторить позже</button>
        )}
      </div>
    );
  }

  return (
    <div className="mb-2 flex flex-col items-center">
      <div className="mb-2 flex gap-3">
        <button type="button" className="text-xs text-gold2" disabled={phase === "listen"} onClick={() => void listenTo()}>▶ ещё раз</button>
        <button type="button" className="text-xs text-gold2" disabled={phase === "listen"} onClick={() => void listenTo(phrase,.75)}>медленно</button>
      </div>
      <MicButton disabled={phase === "listen" && !recording} live={phase === "listen" && recording} level={level} onClick={() => void go()} />
      <div role="status" className="mt-2 max-w-xs text-center text-xs text-cream/80">{note}</div>
      {help}
      {cancel}
      {phase !== "listen" && (
        <button type="button" className="mt-3 text-xs text-gold2 underline" onClick={onDefer}>
          Повторить позже
        </button>
      )}
    </div>
  );
}
