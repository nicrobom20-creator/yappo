import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, api, haptic } from "../api";
import { ArrowLeft, CaretDown, Check, Keyboard, Lightbulb, Microphone, PhoneDisconnect, SpeakerHigh, GearSix, X } from "../components/icons";
import { CallFace } from "../components/CallFace";
import { CityAir } from "../components/CityAir";
import { VoicePicker } from "../components/Presentation";
import { practiceTopics, usePracticeSession, useThread } from "../lib/conversation";
import { clock, onVoiceInterruption, speakAloud, startCallCapture, stopSpeech, type Capture, type RecordingResult, type VoiceReply } from "../lib/speech";
import { useApp } from "../state";
import type { Scene, User } from "../types";
import "./call.css";

const topicStarters: Record<string, [string, string]> = {
  en: ["Can we talk about…?", "I think… because…"],
  de: ["Können wir über … sprechen?", "Ich denke, dass …, weil …"],
  es: ["¿Podemos hablar de…?", "Creo que… porque…"],
  fr: ["On peut parler de… ?", "Je pense que… parce que…"],
  it: ["Possiamo parlare di…?", "Penso che… perché…"],
  zh: ["我们可以聊聊……吗？", "我觉得……，因为……"],
};

type CallResult = VoiceReply & { user: User };
type Panel = "settings" | "scenes" | "summary";
type Phase = "idle" | "opening" | "recording" | "processing" | "reply";
const chatFailed = "Ответ из переписки не получен.";

export function CallScreen() {
  const { user, setUser, notify } = useApp();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const session = usePracticeSession();
  const requested = params.get("scene") || session.lastScene;
  const [scenes, setScenes] = useState<Scene[]>([]);
  const scene = scenes.find(candidate => candidate.id === requested) || scenes[0];
  const { thread, state } = useThread(scene);
  const lines = state.messages;
  const [translation, setTranslation] = useState(false);
  const [turns, setTurns] = useState<VoiceReply[]>([]);
  const [saved, setSaved] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const [panel, setPanel] = useState<Panel>();
  const [permissionBusy, setPermissionBusy] = useState(false);
  const [permissionError, setPermissionError] = useState("");
  const [loadError, setLoadError] = useState(false);
  const room = useRef<HTMLElement>(null);
  const conversation = useRef<HTMLDivElement>(null);
  const [caption,setCaption] = useState("");
  const draft = state.callDraft;
  const [phase, setPhase] = useState<Phase>("idle");
  const [note, setNote] = useState("");
  const [talking, setTalking] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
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
    setUnavailable(false);
    setNote("Загружаю озвучку…");
    await speakAloud(text, language, rate, () => {
      if (id !== playback.current) return;
      sounded = true;
      setTalking(true);
    }, "call");
    if (id !== playback.current) return;
    setTalking(false);
    setUnavailable(!sounded);
    setNote("");
  }

  useEffect(() => {
    if (!scene) return;
    session.lastScene = scene.id;
    // A reply may still be on its way from the text tab. Resume only once it
    // settles. A call's own replies are spoken directly by showTurn.
    if (state.busy) return;
    const {messages:history, failedReply} = thread.read();
    setCaption("");
    setTurns([]);
    setTranslation(history.length === 1 && scene.id === "takeaway");
    setHint(false);
    if (failedReply) {
      setNote(chatFailed);
      return;
    }
    void play(history.at(-1)?.text || scene.opening);
  }, [scene, thread, session, state.busy]);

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
    const unwatch = onVoiceInterruption(leave);
    setLoadError(false);
    setScenes([]);
    setPhase("idle");
    setExhausted(false);
    setTalking(false);
    setNote("Загружаю темы…");
    const timer = window.setTimeout(() => {
      controller.abort();
      setLoadError(true);
      setNote("Нет ответа. Попробуй ещё раз.");
    }, 10000);
    api<{ scenes: Scene[] }>("/api/scenes", { signal: controller.signal }).then(({ scenes }) => {
      if (controller.signal.aborted) return;
      if (!scenes.length) throw new Error();
      setScenes(practiceTopics(scenes));
    }).catch(() => {
      if (controller.signal.aborted) return;
      setLoadError(true);
      setNote("Не удалось загрузить ситуации.");
    }).finally(() => clearTimeout(timer));
    return () => {
      clearTimeout(timer);
      controller.abort();
      unwatch();
      request.current?.abort();
      request.current = null;
      liveCapture.current?.cancel();
      liveCapture.current = null;
      playback.current++;
      stopSpeech();
    };
  }, [language, reload]);

  // The keyboard can shrink only the visual viewport in iOS WebViews.
  useEffect(() => {
    const viewport = window.visualViewport;
    const node = room.current;
    if (!node || !viewport) return;
    function resize() {
      if (!node || !viewport || viewport.scale > 1.05) return;
      // Some iOS WebViews pan the visual viewport without moving the layout
      // viewport. Follow both dimensions so the back button stays reachable.
      const overlay = window.innerHeight - viewport.height > 100;
      node.classList.toggle("voice-overlay", overlay);
      node.style.setProperty("--voice-top", (overlay ? Math.max(0, viewport.offsetTop) : 0) + "px");
      // Only pin a pixel height when the visual viewport is smaller than
      // the layout viewport or dynamic viewport units are unavailable.
      if (viewport.height < window.innerHeight - 1 || !CSS.supports("height", "100dvh")) {
        node.style.setProperty("--voice-height", viewport.height + "px");
      } else {
        node.style.removeProperty("--voice-height");
      }
      node.classList.toggle("voice-compact", viewport.height < 485);
    }
    resize();
    viewport.addEventListener("resize", resize);
    viewport.addEventListener("scroll", resize);
    window.addEventListener("resize", resize);
    return () => {
      viewport.removeEventListener("resize", resize);
      viewport.removeEventListener("scroll", resize);
      window.removeEventListener("resize", resize);
    };
  }, []);

  useEffect(() => {
    const node = conversation.current;
    if (node) node.scrollTop = hint ? node.scrollHeight : 0;
  }, [hint]);

  // An automatic hint belongs below the new question. Only an explicit tap
  // should scroll the learner away from the beginning of a new reply.
  useEffect(() => {
    if (conversation.current) conversation.current.scrollTop = 0;
  }, [lines, scene, translation]);

  useEffect(() => {
    if (panel) {
      dialog.current?.showModal();
      dialog.current?.scrollTo(0, 0);
    }
  }, [panel]);

  if (!user) return null;
  const { call_limit, call_seconds } = user.usage;
  const left = call_limit == null ? null : Math.max(0, Math.ceil((call_limit - (call_seconds || 0)) / 12));
  const disabled = !scene || left === 0 || exhausted || !!state.busy;
  const busy = phase !== "idle" || !!state.busy;
  const capturing = phase !== "idle" && phase !== "reply";
  const last = lines.at(-1);
  const said = lines.at(-2);
  const correction = state.correction;

  const free = scene?.id === "free";
  const mode = state.source === "llm" ? "ИИ-собеседник"
    : free ? (scene.local_only || state.source ? "Без ИИ" : "Разговор") : "Учебная сцена";
  const starter = lines.length === 1 ? 0 : 1;
  const help = free && topicStarters[language]
    ? topicStarters[language][starter] + (starter ? " — Думаю, что… потому что…" : " — Можем поговорить о…?")
    : scene?.blurb;
  const meaning = lines.length > 1 ? state.translation : scene?.translation;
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

  function showTurn(heard: string, result: VoiceReply, typed = false) {
    setTranslation(false);
    setTurns(previous => [...previous.slice(-19), result]);
    thread.append(heard, result, "call");
    setHint(Boolean(thread.read().hint));
    setNote("");
    if (typed) thread.change({callDraft:state.otherDraft || "", otherDraft:undefined});
    void play(result.reply);
  }

  function turnFailed(error: unknown) {
    if (error instanceof ApiError && error.status === 429 && typeof error.detail === "object"
        && error.detail && "code" in error.detail && error.detail.code === "call") setExhausted(true);
    setNote(error instanceof ApiError ? error.message : "Ответ не получен. Проверь связь. Твоя фраза осталась в поле ввода.");
  }

  // Keep the text field independent from the microphone. If speech succeeds
  // but delivery fails, the learner can switch between both unsent versions.
  function keepTranscript(text:string) {
    if (!text.trim() || text === draft) return;
    thread.change(draft.trim() ? {otherDraft:text} : {callDraft:text});
  }

  async function replyTo(text: string, spoken = false) {
    const heard = text.trim();
    if (!heard || disabled || request.current || liveCapture.current) return;
    silence();
    const controller = new AbortController();
    request.current = controller;
    const timeout = window.setTimeout(() => controller.abort(), 9000);
    setPhase("reply");
    setNote("Готовлю ответ…");
    if (spoken) keepTranscript(heard);
    try {
      const result = await api<CallResult>("/api/call", {
        method: "POST", signal: controller.signal,
        body: JSON.stringify({ scene: scene!.id, text: heard, history: lines.slice(-6) }),
      });
      if (request.current !== controller) return;
      setUser(result.user);
      if (spoken) thread.change({callDraft:draft, otherDraft:state.otherDraft});
      showTurn(heard, result, !spoken);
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
    if (liveCapture.current) {
      if (phase === "recording") liveCapture.current.stop();
      return;
    }
    if (busy || disabled || !scene || !user?.consent_voice) return;
    silence();
    haptic("light");
    setCaption("");
    setSamples([]);
    setLevel(undefined);
    setPhase("opening");
    setNote("Разреши доступ к микрофону, если появится запрос.");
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
        keepTranscript(text);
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
      await replyTo(text, true);
    } catch (error) {
      if (liveCapture.current !== capture) return;
      liveCapture.current = null;
      setPhase("idle");
      setNote(error instanceof Error && error.message !== "abort" ? error.message : "Запись отменена.");
    }
  }

  function cancelTurn() {
    request.current?.abort();
    request.current = null;
    liveCapture.current?.cancel();
    liveCapture.current = null;
    silence();
    setPhase("idle");
    setNote("");
  }

  function leaveScene() {
    cancelTurn();
    navigate("/chat?scene=" + encodeURIComponent(scene?.id || requested || ""), {replace:true});
  }

  function openPanel(next: Panel) {
    cancelTurn();
    setPermissionError("");
    setPanel(next);
  }

  function finish() {
    if (!turns.length) return leaveScene();
    openPanel("summary");
  }

  // This is a separate, explicit account consent. The OS prompt must still
  // be triggered by a fresh gesture on the microphone, never by saving.
  async function changeVoice(allow: boolean) {
    if (permissionBusy) return;
    setPermissionBusy(true);
    setPermissionError("");
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 10000);
    try {
      const next = await api<User>("/api/settings", {
        method:"PATCH", body:JSON.stringify({consent_voice:allow}), signal:controller.signal,
      });
      if (next.consent_voice !== allow) throw new Error();
      setUser(current => current?.id === next.id ? {...current, consent_voice:next.consent_voice} : current);
      dialog.current?.close();
      setNote(allow ? "Нажми «Говорить» и разреши доступ к микрофону." : "");
    } catch {
      setPermissionError("Не удалось сохранить выбор. Проверь связь и повтори.");
    } finally {
      clearTimeout(timer);
      setPermissionBusy(false);
    }
  }

  const live = phase === "recording";
  const micLabel = live ? "Остановить запись" : !scene ? (loadError ? "Обновить" : "Загрузка")
    : !user.consent_voice ? "Включить голос" : "Сказать вслух";
  const blocked = left === 0 || exhausted;
  const panelTitle = panel === "summary" ? "После разговора" : panel === "scenes" ? "Тема звонка" : "Настройки голоса";
  return (
    <main className="journey-call voice-room" ref={room}>
      <CityAir/>
      {panel && <dialog ref={dialog} className={`pace-sheet voice-panel ${panel === "summary" ? "call-summary" : ""}`}
        aria-labelledby="voice-panel-title" onCancel={e => { if (permissionBusy) e.preventDefault(); }}
        onClose={() => { if (panel !== "scenes") silence(); setPanel(undefined); }}>
        <div className="pace-title">
          <h2 id="voice-panel-title">{panelTitle}</h2>
          <button type="button" aria-label="Продолжить разговор" disabled={permissionBusy} onClick={() => dialog.current?.close()}><X size={21}/></button>
        </div>
        {panel === "settings" && <>
          {!user.consent_voice && <>
            <p>Для распознавания речи запись может передаваться сервису обработки голоса. Разрешение можно отозвать здесь в любой момент.</p>
            <button type="button" className="voice-accept" disabled={permissionBusy} onClick={() => void changeVoice(true)}>
              {permissionBusy ? "Сохраняю…" : "Разрешаю обработку голоса"}
            </button>
            <button type="button" className="voice-decline" disabled={permissionBusy} onClick={() => {
              dialog.current?.close();
              typing.current?.focus();
            }}>Продолжить текстом</button>
          </>}
          {permissionError && <p role="alert">{permissionError}</p>}
          <VoicePicker language={language} allowTest={!!user.consent_voice}/>
          {user.consent_voice && <>
            <p>Нет доступа к микрофону? В настройках телефона разреши его для Telegram или браузера.</p>
            <button type="button" className="voice-decline" disabled={permissionBusy} onClick={() => void changeVoice(false)}>Отозвать согласие на обработку голоса</button>
          </>}
        </>}
        {panel === "scenes" && <>
          <p>{draft.trim() ? "Черновик останется в этой теме до закрытия приложения." : "Выбери, что хочешь потренировать."}</p>
          <div className="voice-options" aria-label="Сценарии">
            {free && lines.length > 1 && <button type="button" className="voice-new" onClick={() => {
              dialog.current?.close();
              thread.restart();
              setTurns([]);
              setCaption("");
              setHint(false);
              setTranslation(false);
              void play(scene.opening);
            }}><span>Новый разговор<small>История этой темы очистится, черновик останется</small></span></button>}
            {scenes.map(item => <button key={item.id} data-topic={item.id} type="button" aria-current={scene?.id === item.id}
              onClick={() => {
                dialog.current?.close();
                if (scene?.id !== item.id) {
                  const next = new URLSearchParams(params);
                  next.set("scene", item.id);
                  setParams(next, {replace:true});
                }
              }}>
              <span>{item.title}<small>{item.blurb}{item.local_only && " · Без ИИ"}</small></span>{scene?.id === item.id && <Check size={19}/>}
            </button>)}
          </div>
        </>}
        {panel === "summary" && <>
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
          <div role="status">{talking ? "Слушай фразу…" : note || (unavailable && "Озвучка недоступна.")}</div>
          <button className="voice-accept" onClick={leaveScene}>К диалогам</button>
        </>}
      </dialog>}
      <header className="voice-header">
        <button aria-label="Назад в разговор" onClick={leaveScene}><ArrowLeft size={20}/></button>
        <div>
          <small>{user.language_name} · Разговор</small>
          <h1><button type="button" disabled={busy || !scene} aria-pressed={!!scene} aria-haspopup="dialog"
            onClick={() => openPanel("scenes")}>{scene?.title || "Разговор"}{scene && <CaretDown size={16}/>}</button></h1>
        </div>
        <button aria-label="Настройки голоса" disabled={busy} onClick={() => openPanel("settings")}><GearSix size={21}/></button>
      </header>

      <section className="voice-conversation" aria-label="Реплика">
        <div className="voice-portrait">
          <CallFace outfits={user.outfits} mascot={user.mascot || "parrot"} talking={talking} listening={live}/>
          <strong>{user.mascot_name || "Яппо"}</strong>
        </div>
        {scene && last && <div ref={conversation} className="voice-line">
          <button type="button" className="voice-replay" disabled={busy} onClick={() => void play(last.text)}>
            <SpeakerHigh size={23} weight="fill"/><span lang={language}>{last.text}</span>
          </button>
          {translation && meaning && <p>{meaning}</p>}
          <div className="voice-tools">
            <button type="button" disabled={busy} onClick={() => void play(last.text, .75)}>медленно</button>
            {meaning && <button type="button" aria-expanded={translation}
              onClick={() => setTranslation(!translation)}>{translation ? "скрыть перевод" : "перевод"}</button>}
          </div>
          {unavailable && <p className="voice-heard">Звук недоступен. Нажми на фразу.</p>}
          {said && (said.text.length > 90
            ? <details className="voice-heard" key={said.text}>
                <summary>Твой ответ</summary>
                <p lang={language}>{said.text}</p>
              </details>
            : <p className="voice-heard">Ты · {said.text}</p>)}
          {correction && <p>Можно сказать «{correction.fixed}». {correction.note_ru}</p>}
          {hint && <p className="voice-hint">{state.hint || help}</p>}
        </div>}
      </section>

      <section className="voice-console" aria-label="Управление разговором">
        <div className="call-meter">
          {live && caption && <div className="voice-caption" lang={language}>{caption}</div>}
          {live && level != null && <div className="call-signal" aria-hidden="true">
            {Array.from({ length: 41 }, (_, i) =>
              <i key={i} style={{height: 3 + 19 * (samples[samples.length - 41 + i] || 0)}}/>)}
          </div>}
          <div role="status">{state.busy ? "Жду ответ из переписки…" : talking
            ? <button onClick={() => { silence(); setNote(""); }}><span className="voice-stop" aria-hidden="true"/>Остановить голос</button>
            : note || (blocked ? "Ответы на сегодня закончились" : user.consent_voice && "Нажми и говори до 10 секунд")}
            {!busy && !talking && note === chatFailed && <button onClick={leaveScene}>К черновику в чате</button>}
            {!busy && !talking && state.otherDraft && <button onClick={() => {
              thread.change({callDraft:state.otherDraft || "", otherDraft:draft});
              setNote("");
            }}>{draft ? "Сменить черновик" : "Вернуть черновик"}</button>}
            {!note && !talking && scene && !user.consent_voice && !busy && !blocked &&
              <button onClick={() => openPanel("settings")}>Разрешить голос в настройках</button>}
          </div>
        </div>
        <div className="voice-controls">
          <button type="button" className="voice-help" disabled={!scene} aria-expanded={hint} onClick={() => setHint(!hint)}>
            <Lightbulb size={24} weight={hint ? "fill" : "bold"}/>Подсказка
          </button>
          <button type="button" className="voice-mic" aria-label={micLabel} aria-pressed={live}
            disabled={blocked || (!scene && !loadError) || (busy && !live)}
            onClick={() => {
              if (!scene) setReload(n => n + 1);
              else if (!user.consent_voice) openPanel("settings");
              else void talk();
            }}>
            <span>{live ? <i/> : <Microphone size={31}/>}</span>
            {live ? "Отправить" : !scene ? micLabel : !user.consent_voice ? "Включить" : phase === "opening" ? "Доступ…" : busy ? "Жду ответ" : "Говорить"}
          </button>
          <button type="button" className="voice-end" onClick={finish}><PhoneDisconnect weight="fill" size={25}/>Завершить<span className="sr-only"> разговор</span></button>
        </div>
        {capturing ? <button className="voice-cancel" onClick={() => liveCapture.current?.cancel()}>
          {phase === "processing" ? "Остановить ожидание" : "Отменить запись"}</button>
          : phase === "reply" ? <button className="voice-cancel" onClick={() => {
            cancelTurn();
            setNote("Ожидание остановлено. Фраза осталась в поле ввода.");
          }}>Остановить ожидание</button>
          : <p className="voice-count">
            {mode} · {blocked ? "Продолжим завтра" : left == null ? "Без лимита" : `Ответов сегодня осталось — ${left}`}
          </p>}
        <form className="voice-text" onSubmit={event => {
          event.preventDefault();
          typing.current?.blur();
          void replyTo(draft);
        }}>
          <label htmlFor="call-line" aria-label="Или напиши"><Keyboard size={22}/></label>
          <input ref={typing} id="call-line" name="reply" aria-label="Написать ответ" placeholder={free && lines.length === 1 ? "Предложи тему…" : "Или напиши…"} value={draft}
            maxLength={400} disabled={busy || disabled} autoCapitalize="none" autoCorrect="off" spellCheck={false}
            enterKeyHint="send" onChange={event => thread.change({callDraft:event.target.value})} />
          <button type="submit" disabled={!draft.trim() || busy || disabled}>Ответить</button>
        </form>
      </section>
    </main>
  );
}
