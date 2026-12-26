import { useEffect, useRef, useState } from "react";
import { haptic } from "../api";
import { appearance, englishVoice, speaker, speechPace } from "../lib/presentation";
import { speakAloud, stopSpeech, testMicrophone, type Capture } from "../lib/speech";
import { Check, Microphone, SpeakerHigh } from "./icons";

export function StylePicker({ compact = false }: { compact?: boolean }) {
  const selected = appearance.useValue();
  return <fieldset className={`style-pick ${compact ? "short" : ""}`}>
    <legend>Стиль приложения</legend>
    <div>{(["world","minimal"] as const).map(value => {
      const world = value === "world";
      return <button type="button" aria-pressed={selected === value} key={value}
        onClick={() => { appearance.set(value); haptic("select"); }}>
        {!compact && <span className={world ? "mini-world" : "mini-focus"} aria-hidden>
          {world ? <img src="/mascots/parrot-point.webp?v=2" alt=""/> :
            <><i/><b>Hello!</b><i/><i/></>}
        </span>}
        <span>{world ? "Мир Yappo" : "Минимализм"}{value === selected && <Check size={16}/>}</span>
      </button>;
    })}</div>
    {!compact && <p>Меняется сразу на этом устройстве. Прогресс общий для обоих стилей.</p>}
  </fieldset>;
}

const samples: Record<string,string> = {
  en: "Good morning! What can I get you?", fr: "Bonjour ! Vous désirez ?",
  de: "Guten Morgen! Was möchten Sie?", zh: "早上好！你想喝什么？",
  it: "Buongiorno! Che cosa desidera?", es: "¡Buenos días! ¿Qué desea?",
};

export function VoicePicker({ language, allowTest }: { language: string; allowTest: boolean }) {
  const voice = englishVoice.useValue();
  const selected = speaker.useValue();
  const pace = speechPace.useValue();
  const [status,setStatus] = useState<"idle" | "loading" | "playing" | "failed">("idle");
  const [testing, setTesting] = useState(false);
  const request = useRef(0);
  function stop() {
    request.current++;
    stopSpeech();
    setStatus("idle");
  }
  useEffect(() => () => { request.current++; stopSpeech(); }, []);
  async function listen() {
    if (status === "loading" || status === "playing") return stop();
    const id = ++request.current;
    let played = false;
    setStatus("loading");
    await speakAloud(samples[language] || samples.en, language, 1, () => {
      if (id === request.current) { played = true; setStatus("playing"); }
    }, "preview");
    if (id === request.current) setStatus(played ? "idle" : "failed");
  }
  return <section className="voice-pick">
    <h2>Озвучка</h2>
    <div role="group" aria-label="Голос Яппо" className="speaker-choice">
      {(["auto","female","male"] as const).map(option =>
        <button key={option} type="button" aria-pressed={selected === option}
          onClick={() => { stop(); speaker.set(option); }}>
          {({auto:"Авто",female:"Женский",male:"Мужской"})[option]}</button>)}
    </div>
    {language === "en" && <div role="group" aria-label="Английский голос">
      {(["en-GB","en-US"] as const).map(tag =>
        <button key={tag} type="button" aria-pressed={tag === voice}
          onClick={() => { stop(); englishVoice.set(tag); }}>
          {tag === "en-GB" ? "Британский" : "Американский"}</button>)}
    </div>}
    <div role="group" aria-label="Темп речи">
      {(["0.9","1","1.1"] as const).map(rate =>
        <button type="button" key={rate} aria-pressed={pace === rate}
          onClick={() => { stop(); speechPace.set(rate); }}>{rate.replace(".",",")}×</button>)}
    </div>
    <button className="voice-sample" disabled={testing} type="button" onClick={() => void listen()}>
      <SpeakerHigh size={19} weight="fill" />{({idle:"Послушать пример", loading:"Загружаю…", playing:"Остановить", failed:"Повторить попытку"})[status]}
    </button>
    <p className="speaker-hint" role="status">
      {status === "failed" ? "Не удалось загрузить пример. Проверь соединение и попробуй ещё раз."
        : selected === "auto" ? "Для быстрого ответа Яппо может использовать голос устройства."
        : "Если выбранный голос задержится, реплику прочитает устройство."}
    </p>
    {allowTest && <MicCheck onChange={setTesting} onStart={stop} />}
  </section>;
}

function MicCheck({ onChange, onStart }: { onChange: (value: boolean) => void; onStart: () => void }) {
  const active = useRef<Capture<Blob>>();
  const url = useRef("");
  const [sample, setSample] = useState("");
  const [note, setNote] = useState("");
  const [level,setLevel] = useState<number>();
  const [busy,setBusy] = useState(false);

  function clear() {
    active.current?.cancel();
    active.current = undefined;
    if (url.current) URL.revokeObjectURL(url.current);
    url.current = "";
    onChange(false);
  }

  function reset() {
    clear();
    setSample("");
    setNote("");
    setBusy(false);
    setLevel(undefined);
  }

  useEffect(() => {
    const hide = () => { if (document.hidden) reset(); };
    document.addEventListener("visibilitychange", hide);
    window.addEventListener("pagehide", reset);
    return () => {
      clear();
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("pagehide", reset);
    };
  }, []);

  async function begin() {
    if (active.current) return;
    onStart();
    reset();
    setBusy(true);
    onChange(true);
    setNote("Включаю микрофон…");
    const capture = testMicrophone((ms, value) => {
      setLevel(value);
      setNote(`Скажи пару слов · ${Math.ceil((5000 - Math.min(5000,ms))/1000)} с`);
    });
    active.current = capture;
    try {
      const blob = await capture.result;
      if (active.current !== capture) return;
      url.current = URL.createObjectURL(blob);
      setSample(url.current);
      setNote("Послушай запись. Если голос тихий, поднеси микрофон ближе.");
    } catch (error) {
      if (active.current !== capture) return;
      setNote(error instanceof Error ? error.message : "Запись не удалась");
      onChange(false);
    } finally {
      if (active.current === capture) {
        active.current = undefined;
        setBusy(false);
        setLevel(undefined);
      }
    }
  }

  return <section className="mic-test">
    <button type="button" className="voice-sample" onClick={() => busy ? reset() : void begin()}>
      <Microphone size={19} />{busy ? "Отменить запись" : sample ? "Записать заново" : "Проверить микрофон"}
    </button>
    <p role="status">{note || "Пробная запись до 5 секунд. Сохраняется только на устройстве до закрытия настроек."}</p>
    {busy && level != null && <meter aria-label="Уровень микрофона" value={level} min={0} max={1}/>}
    {sample && <>
      <audio controls controlsList="nodownload" src={sample} onError={() => setNote("Браузер не поддерживает этот формат.")}/>
      <button type="button" onClick={reset}>Удалить запись</button>
    </>}
  </section>;
}
