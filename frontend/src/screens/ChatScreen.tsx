import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, api } from "../api";
import { CityAir } from "../components/CityAir";
import { Character } from "../components/Character";
import { ArrowRight, CaretDown, Check, Lightbulb, Microphone, Phone, SpeakerHigh, X } from "../components/icons";
import { practiceTopics, usePracticeSession, useThread } from "../lib/conversation";
import { useDictation } from "../lib/useDictation";
import { useLessonVoice } from "../lib/lessonVoice";
import { useMinimal } from "../lib/presentation";
import { clock, speakAloud, stopSpeech } from "../lib/speech";
import { citiesFor } from "../lib/world";
import { useApp } from "../state";
import type { ChatResult, Scene, User } from "../types";
import "./conversation.css";

export function ChatScreen() {
  const { user } = useApp();
  const [params, setParams] = useSearchParams();
  const session = usePracticeSession();
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [attempt, retry] = useState(0);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 12000);
    let disposed = false;
    setFailed(false);
    api<{ scenes: Scene[] }>("/api/scenes", { signal: controller.signal }).then(({ scenes }) => {
      if (disposed) return;
      if (scenes.length) setScenes(practiceTopics(scenes));
      else setFailed(true);
    }).catch(() => { if (!disposed) setFailed(true); }).finally(() => clearTimeout(timeout));
    return () => { disposed = true; clearTimeout(timeout); controller.abort(); };
  }, [attempt, user?.language]);

  const requested = params.get("scene") || session.lastScene;
  const scene = scenes.find(item => item.id === requested) || scenes[0];
  useEffect(() => {
    if (!scene) return;
    session.lastScene = scene.id;
    if (params.get("scene") !== scene.id) setParams({ scene: scene.id }, { replace: true });
  }, [scene, params, session, setParams]);
  if (!scene || !user) return <div className="practice-loading" role="status">{failed
    ? <><p>Не удалось загрузить темы разговора</p><button onClick={() => retry(attempt + 1)}>Попробовать ещё раз</button></>
    : "Открываем разговор…"}</div>;
  return <Dialogue key={scene.id} user={user} scene={scene} scenes={scenes}
    choose={id => setParams({ scene: id }, { replace: true })}/>;
}

function Dialogue({ user, scene, scenes, choose }: {user: User; scene: Scene; scenes: Scene[]; choose: (id:string) => void}) {
  const { setUser } = useApp();
  const navigate = useNavigate();
  const minimal = useMinimal();
  const talking = useLessonVoice();
  const { thread, state } = useThread(scene);
  const { change } = thread;
  const { messages, draft, focus, hint, correction, source, status, busy, limited } = state;
  const setStatus = (status:string) => change({status});
  const [playing, setPlaying] = useState<number>();
  const sheet = useRef<HTMLDialogElement>(null);
  const consent = useRef<HTMLDialogElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const root = useRef<HTMLElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const language = user.language;
  const left = user.usage.chat_limit == null ? null : Math.max(0, user.usage.chat_limit - user.usage.chat);
  const mic = useDictation(language, phrase => {
    const joined = draft.trimEnd() + (draft.trim() && language !== "zh" ? " " : "") + phrase;
    change({ draft: joined.slice(0,400).replace(/[\uD800-\uDBFF]$/, "") });
    setStatus(joined.length > 400 ? "Вставлены первые 400 знаков. Проверь конец фразы." : "Проверь текст перед отправкой.");
  }, setStatus);
  const recording = mic.meter;
  const locked = !!busy || !!recording;
  useLayoutEffect(() => () => stopSpeech(), []);
  useLayoutEffect(() => {
    const viewport = window.visualViewport;
    function fit() {
      if (!root.current || !viewport || viewport.scale > 1.05) return;
      const keyboard = window.innerHeight - viewport.height > 100 || (viewport.height < 440 && document.activeElement === input.current);
      root.current.classList.toggle("keyboard-up", keyboard);
      // Keep ordinary resizes in CSS. WebViews can paint a shorter screen
      // before delivering the resize event, leaving a pixel height stale.
      if (viewport.height < window.innerHeight - 1 || !CSS.supports("height", "100dvh")) {
        root.current.style.setProperty("--visible", viewport.height + "px");
      } else {
        root.current.style.removeProperty("--visible");
      }
      root.current.style.setProperty("--inset", (keyboard ? viewport.offsetTop : 0) + "px");
    }
    fit();
    viewport?.addEventListener("resize", fit);
    viewport?.addEventListener("scroll", fit);
    window.addEventListener("resize", fit);
    document.addEventListener("focusin", fit);
    document.addEventListener("focusout", fit);
    return () => {
      viewport?.removeEventListener("resize", fit);
      viewport?.removeEventListener("scroll", fit);
      window.removeEventListener("resize", fit);
      document.removeEventListener("focusin", fit);
      document.removeEventListener("focusout", fit);
    };
  }, []);
  useLayoutEffect(() => {
    if (input.current) {
      input.current.style.height = "auto";
      input.current.style.height = Math.min(input.current.scrollHeight, 92) + "px";
    }
  }, [draft, recording?.phase]);
  useLayoutEffect(() => {
    const log = scroller.current;
    if (!log) return;
    const end = () => { log.scrollTop = log.scrollHeight; };
    end();
    const observer = new ResizeObserver(end);
    observer.observe(log);
    return () => observer.disconnect();
  }, [messages, hint, busy, correction, status]);

  async function send(kind: "reply" | "hint" | "consent") {
    const text = draft.trim();
    if (locked || thread.request || (kind === "reply" && !text)) return;
    const controller = new AbortController();
    thread.request = controller;
    const timer = window.setTimeout(() => controller.abort(), 30000);
    stopSpeech();
    change({busy:kind, status:"", limited:false, failedReply:false});
    try {
      if (kind === "consent") {
        const next = await api<User>("/api/settings", {
          method:"PATCH", signal:controller.signal, body: JSON.stringify({ consent_voice:true }),
        });
        if (controller.signal.aborted) return;
        setUser(prev => prev?.id === next.id ? { ...prev, consent_voice: next.consent_voice } : prev);
        setStatus(next.consent_voice ? "Нажми «Микрофон», чтобы начать запись." : "Не удалось включить голос.");
        return;
      }
      const result = await api<ChatResult & { user?: User }>("/api/chat", {
        method: "POST", signal: controller.signal,
        body: JSON.stringify({ scene: scene.id, focus, text: kind === "reply" ? text : "",
          history: messages.slice(-8), hint_only: kind === "hint" }),
      });
      if (controller.signal.aborted) return;
      if (kind === "hint") {
        change({ hint: result.hint_ru || result.reply || scene.blurb });
        return;
      }
      if (!result.reply?.trim()) throw new Error();
      thread.append(text,result,"chat");
      const next = result.user;
      if (next) setUser(prev => {
        if (prev === user) return next;
        // A more recent lesson, setting or call must not be rolled back.
        if (prev?.id !== next.id || prev.language !== language || prev.usage.day !== next.usage.day) return prev;
        return { ...prev, usage: { ...prev.usage, chat:Math.max(prev.usage.chat,next.usage.chat) } };
      });
    } catch (reason) {
      if (thread.request !== controller) return;
      change({ failedReply:kind === "reply", limited:reason instanceof ApiError && reason.status === 429 && (reason.detail as {code?:string})?.code === "limit" });
      setStatus(reason instanceof ApiError ? reason.message : "Нет ответа. Проверь соединение и попробуй снова.");
    } finally {
      clearTimeout(timer);
      if (thread.request === controller) {
        thread.request = null;
        change({busy:undefined});
      }
    }
  }

  async function replay(index:number) {
    if (playing === index) { stopSpeech(); setPlaying(undefined); return; }
    setPlaying(index);
    const played = await speakAloud(messages[index].text, language, 1, undefined, "chat");
    setPlaying(prev => prev === index ? undefined : prev);
    if (played === "unavailable") setStatus("Озвучка недоступна. Можно продолжить текстом.");
  }

  const start = messages.length === 1 && busy !== "reply";
  const free = scene.id === "free";
  const meaning = start ? scene.translation : state.translation;
  const cafe = language === "en" && /cafe|coffee/.test(scene.id);
  const backdrop = cafe ? "/journey/cafe.webp" : language === "en" ? "/journey/night.webp"
    : "/art/" + citiesFor(language)[0].key + "-720.webp";
  return <main className="dialogue" ref={root}>
    {!minimal && <div className={"dialogue-sky" + (start ? "" : " dim")} aria-hidden="true">
      <img alt="" src={backdrop}/>
      {start && <CityAir indoors={cafe}/>}
    </div>}
    <header>
      <button className="topic" aria-label={"Тема разговора. " + scene.title} aria-haspopup="dialog"
        disabled={locked} onClick={() => { stopSpeech(); sheet.current?.showModal(); }}>
        <span>Разговор · {user.language_name}</span>
        <strong>{scene.title || scene.group}<CaretDown size={16}/></strong>
      </button>
      <button className="dial" disabled={locked} onClick={() => navigate("/call?scene=" + encodeURIComponent(scene.id))}>
        <Phone weight="fill" size={19}/> Позвонить
      </button>
    </header>
    <div ref={scroller} className={"dialogue-log" + (start ? " first" : "")} role="log" aria-label="Переписка">
      {start && <div className="dialogue-intro">
        <Character studio className="dialogue-friend" mascot={user.mascot || "parrot"} outfits={user.outfits}
          pose={recording ? "listen" : busy ? "think" : "wave"} talking={talking}/>
        <p>{scene.blurb}</p>
        {free && scene.local_only && <small className="offline-practice">Без ИИ · Яппо задаёт короткие вопросы</small>}
      </div>}
      {messages.map((item, index) => item.role === "user"
        ? <p className="mine" key={index}>{item.text}</p>
        : <div className="theirs" key={index}>
          <button type="button" aria-label={playing === index ? "Остановить озвучку" : "Послушать фразу"}
            aria-pressed={playing === index} disabled={!!recording} onClick={() => replay(index)}><SpeakerHigh size={23}/></button>
          <div lang={language}>{item.text}</div>
        </div>)}
      {!busy && meaning && <details key={messages.length + ":" + meaning} className="dialogue-translate"><summary>Перевод</summary>{meaning}</details>}
      {busy === "reply" && <><p className="mine">{draft.trim()}</p><p className="waiting">Готовлю ответ…</p></>}
      {!busy && correction && <section className="coaching">
        <b>{source === "llm" ? "Поправка" : "Образец ответа"}</b>
        {correction.was && <p>{source === "llm" ? <s>{correction.was}</s> : correction.was}</p>}
        <p>{correction.fixed}</p><small>{correction.note_ru}</small>
      </section>}
      {hint && !busy && <section className="coaching"><b>Подсказка</b><p>{hint}</p></section>}
    </div>
    <footer>
      {status && <div className="draft-status" role="status">{status}
        {limited && <button onClick={() => navigate("/premium")}>О Premium</button>}</div>}
      <div className="dialogue-tools">
        <select aria-label="Что тренируем" value={focus} disabled={locked}
          onChange={event => change({ focus: event.target.value, hint:"" })}>
          <option value="dialogue">Диалог</option><option value="grammar">Грамматика</option>
          <option value="words">Словарь</option><option value="writing">Письмо</option>
        </select>
        <button disabled={locked} onClick={() => hint ? change({hint:""}) : send("hint")}>
          <Lightbulb size={18}/>{busy === "hint" ? "Ищу…" : hint ? "Скрыть подсказку" : "Подсказка"}
        </button>
      </div>
      <form className="compose" onSubmit={event => {event.preventDefault(); void send("reply");}}>
        <textarea autoComplete="off" autoCorrect="off" spellCheck={false} value={busy === "reply" ? "" : draft} ref={input} rows={1} placeholder={free && start ? "О чём поговорим?" : "Напиши ответ…"}
          readOnly={locked} maxLength={400} enterKeyHint="send" aria-label="Твой ответ" lang={language}
          onChange={e => change({draft:e.target.value, status:"", failedReply:false})}
          onKeyDown={e => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && e.keyCode !== 229) {
              e.preventDefault(); void send("reply");
            }
          }}/>
        <button type="submit" disabled={!draft.trim() || locked} aria-label="Отправить"><ArrowRight size={23}/></button>
      </form>
      {recording ? <div className="dictation" role="group" aria-label="Запись">
        <button onClick={mic.stop} disabled={recording.phase !== "listening"}>
          {recording.phase === "listening" ? <><span className="record-dot"/>Стоп · {clock(recording.ms)}
          {recording.level != null && <meter aria-label="Громкость" value={recording.level} max="1"/>}</>
            : recording.phase === "opening" ? "Включаю…" : "Распознаю…"}
        </button>
        <button onClick={mic.cancel}>Отменить</button>
      </div> : <div className="dictation">
        <button type="button" className="dictate" disabled={!!busy || draft.length >= 400}
          onClick={() => { if (user.consent_voice) void mic.begin(); else consent.current?.showModal(); }}>
          <Microphone size={21} weight="fill"/>Микрофон
        </button>
        <span>{source === "llm" ? "ИИ" : free && (source || scene.local_only) ? "Без ИИ" : source ? "Учебный режим" : user.mascot_name}
          <small>{left == null ? "Без лимита" : "Осталось " + left + " сообщ."}</small>
        </span>
      </div>}
    </footer>
    <dialog className="dialogue-panel" ref={sheet} aria-label="Тема разговора">
      <header><h2>Тема разговора</h2><button aria-label="Закрыть" onClick={() => sheet.current?.close()}><X size={20}/></button></header>
      {messages.length > 1 && <button className="restart-topic" onClick={() => {
        thread.restart();
        sheet.current?.close();
      }}>{free ? "Новый разговор" : "Начать эту тему заново"}<small>История этой темы очистится, черновик останется</small></button>}
      {scenes.map(item => <button key={item.id} data-topic={item.id} aria-pressed={scene.id === item.id} onClick={() => {
        sheet.current?.close(); if (scene.id !== item.id) choose(item.id);
      }}><b>{item.title || item.group}</b>{scene.id === item.id && <Check size={19}/>}<small>{item.blurb}{item.local_only && " · Без ИИ"}</small></button>)}
    </dialog>
    <dialog className="dialogue-panel" ref={consent} aria-label="Диктовка">
      <header><h2>Диктовка</h2><button aria-label="Закрыть" onClick={() => consent.current?.close()}><X size={20}/></button></header>
      <p>Для диктовки нужна обработка голоса. Запись начнётся только после повторного нажатия на микрофон. Текст можно исправить перед отправкой.</p>
      <button onClick={() => { consent.current?.close(); void send("consent"); }}>Разрешить обработку голоса</button>
      <button onClick={() => consent.current?.close()}>Продолжить текстом</button>
    </dialog>
  </main>;
}
