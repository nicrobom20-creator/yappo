import { useSyncExternalStore } from "react";

// The same account can use different presentation settings on different devices.
function preference<T extends string>(key: string, values: readonly T[], fallback: T) {
  let value = fallback;
  const parse = (input: string | null) => values.find(item => item === input) ?? fallback;
  const listeners = new Set<() => void>();
  const notify = () => listeners.forEach(fn => fn());
  try { value = parse(localStorage.getItem(key)); } catch { /* private WebView */ }
  window.addEventListener("storage", event => {
    if (event.key !== key && event.key !== null) return;
    value = parse(event.newValue);
    notify();
  });
  const subscribe = (fn: () => void) => {
    listeners.add(fn);
    return () => { listeners.delete(fn); };
  };
  const get = () => value;
  return {
    get,
    useValue: () => useSyncExternalStore(subscribe, get),
    set(next: T) {
      value = parse(next);
      try { localStorage.setItem(key, value); } catch { /* keep the session setting */ }
      notify();
    },
  };
}

export const appearance = preference("yappo_style", ["world","minimal"] as const, "world");
export const englishVoice = preference("yappo_english_voice", ["en-GB","en-US"] as const, "en-GB");
export const speaker = preference("yappo_speaker", ["auto","female","male"] as const, "auto");
export const speechPace = preference("yappo_speech_pace", ["0.9","1","1.1"] as const, "1");
export const useMinimal = () => appearance.useValue() === "minimal";
