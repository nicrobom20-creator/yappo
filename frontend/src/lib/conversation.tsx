import { createContext, useContext, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import type { ChatResult, Scene } from "../types";

// Only show free practice when the API supports it. A deep link into a
// lesson, or an active thread in the other tab, still takes precedence.
export function practiceTopics(scenes: Scene[]) {
  const free = scenes.find(scene => scene.id === "free");
  return free ? [free, ...scenes.filter(scene => scene.id !== free.id)] : scenes;
}

type Line = { role: "user" | "assistant"; text: string };
export type Thread = Pick<ChatResult, "correction" | "source"> & {
  messages: Line[];
  draft: string;
  callDraft: string;
  otherDraft?: string;
  failedReply?: boolean;
  focus: string;
  hint: string;
  status: string;
  translation?: string;
  limited: boolean;
  busy?: "reply" | "hint" | "consent";
};

// A server turn reserves quota before the tutor responds. The text request
// belongs to its thread, not the current screen. Never persist audio or text.
function createThread(opening?: string, free = false) {
  let snapshot: Thread = {
    messages: opening ? [{ role:"assistant", text:opening }] : [], draft:"", callDraft:"", focus:"dialogue",
    hint:"", correction:null, status:"", limited:false,
  };
  const subscribers = new Set<() => void>();
  function change(patch: Partial<Thread>) {
    snapshot = { ...snapshot, ...patch };
    subscribers.forEach(listener => listener());
  }
  return {
    request: null as AbortController | null,
    read: () => snapshot,
    subscribe(listener: () => void) {
      subscribers.add(listener);
      return () => { subscribers.delete(listener); };
    },
    change,
    restart() {
      if (!opening || snapshot.busy) return;
      change({messages:[{role:"assistant",text:opening}], hint:"", correction:null, source:undefined,
        translation:undefined, status:"", limited:false, failedReply:false});
    },
    append(text: string, result: Pick<ChatResult,"reply"|"correction"|"source"|"hint_ru"> & {translation?:string}, via: "chat"|"call") {
      // Only a completed pair enters the history. Never send or clear an unsent
      // text draft just because the learner finished a voice turn instead.
      const messages: Line[] = [...snapshot.messages.slice(-49), {role:"user", text}, {role:"assistant", text:result.reply}];
      // Free practice already labels the local mode. Keep the question visible,
      // and only show an extra coaching block when there is actual feedback.
      const hint = free && result.source !== "llm" ? "" : result.hint_ru || "";
      change({ messages, hint, correction:result.correction, source:result.source, failedReply:false,
        translation:result.translation, ...(via === "chat" ? { draft:"" } : {}) });
    },
  };
}

type Session = { lastScene: string; threads: Map<string, ReturnType<typeof createThread>>; dismissedShieldDay?: string };
const Practice = createContext<Session | null>(null);
export function PracticeSession({ children }: { children: ReactNode }) {
  // Keyed by account and language in App. Also unmounts on logout.
  const session = useRef<Session>({ lastScene:"", threads:new Map() });
  useLayoutEffect(() => {
    const { threads } = session.current;
    return () => {
      for (const thread of threads.values()) {
        thread.request?.abort();
        thread.request = null;
      }
    };
  }, []);
  return <Practice.Provider value={session.current}>{children}</Practice.Provider>;
}
export function usePracticeSession() {
  const session = useContext(Practice);
  if (!session) throw new Error("Missing practice session");
  return session;
}

export function useThread(scene?: Scene) {
  const { threads } = usePracticeSession();
  const [loading] = useState(() => createThread());
  let thread = scene && threads.get(scene.id);
  if (scene && !thread) {
    thread = createThread(scene.opening, scene.id === "free");
    threads.set(scene.id,thread);
  }
  const current = thread ?? loading;
  return { thread:current, state:useSyncExternalStore(current.subscribe,current.read) };
}
