import { useLayoutEffect, useRef, useState } from "react";
import { haptic } from "../api";
import { startCapture, type Capture } from "./speech";

type Meter = { phase: "opening" | "listening" | "processing"; ms: number; level?: number };

// Share the lesson recorder and its cancellation semantics, never the chat send action.
export function useDictation(language: string, insert: (phrase: string) => void, report: (msg: string) => void) {
  const active = useRef<Capture | null>(null);
  const [meter, setMeter] = useState<Meter>();
  function cancel() {
    active.current?.cancel();
    active.current = null;
    setMeter(undefined);
  }
  useLayoutEffect(() => () => {
    active.current?.cancel();
    active.current = null;
  }, [language]);

  async function begin() {
    if (active.current) return;
    haptic("light");
    report("");
    setMeter({ phase: "opening", ms: 0 });
    const capture = startCapture(language,
      (ms, level) => setMeter({ phase: "listening", ms, level }),
      () => setMeter({ phase: "processing", ms: 0 }));
    active.current = capture;
    try {
      const phrase = (await capture.result).trim();
      if (active.current !== capture) return;
      if (phrase) insert(phrase);
      else report("Не расслышал. Попробуй ещё раз или напиши ответ.");
    } catch (reason) {
      if (active.current !== capture) return;
      if (reason instanceof Error && (reason.message === "abort" || reason.name === "AbortError")) return;
      report(reason instanceof Error && /[А-я]/.test(reason.message)
        ? reason.message : "Не удалось записать голос. Проверь доступ к микрофону.");
    } finally {
      if (active.current === capture) {
        active.current = null;
        setMeter(undefined);
      }
    }
  }
  return { begin, cancel, stop: () => active.current?.stop(), meter };
}
