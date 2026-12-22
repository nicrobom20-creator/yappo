import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, api } from "../api";
import { ArrowLeft, Keyboard, Lightbulb, PhoneDisconnect, SpeakerHigh, GearSix, Sparkle } from "../components/icons";
import { CallFace } from "../components/CallFace";
import { GoldButton, MicButton } from "../components/World";
import { clock, speakAloud, startCallCapture, stopSpeech, type Capture, type RecordingResult, type VoiceReply } from "../lib/speech";
import { useApp } from "../state";
import type { Scene, User } from "../types";

type Line = { role: "user" | "assistant"; text: string };
type CallResult = VoiceReply & { user: User };
type Phase = "idle" | "opening" | "recording" | "processing" | "reply";

export function CallScreen() {
  const { user, setUser, notify } = useApp();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const requested = params.get("scene");
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [scene, setScene] = useState<Scene>();
  const [translation, setTranslation] = useState(false);
  const [turns, setTurns] = useState<VoiceReply[]>([]);
  const [saved, setSaved] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const summary = useRef<HTMLDialogElement>(null);
  const [lines, setLines] = useState<Line[]>([]);
  const [caption,setCaption] = useState("");
  const [draft, setDraft] = useState("");
  const [phase, setPhase] = useState<Phase>("idle");
  const [note, setNote] = useState("");
  const [talking, setTalking] = useState(false);
  const [feedback, setFeedback] = useState<VoiceReply>();
  const [exhausted, setExhausted] = useState(false);
  const [reload, setReload] = useState(0);
  const [level, setLevel] = useState<number>();
  const [hint, setHint] = useState(false);
  const [samples, setSamples] = useState<number[]>([]);
  const typing = useRef<HTMLInputElement>(null);
  const liveCapture = useRef<Capture<RecordingResult> | null>(null);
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
    setTurns([]);
    setTranslation(item.id === "takeaway");
    setHint(false);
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

  const meaning = feedback ? feedback.translation : scene?.translation;
  const cards = [...new Map(turns.flatMap(t => t.study ? [[t.study.front, t.study] as const] : [])).values()];
  const fixes = [...new Map(turns.flatMap(t => t.correction ? [[t.correction.fixed, t.correction] as const] : [])).values()];
  async function save(front: string, back: string) {
    if (saving || saved.includes(front)) return;
    setSaving(true);
    try {
      await api("/api/words", { method:"POST", body:JSON.stringify({front, back}) });
      setSaved(previous => [...previous, front]);
    } catch { notify("Не удалось сохранить фразу. Проверь связь и попробуй ещё раз."); }
    finally { setSaving(false); }
  }

  function showTurn(heard: string, result: VoiceReply) {
    setTranslation(false);
    setTurns(previous => [...previous.slice(-19), result]);
    setLines([...lines.slice(-6), { role: "user", text: heard }, { role: "assistant", text: result.reply }]);
    setFeedback(result);
    setHint(Boolean(result.hint_ru));
    setNote("");
    setDraft("");
    void play(result.reply);
  }

  function turnFailed(error: unknown) {
    if (error instanceof ApiError && error.status === 429 && typeof error.detail === "object"
        && error.detail && "code" in error.detail && error.detail.code === "call") setExhausted(true);
    setNote(error instanceof ApiError ? error.message : "Ответ не получен. Проверь связь. Твоя фраза осталась в поле ввода.");
  }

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
      showTurn(heard, result);
    } catch (error) {
      if (request.current !== controller) return;
      turnFailed(error);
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
    if (busy || disabled || !scene || !user?.consent_voice) return;
    silence();
    setCaption("");
    setSamples([]);
    setLevel(undefined);
    setPhase("opening");
    setNote("Включаю микрофон…");
    const capture = startCallCapture(language, { scene: scene.id, history: lines }, (ms, amplitude) => {
      setLevel(amplitude);
      if (amplitude != null) setSamples(previous => [...previous.slice(-40), amplitude]);
      setPhase("recording");
      setNote(`Слушаю… · ${clock(ms)} / 0:10`);
    }, () => {
      setPhase("processing");
      setNote("Распознаю речь и готовлю ответ…");
    }, setCaption);
    liveCapture.current = capture;
    try {
      const { text, turn, error } = await capture.result;
      if (liveCapture.current !== capture) return;
      liveCapture.current = null;
      setPhase("idle");
      if (error) {
        setDraft(text);
        return turnFailed(error);
      }
      if (!text.trim()) return setNote("Не разобрал. Скажи ещё раз.");
      if (turn) {
        const { call_limit, call_seconds } = turn;
        setUser(current => current?.id === user.id ?
          { ...current, usage: { ...current.usage, call_limit, call_seconds } } : current);
        return showTurn(text, turn);
      }
      // Browser recognition and older servers only return the transcript.
      await replyTo(text);
    } catch (error) {
      if (liveCapture.current !== capture) return;
      liveCapture.current = null;
      setPhase("idle");
      setNote(error instanceof Error && error.message !== "abort" ? error.message : "Запись отменена.");
    }
  }

  const leaveScene = () => {
    request.current?.abort();
    request.current = null;
    liveCapture.current?.cancel();
    liveCapture.current = null;
    silence();
    navigate("/chat?scene=" + encodeURIComponent(scene?.id || ""));
  };
  function finish() {
    if (!turns.length || busy || !summary.current?.showModal) return leaveScene();
    silence();
    setNote("");
    summary.current.showModal();
  }
  return (
    <main className="journey-call">
      <dialog ref={summary} className="pace-sheet call-summary" aria-labelledby="call-summary-title" onClose={silence}>
        <div className="pace-title">
          <h2 id="call-summary-title">После разговора</h2>
          <button type="button" aria-label="Продолжить разговор" onClick={() => summary.current?.close()}>×</button>
        </div>
        <p>{scene?.title} · {turns.length === 20 ? "Последние 20 ответов" : "Ответов — " + turns.length}</p>
        {cards.length > 0 && <b>Фразы для повторения</b>}
        {cards.map(({front, back}) => <article key={front}>
          <button onClick={() => void play(front)}><SpeakerHigh size={19}/><span lang={language}>{front}</span></button>
          <small>{back}</small>
          <button disabled={saving || saved.includes(front)} onClick={() => void save(front,back)}>
            {saved.includes(front) ? "В словаре ✓" : "+ В словарь"}
          </button>
        </article>)}
        {fixes.length > 0 && <b>Как сказать точнее</b>}
        {fixes.slice(-3).map(fix => <article key={fix.fixed}>
          <button onClick={() => void play(fix.fixed)}><SpeakerHigh size={19}/>{fix.fixed}</button>
          <small>{fix.note_ru}</small>
        </article>)}
        {cards.length === 0 && fixes.length === 0 && <article>
          <b>Попробуй ответить без подсказки</b>
          <button onClick={() => scene && void play(scene.opening)}><SpeakerHigh size={19}/>{scene?.opening}</button>
        </article>}
        <div role="status">{talking ? "Слушай фразу…" : note}</div>
        <button className="nw-go" onClick={leaveScene}>К диалогам</button>
      </dialog>
      <div className="journey-header">
        <button className="journey-round" aria-label="Назад в разговор" onClick={leaveScene}><ArrowLeft size={20}/></button>
        <div><h1>{scene?.title || "Разговор"}</h1><small>Разговор · {user.language_name}</small></div>
        <button className="journey-round" aria-label="Настройки голоса" disabled={busy} onClick={() => navigate("/settings")}><GearSix size={20}/></button>
      </div>
      <div className="call-orbit">
        <CallFace outfits={user.outfits} mascot={user.mascot || "parrot"} talking={talking} listening={phase === "recording"} />
        <div><Sparkle weight="fill" color="#ffda80" size={16}/> {user.mascot_name || "Яппо"}</div>
      </div>
      {scene && last && (
        <section className="journey-line">
          {said && <p className="mb-2 break-words text-sm text-cream/80">Ты · {said.text}</p>}
          <button type="button" disabled={busy} onClick={() => void play(last.text)}>
            <span lang={language}>{last.text}</span><SpeakerHigh size={20}/>
          </button>
          {translation && meaning && <p className="text-sm">{meaning}</p>}
          <div className="text-xs text-cream/80 mt-2">{feedback?.source === "llm" ? "ИИ-собеседник" : "Учебная сцена"} · <button type="button" disabled={busy} className="text-gold2" onClick={() => void play(last.text, 0.75)}>медленно</button>
            {meaning && <> · <button type="button" aria-pressed={translation} className="text-gold2 py-2"
              onClick={() => setTranslation(!translation)}>{translation ? "скрыть перевод" : "перевод"}</button></>}</div>
          {correction && <p className="mt-2 break-words text-sm">Можно сказать «{correction.fixed}». {correction.note_ru}</p>}
          {hint && <p className="mt-2 text-sm text-gold2">{feedback?.hint_ru || scene.blurb}</p>}
        </section>
      )}
      <div className="call-control">
        <div className="call-meter">
          {phase === "recording" && caption && <div lang={language} className="text-sm break-words max-w-full">{caption}</div>}
          {phase === "recording" && level != null && <div className="call-signal" aria-hidden="true">
            {Array.from({ length: 41 }, (_, i) =>
              <i key={i} style={{height: 4 + 36 * (samples[samples.length - 41 + i] || 0)}}/>)}
          </div>}
          <p role="status">{talking ? <button className="text-gold2 px-4 py-2" onClick={() => { silence(); setNote(""); }}>Ⅱ Остановить голос</button> : note || (disabled ? "Тренировка завершена" : user.consent_voice ? "Скажи фразу на языке урока" : "Можно продолжить текстом")}</p>
        </div>
        <div className="call-keys">
          <button type="button" disabled={busy || disabled} onClick={() => typing.current?.focus()}><Keyboard size={22}/>Текст</button>
          {!scene ? <button className="text-gold2" onClick={() => setReload(n => n + 1)}>Обновить</button>
            : user.consent_voice ? <MicButton level={level} live={phase === "recording"} disabled={disabled || (busy && phase !== "recording")} onClick={() => void talk()} />
            : <button className="text-gold2 underline" onClick={() => navigate("/settings")}>Разрешить голос в настройках</button>}
          <button type="button" disabled={!scene} aria-pressed={hint} onClick={() => setHint(!hint)}><Lightbulb size={22}/>Подсказка</button>
        </div>
        {phase === "reply" && <button type="button" className="mt-2 text-sm text-gold2 underline"
          onClick={() => {
            request.current?.abort();
            request.current = null;
            setPhase("idle");
            setNote("Ожидание остановлено. Фраза осталась в поле ввода.");
          }}>Остановить ожидание</button>}
        {capturing && <button className="mt-2 text-sm text-gold2 underline" onClick={() => liveCapture.current?.cancel()}>Отменить запись</button>}
      </div>
      <button className="hang-up" onClick={finish}><PhoneDisconnect weight="fill" size={20}/>Завершить разговор</button>
      <p className="text-center text-xs text-cream/80">
        Говорим по очереди · до 10 секунд на запись<br/>
        {left === 0 || exhausted ? "Продолжим завтра" : left == null ? "Без лимита" : `Ответов сегодня осталось — ${left}`}
      </p>
      <div aria-label="Сценарии" className="mt-3 flex gap-2 overflow-x-auto pb-2">
        {scenes.map(item => (
          <button key={item.id} type="button" disabled={busy} ref={scene?.id === item.id ? selected : undefined} aria-pressed={scene?.id === item.id}
            className={`choice-btn !w-auto min-h-11 shrink-0 whitespace-nowrap px-3 py-2 text-xs ${scene?.id === item.id ? "choice-on" : ""}`}
            onClick={() => choose(item)}>{item.title}</button>
        ))}
      </div>
      <form className="mt-4 grid gap-2" onSubmit={event => { event.preventDefault(); void replyTo(draft); }}>
        <label className="text-xs text-cream/60" htmlFor="call-line">Или напиши</label>
        <input ref={typing} id="call-line" name="reply" className="field" value={draft} maxLength={400} disabled={busy}
          autoCapitalize="none" autoCorrect="off" spellCheck={false} enterKeyHint="send" onChange={event => setDraft(event.target.value)} />
        <GoldButton type="submit" disabled={!draft.trim() || busy || disabled}>Ответить</GoldButton>
      </form>
    </main>
  );
}
