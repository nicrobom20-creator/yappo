import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, api } from "../api";
import { CallFace } from "../components/CallFace";
import { GoldButton, MicButton } from "../components/World";
import { clock, speakAloud, startCapture, stopSpeech, type Capture } from "../lib/speech";
import { useApp } from "../state";
import type { ChatResult, Scene, User } from "../types";

type Line = { role: "user" | "assistant"; text: string };
type CallResult = Pick<ChatResult, "reply" | "correction" | "hint_ru" | "source"> & { user: User };
type Phase = "idle" | "opening" | "recording" | "processing" | "reply";

export function CallScreen() {
  const { user, setUser } = useApp();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const requested = params.get("scene");
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [scene, setScene] = useState<Scene>();
  const [lines, setLines] = useState<Line[]>([]);
  const [draft, setDraft] = useState("");
  const [phase, setPhase] = useState<Phase>("idle");
  const [note, setNote] = useState("");
  const [talking, setTalking] = useState(false);
  const [feedback, setFeedback] = useState<CallResult>();
  const [exhausted, setExhausted] = useState(false);
  const [reload, setReload] = useState(0);
  const liveCapture = useRef<Capture | null>(null);
  const request = useRef<AbortController | null>(null);
  const playback = useRef(0);
  const language = user?.language || "en";

  function silence() {
    playback.current++;
    stopSpeech();
    setTalking(false);
  }

  async function play(text: string, rate = 1) {
    if (document.hidden || liveCapture.current) return;
    silence();
    const id = playback.current;
    let sounded = false;
    setNote("Загружаю озвучку…");
    await speakAloud(text, language, rate, () => {
      if (id !== playback.current) return;
      sounded = true;
      setTalking(true);
    }, "call");
    if (id !== playback.current) return;
    setTalking(false);
    setNote(sounded ? "" : "Звук недоступен. Нажми на реплику для повтора или продолжи текстом.");
  }

  function choose(item: Scene) {
    setScene(item);
    setLines([{ role: "assistant", text: item.opening }]);
    setFeedback(undefined);
    setNote("");
    setDraft("");
    void play(item.opening);
  }

  useEffect(() => {
    const controller = new AbortController();
    const leave = () => {
      silence();
      if (request.current) {
        request.current.abort();
        request.current = null;
        setPhase("idle");
        setNote("Звонок прерван. Фраза сохранена в поле ввода.");
      } else if (!liveCapture.current) setNote("");
    };
    const hide = () => { if (document.hidden) leave(); };
    window.addEventListener("pagehide", leave);
    document.addEventListener("visibilitychange", hide);
    setScene(undefined);
    setScenes([]);
    setPhase("idle");
    setExhausted(false);
    setTalking(false);
    setNote("Загружаю ситуации…");
    api<{ scenes: Scene[] }>("/api/scenes", { signal: controller.signal }).then(({ scenes }) => {
      if (controller.signal.aborted) return;
      const first = scenes.find(item => item.id === requested) || scenes[0];
      if (!first) throw new Error();
      setScenes(scenes);
      choose(first);
    }).catch(() => {
      if (!controller.signal.aborted) setNote("Не удалось загрузить ситуации.");
    });
    return () => {
      controller.abort();
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("pagehide", leave);
      request.current?.abort();
      request.current = null;
      liveCapture.current?.cancel();
      liveCapture.current = null;
      playback.current++;
      stopSpeech();
    };
  }, [language, requested, reload]);

  const selected = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const button = selected.current;
    const strip = button?.parentElement;
    if (strip && button) {
      strip.scrollLeft += button.getBoundingClientRect().left - strip.getBoundingClientRect().left
        - (strip.clientWidth - button.clientWidth) / 2;
    }
  }, [scene]);

  if (!user) return null;
  const { call_limit, call_seconds } = user.usage;
  const left = call_limit == null ? null : Math.max(0, Math.ceil((call_limit - (call_seconds || 0)) / 12));
  const disabled = !scene || left === 0 || exhausted;
  const busy = phase !== "idle";
  const capturing = busy && phase !== "reply";
  const last = lines.at(-1);
  const said = lines.at(-2);
  const correction = feedback?.correction;

  async function replyTo(text: string) {
    const heard = text.trim();
    if (!heard || disabled || request.current || liveCapture.current) return;
    silence();
    const controller = new AbortController();
    request.current = controller;
    const timeout = window.setTimeout(() => controller.abort(), 9000);
    setPhase("reply");
    setNote("Готовлю ответ…");
    setDraft(heard);
    try {
      const result = await api<CallResult>("/api/call", {
        method: "POST", signal: controller.signal,
        body: JSON.stringify({ scene: scene!.id, text: heard, history: lines.slice(-6) }),
      });
      if (request.current !== controller) return;
      setUser(result.user);
      setLines([...lines.slice(-6), { role: "user", text: heard }, { role: "assistant", text: result.reply }]);
      setFeedback(result);
      setNote("");
      setDraft("");
      void play(result.reply);
    } catch (error) {
      if (request.current !== controller) return;
      if (error instanceof ApiError && error.status === 429 && typeof error.detail === "object"
          && error.detail && "code" in error.detail && error.detail.code === "call") setExhausted(true);
      setNote(error instanceof ApiError ? error.message : "Ответ не получен. Проверь связь. Твоя фраза осталась в поле ввода.");
    } finally {
      clearTimeout(timeout);
      if (request.current === controller) {
        request.current = null;
        setPhase("idle");
      }
    }
  }

  async function talk() {
    if (liveCapture.current) return liveCapture.current.stop();
    if (busy || disabled || !user?.consent_voice) return;
    silence();
    setPhase("opening");
    setNote("Включаю микрофон…");
    const capture = startCapture(language, ms => {
      setPhase("recording");
      setNote(`Запись ${clock(ms)} / 0:10. Нажми ещё раз, чтобы закончить.`);
    }, () => {
      setPhase("processing");
      setNote("Распознаю речь…");
    }, "call");
    liveCapture.current = capture;
    try {
      const text = await capture.result;
      if (liveCapture.current !== capture) return;
      liveCapture.current = null;
      setPhase("idle");
      if (!text.trim()) return setNote("Не разобрал. Скажи ещё раз.");
      await replyTo(text);
    } catch (error) {
      if (liveCapture.current !== capture) return;
      liveCapture.current = null;
      setPhase("idle");
      setNote(error instanceof Error && error.message !== "abort" ? error.message : "Запись отменена.");
    }
  }

  return (
    <div className="relative min-h-dvh bg-ink px-4 pb-8 pt-[max(16px,env(safe-area-inset-top))]">
      <button type="button" className="text-sm text-cream/70" onClick={() => navigate("/chat?scene=" + encodeURIComponent(scene?.id || ""))}>← разговор</button>
      <div className="mt-2 flex flex-wrap items-end justify-between gap-3">
        <h1 className="font-display text-4xl">Позвонить</h1>
        <div className="text-right text-xs text-cream/70">
          {left === 0 || exhausted ? "Продолжим завтра" : left == null ? "Без лимита" : `Ответов сегодня осталось — ${left}`}
        </div>
      </div>
      <p className="mt-2 text-sm text-cream/70">Говорим по очереди · до 10 секунд на запись</p>
      <div className="mt-3 flex gap-2 overflow-x-auto pb-2">
        {scenes.map(item => (
          <button key={item.id} type="button" disabled={busy} ref={scene?.id === item.id ? selected : undefined} aria-pressed={scene?.id === item.id}
            className={`choice-btn !w-auto min-h-11 shrink-0 whitespace-nowrap px-3 py-2 text-xs ${scene?.id === item.id ? "choice-on" : ""}`}
            onClick={() => choose(item)}>{item.title}</button>
        ))}
      </div>
      <div className="relative mx-auto mt-3 w-44">
        <CallFace outfits={user?.outfits} mascot={user.mascot || "parrot"} talking={talking} listening={busy} />
      </div>
      {scene && last && (
        <div className="glass mt-4 w-full p-4 text-left">
          {said && <p className="mb-2 break-words text-sm text-cream/80">Ты · {said.text}</p>}
          <button type="button" disabled={busy} className="w-full break-words text-left" onClick={() => void play(last.text)}>
            <div className="text-xs text-gold2">▶ {feedback?.source === "llm" ? "ИИ-собеседник" : "Учебная сцена"}</div>
            <div className="mt-1 font-display text-2xl leading-tight">{last.text}</div>
          </button>
          <button type="button" disabled={busy} className="mt-2 text-sm text-gold2" onClick={() => void play(last.text, 0.75)}>медленно</button>
          {correction && <p className="mt-2 break-words text-sm">Можно сказать «{correction.fixed}». {correction.note_ru}</p>}
          {feedback?.hint_ru && <div className="mt-2 text-sm text-cream/70">{feedback.hint_ru}</div>}
        </div>
      )}
      <div className="mt-4 flex flex-col items-center">
        {!scene ? <button className="text-gold2" onClick={() => setReload(n => n + 1)}>Обновить</button>
          : user.consent_voice ? <MicButton live={phase === "recording"} disabled={disabled || (busy && phase !== "recording")} onClick={() => void talk()} />
          : <button className="text-gold2 underline" onClick={() => navigate("/settings")}>Разрешить голос в настройках</button>}
        <p role="status" className="mt-2 text-center text-sm text-cream/80">
          {talking ? "Спутник говорит…" : note || (disabled ? "Тренировка завершена" : user.consent_voice ? "Скажи фразу на языке урока" : "Можно продолжить текстом")}
        </p>
        {phase === "reply" && <button type="button" className="mt-2 text-sm text-gold2 underline"
          onClick={() => {
            request.current?.abort();
            request.current = null;
            setPhase("idle");
            setNote("Ожидание остановлено. Фраза осталась в поле ввода.");
          }}>Остановить ожидание</button>}
        {capturing && <button className="mt-2 text-sm text-gold2 underline" onClick={() => liveCapture.current?.cancel()}>Отменить запись</button>}
      </div>
      <form className="mt-4 grid gap-2" onSubmit={event => { event.preventDefault(); void replyTo(draft); }}>
        <label className="text-xs text-cream/60" htmlFor="call-line">Или напиши</label>
        <input id="call-line" name="reply" className="field" value={draft} maxLength={400} disabled={busy}
          autoCapitalize="none" autoCorrect="off" spellCheck={false} enterKeyHint="send" onChange={event => setDraft(event.target.value)} />
        <GoldButton type="submit" disabled={!draft.trim() || busy || disabled}>Ответить</GoldButton>
      </form>
    </div>
  );
}
