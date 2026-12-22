import { useSyncExternalStore } from "react";

// One audio channel. A cancelled clip must never stop the next character's speech.
const listeners = new Set<() => void>();
let active: AbortSignal | undefined;
export function lessonVoice(signal?: AbortSignal) {
  if (active === signal || signal?.aborted) return;
  active = signal;
  listeners.forEach(listener => listener());
}
function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
export function useLessonVoice() {
  return useSyncExternalStore(subscribe, () => Boolean(active));
}
