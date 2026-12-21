import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, api } from "../api";
import { CallFace } from "../components/CallFace";
import { GoldButton, MicButton } from "../components/World";
import { clock, speakAloud, startCapture, stopSpeech, type Capture } from "../lib/speech";
import { useApp } from "../state";
import type { MascotId, Scene, User } from "../types";

const VOICE: Record<string, string> = {
  en: "en-GB",
  fr: "fr-FR",
  es: "es-ES",
  de: "de-DE",
  zh: "zh-CN",
};

const OPENING: Record<string, string> = {
  en: "Hello! What can I get you?",
  fr: "Bonjour ! Qu'est-ce que je vous sers ?",
  es: "¡Hola! ¿Qué te pongo?",
  de: "Hallo! Was darf's sein?",
  zh: "你好！想喝点什么？",
};

interface Line {
  role: "user" | "assistant";
  text: string;
}

interface CallResult {
  reply: string;
  hint_ru?: string;
  call_seconds: number;
  call_limit: number | null;
  user?: User;
}

export function CallScreen() {
  const { user, notify, setUser } = useApp();
  const navigate = useNavigate();
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [sceneId, setSceneId] = useState("cafe");
  const [lines, setLines] = useState<Line[]>([]);
  const [draft, setDraft] = useState("");
  const [listening, setListening] = useState(false);
  const [micNote, setMicNote] = useState("");
  const liveCapture = useRef<Capture | null>(null);
  const [busy, setBusy] = useState(false);
  const [left, setLeft] = useState<number | null>(null);
  const [hint, setHint] = useState("");
  const history = useRef<Line[]>([]);
  const mascot = (user?.mascot || "parrot") as MascotId;
  const voice = VOICE[user?.language || "en"] || "en-GB";
  const language = user?.language || "en";

  useEffect(() => {
    const local = OPENING[language] || OPENING.en;
    const first: Line = { role: "assistant", text: local };
    history.current = [first];
    setLines([first]);
    void speakAloud(local, voice);
    let live = true;
    api<{ scenes: Scene[] }>("/api/scenes").then((data) => {
      if (!live) return;
      setScenes(data.scenes);
      const opening = data.scenes[0];
      if (opening) setSceneId(opening.id);
    }).catch(() => {});
    api<CallResult>("/api/call", {
      method: "POST",
      body: JSON.stringify({ scene: "cafe", text: "", history: [] }),
    }).then((result) => {
      if (!live) return;
      setLeft(result.call_limit == null ? null : Math.max(0, result.call_limit - result.call_seconds));
      if (result.user) setUser(result.user);
    }).catch(() => {});
    return () => {
      live = false;
      liveCapture.current?.stop();
      liveCapture.current = null;
      stopSpeech();
    };
  }, [language, voice, setUser]);

  if (!user) return null;

  function remember(line: Line) {
    history.current = [...history.current, line].slice(-8);
    setLines(history.current);
  }

  async function replyTo(text: string) {
    const heard = text.trim();
    if (!heard || busy) return;
    remember({ role: "user", text: heard });
    setDraft("");
    setBusy(true);
    setHint("");
    try {
      const result = await api<CallResult>("/api/call", {
        method: "POST",
        body: JSON.stringify({ scene: sceneId, text: heard, history: history.current.slice(0, -1) }),
      });
      setLeft(result.call_limit == null ? null : Math.max(0, result.call_limit - result.call_seconds));
      if (result.user) setUser(result.user);
      if (result.hint_ru) setHint(result.hint_ru);
      const said = result.reply || "Sorry, once more?";
      remember({ role: "assistant", text: said });
      void speakAloud(said, voice);
    } catch (error) {
      if (error instanceof ApiError && error.status === 429) setLeft(0);
      const message = error instanceof ApiError || error instanceof Error ? error.message : "Звонок оборвался";
      notify(message);
    } finally {
      setBusy(false);
    }
  }

  async function talk() {
    if (busy) return;
    if (listening && liveCapture.current) {
      liveCapture.current.stop();
      return;
    }
    setListening(true);
    setMicNote("Включаю микрофон…");
    const capture = startCapture(voice, (ms) => {
      setMicNote(`Говори. Запись ${clock(ms)}. Остановится сама, когда замолчишь.`);
    });
    liveCapture.current = capture;
    try {
      const text = await capture.result;
      liveCapture.current = null;
      setListening(false);
      setMicNote("");
      if (!text.trim()) {
        notify("Не разобрал. Скажи ещё раз.");
        return;
      }
      await replyTo(text);
    } catch (error) {
      liveCapture.current = null;
      setListening(false);
      setMicNote("");
      if (error instanceof Error && error.message === "abort") return;
      notify(error instanceof Error ? error.message : "Микрофон не ответил. Попробуй ещё раз.");
    }
  }

  const minutes = left == null ? null : Math.ceil(left / 60);
  const last = lines[lines.length - 1];

  return (
    <div className="relative min-h-dvh bg-ink px-4 pb-8 pt-[max(16px,env(safe-area-inset-top))]">
      <button type="button" className="text-sm text-cream/70" onClick={() => navigate("/chat")}>← разговор</button>
      <div className="mt-2 flex items-end justify-between gap-3">
        <h1 className="font-display text-4xl">Позвонить</h1>
        <div className="text-right text-xs text-cream/70">
          {minutes == null ? (
            user.premium ? "Premium · без лимита" : "3 минуты в день"
          ) : minutes > 0 ? (
            `ещё ${minutes} мин`
          ) : (
            <button type="button" className="text-gold2 underline" onClick={() => navigate("/premium")}>
              Минуты кончились. Купить Premium
            </button>
          )}
        </div>
      </div>
      {scenes.length > 0 && (
        <div className="mt-3 flex gap-2 overflow-x-auto">
          {scenes.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`choice-btn shrink-0 px-3 py-2 text-xs ${sceneId === item.id ? "choice-on" : ""}`}
              onClick={() => {
                setSceneId(item.id);
                const line = { role: "assistant" as const, text: item.opening };
                history.current = [line];
                setLines([line]);
                void speakAloud(item.opening, voice);
              }}
            >
              {item.title}
            </button>
          ))}
        </div>
      )}
      <div className="relative mx-auto mt-4 h-48 w-44">
        <CallFace mascot={mascot} talking={listening || busy} happy={!busy && last?.role === "assistant"} />
      </div>
      {last && (
        <div className="glass mt-4 w-full p-4 text-left">
          <button type="button" className="text-left" onClick={() => void speakAloud(last.text, voice)}>
            <div className="text-[11px] text-gold2">{last.role === "assistant" ? "▶ спутник" : "ты"}</div>
            <div className="mt-1 font-display text-2xl leading-tight">{last.text}</div>
          </button>
          <button type="button" className="mt-2 text-xs text-gold2" onClick={() => void speakAloud(last.text, voice, 0.75)}>медленно</button>
          {hint && last.role === "assistant" && <div className="mt-2 text-sm text-cream/70">{hint}</div>}
        </div>
      )}
      <div className="mt-4 flex flex-col items-center">
        <MicButton live={listening} onClick={() => void talk()} />
        <p className="mt-2 text-center text-xs text-cream/60">
          {listening ? micNote : busy ? "Отвечает…" : "Скажи фразу на языке урока"}
        </p>
      </div>
      <form className="mt-4 grid gap-2" onSubmit={(event) => { event.preventDefault(); void replyTo(draft); }}>
        <label className="text-xs text-cream/60" htmlFor="call-line">Или напиши</label>
        <input
          id="call-line"
          name="reply"
          className="field"
          value={draft}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          enterKeyHint="send"
          onChange={(event) => setDraft(event.target.value)}
        />
        <GoldButton type="submit" disabled={!draft.trim() || busy}>Ответить</GoldButton>
      </form>
    </div>
  );
}
