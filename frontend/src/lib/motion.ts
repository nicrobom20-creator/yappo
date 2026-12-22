import { useSyncExternalStore } from "react";

const system = window.matchMedia("(prefers-reduced-motion: reduce)");
const key = "yappo_less_motion";
let local = false;
try { local = localStorage.getItem(key) === "1"; } catch { /* session only */ }

function subscribe(listener: () => void) {
  system.addEventListener?.("change", listener);
  window.addEventListener("yappo-motion", listener);
  return () => {
    system.removeEventListener?.("change", listener);
    window.removeEventListener("yappo-motion", listener);
  };
}

export function setLessMotion(enabled: boolean) {
  local = enabled;
  try { localStorage.setItem(key, enabled ? "1" : "0"); } catch { /* session only */ }
  window.dispatchEvent(new Event("yappo-motion"));
}

export function prefersReducedMotion() {
  return system.matches || local;
}

export function useMotionPreference() {
  const preference = useSyncExternalStore(subscribe, () => system.matches ? "system" : local ? "local" : "full");
  return { reduced: preference !== "full", system: preference === "system" };
}

export function markUnlock(fromId: string, toId: string | undefined) {
  sessionStorage.setItem("yappo_unlock", JSON.stringify({ from: fromId, to: toId || "" }));
}

export function takeUnlock(): { from: string; to: string } | null {
  const raw = sessionStorage.getItem("yappo_unlock");
  if (!raw) return null;
  sessionStorage.removeItem("yappo_unlock");
  try {
    const parsed = JSON.parse(raw) as { from?: string; to?: string };
    if (!parsed.from) return null;
    return { from: parsed.from, to: parsed.to || "" };
  } catch {
    return null;
  }
}
