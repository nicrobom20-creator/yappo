import { PacePicker, type PaceProps } from "./CoursePace";
import { Check, Microphone, SpeakerHigh, X } from "./icons";
import { useMinimal } from "../lib/presentation";
import { isMuted } from "../lib/sound";
import { useLessonVoice } from "../lib/lessonVoice";
import { useEffect, useMemo, useRef, useState } from "react";
import { useApp } from "../state";
import { api } from "../api";
import { coachTip, paintWords } from "../lib/speakPaint";
import { chime, clock, phraseHit, speakAloud, startCapture, stopSpeech, type Capture } from "../lib/speech";
import { useGesture } from "./LessonStage";
import { Character } from "./Character";
import { CityAir } from "./CityAir";
import { MicButton } from "./World";
import "./lessonPractice.css";

type Phase = "ready" | "opening" | "recording" | "processing" | "miss" | "passed";

export function SpeakGate({
  phrase,
  city = "london",
  lang,
  onPass,
  onMiss,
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
  onMiss?: () => void;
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
  const [phase, setPhase] = useState<Phase>("ready");
  const [level, setLevel] = useState<number>();
  const recording = phase === "recording";
  const capturing = recording || phase === "opening" || phase === "processing";
  const locked = capturing || phase === "passed";
  const [heard, setHeard] = useState("");
  const [note, setNote] = useState("");
  const playback = useRef(0);
  const liveCapture = useRef<Capture | null>(null);

  useEffect(() => {
    onListening?.(recording);
    return () => onListening?.(false);
  }, [recording, onListening]);

  useEffect(() => {
    setHeard("");
    setLevel(undefined);
    setPhase("ready");
    setNote("");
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
      transcript ? `Распознано «${transcript}»` : "");
  }

  async function go() {
    if (!user?.consent_voice) {
      playback.current++;
      stopSpeech();
      setNote("Для записи разрешите обработку голоса в настройках.");
      return;
    }
    if (liveCapture.current || locked) {
      if (recording) liveCapture.current?.stop();
      return;
    }
    const id = ++playback.current;
    stopSpeech();
    setLevel(undefined);
    setHeard("");
    setPhase("opening");
    setNote("Включаю микрофон…");
    try {
      const capture = startCapture(lang, (ms, amplitude) => {
        if (id !== playback.current) return;
        setLevel(amplitude);
        setPhase("recording");
        setNote(`Запись · ${clock(ms)}`);
      }, () => {
        if (id !== playback.current) return;
        setPhase("processing");
        setNote("Распознаю речь…");
      });
      liveCapture.current = capture;
      const text = (await capture.result).trim();
      if (id !== playback.current) return;
      liveCapture.current = null;
      setHeard(text);
      if (text && phraseHit(text, phrase)) {
        setPhase("passed");
        setNote("Фраза распознана");
        onPass(text);
        return;
      }
      setPhase("miss");
      setNote(text ? `Распознано «${text}»` : "Не удалось расслышать. Попробуйте ещё раз.");
      if (text) {
        chime("bad");
        onMiss?.();
        void api("/api/mistakes", {
          method: "POST",
          body: JSON.stringify({ phrase, translation, ok: false }),
        }).catch(() => undefined);
      }
    } catch (error) {
      if (id !== playback.current) return;
      liveCapture.current = null;
      if (error instanceof Error && error.message === "abort") {
        setPhase("ready");
        setNote("Запись отменена. Можно попробовать ещё раз.");
        return;
      }
      setPhase("miss");
      setNote(error instanceof Error ? error.message : "Микрофон не ответил. Попробуй ещё раз.");
    }
  }

  const cancel = capturing && (
    <button type="button" className={variant === "stage" ? "speak-later" : "mt-2 text-sm text-gold2 underline"} onClick={() => {
      playback.current++;
      liveCapture.current?.cancel();
      liveCapture.current = null;
      setPhase("ready");
      setNote("Запись отменена.");
    }}>{phase === "processing" ? "Отменить распознавание" : "Отменить запись"}</button>
  );

  const marks = useMemo(() => paintWords(phrase, heard), [phrase, heard]);
  const correction = !!heard && phase === "miss";
  const gesture = useGesture(variant === "dock" ? "idle"
    : capturing ? "listen" : correction ? "sad" : phase === "passed" ? "celebrate" : "point");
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
      <main className="speak-stage practice-voice" data-phase={phase}>
        {!minimal && <div className="speak-bg" aria-hidden="true">
          <img className="h-full w-full object-cover" src={city === "london" ? "/journey/street.webp" : `/art/${city}-720.webp`} alt="" />
          <CityAir />
        </div>}
        <div className="speak-shade" />
        <header className="speak-top">
          <button type="button" className="journey-round" onClick={onClose} aria-label="Закрыть"><X size={20}/></button>
          <div className="speak-meter" role="progressbar" aria-label="Шаг урока"
            aria-valuenow={stepIndex + 1} aria-valuemax={stepCount}>
            {Array.from({ length: Math.max(stepCount, 1) }).map((_, index) => (
              <i key={index} className={index <= stepIndex ? "is-on" : ""} />
            ))}
          </div>
          {difficulty && <PacePicker {...difficulty}/>}
          <span className="nw-pill">★ +{xp}</span>
        </header>
        {!minimal && <p className="speak-kicker">{kicker}</p>}
        <h1 className="speak-title">{minimal ? "Повторите вслух" : title}</h1>
        <Character studio={!minimal} outfits={user?.outfits} className="speak-parrot aspect-square" talking={talking} mascot={user?.mascot || "parrot"} pose={gesture} />
        <section className="speak-task">
          {!minimal && <p className="speak-task-row">Повторите вслух</p>}
          <button type="button" className="speak-words" lang={lang} disabled={locked}
            aria-label={`Послушать фразу «${phrase}»`} onClick={() => void listenTo()}>
            {marks.map((mark, index) => (
              <span key={`${mark.word}-${index}`} className={`is-${mark.state}`}>{mark.word}</span>
            ))}
          </button>
          {translation && <p className="say-meaning">{translation}</p>}
          {help}
        </section>

        <footer className="practice-controls">
          <div className="speak-foot" role="status" aria-live={recording ? "off" : "polite"}>
            {recording && level != null && <div className="speak-wave" aria-hidden>
              {Array.from({ length: 14 }, (_, i) => <i key={i} style={{ transform: `scaleY(${.18 + level * (.82 - Math.abs(i-6.5) * .095)})` }} />)}
            </div>}
            {note}
          </div>
          <div className="speak-mic-row">
            <button type="button" className="speak-side" disabled={locked} onClick={() => void listenTo()}>
              <span><SpeakerHigh size={21} /></span>Послушать
            </button>
            <button type="button" className={`speak-mic ${recording ? "is-live" : ""}`} onClick={() => void go()}
              disabled={locked && !recording} aria-label={recording ? "Остановить запись" : undefined}>
              {recording ? <><span aria-hidden/>Стоп</> : phase === "passed" ? <><Check size={23}/>Готово</>
                : locked ? "Подождите…" : <><Microphone size={23} weight="fill" />Говорить</>}
            </button>
            <button type="button" className="speak-side" disabled={locked} onClick={() => void listenTo(phrase,.75)}>
              <span>0,75×</span>Медленно
            </button>
          </div>
          {cancel || <button type="button" className="speak-later" disabled={locked} onClick={onDefer}>Повторить позже</button>}
        </footer>
      </main>
    );
  }

  return (
    <div className="mb-2 flex flex-col items-center">
      <div className="mb-2 flex gap-3">
        <button type="button" className="text-xs text-gold2" disabled={locked} onClick={() => void listenTo()}>▶ ещё раз</button>
        <button type="button" className="text-xs text-gold2" disabled={locked} onClick={() => void listenTo(phrase,.75)}>медленно</button>
      </div>
      <MicButton disabled={locked && !recording} live={recording} level={level} onClick={() => void go()} />
      <div role="status" className="mt-2 max-w-xs text-center text-xs text-cream/80">{note || "Скажите фразу целиком"}</div>
      {help}
      {cancel}
      {!locked && (
        <button type="button" className="mt-3 text-xs text-gold2 underline" onClick={onDefer}>
          Повторить позже
        </button>
      )}
    </div>
  );
}
