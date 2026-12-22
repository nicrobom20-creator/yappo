import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, ApiError, deviceId, OPEN_IN_BOT, readInitData, readStartParam, syncBilling } from "./api";
import type { PublicConfig, User } from "./types";

interface AppState {
  ready: boolean;
  error: string;
  config: PublicConfig | null;
  user: User | null;
  toast: string;
  setUser: React.Dispatch<React.SetStateAction<User | null>>;
  notify: (message: string) => void;
  refresh: () => Promise<void>;
  boot: () => Promise<void>;
}

const Ctx = createContext<AppState | null>(null);

export function AppStateProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [config, setConfig] = useState<PublicConfig | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [toast, setToast] = useState("");

  const toastTimer = useRef<number>();
  useEffect(() => () => window.clearTimeout(toastTimer.current), []);

  function notify(message: string) {
    window.clearTimeout(toastTimer.current);
    setToast(message);
    toastTimer.current = window.setTimeout(() => setToast(""), message.length > 60 ? 4500 : 2800);
  }

  useEffect(() => {
    const onNotice = (event: Event) => {
      const message = String((event as CustomEvent<string>).detail || "");
      if (message) notify(message);
    };
    window.addEventListener("yappo-notice", onNotice);
    return () => window.removeEventListener("yappo-notice", onNotice);
  }, []);

  async function boot() {
    setError("");
    try {
      const webApp = window.Telegram?.WebApp;
      webApp?.ready();
      webApp?.expand();
      const onAdmin = window.location.pathname.startsWith("/admin");
      webApp?.setHeaderColor?.(onAdmin ? "#07110c" : "#070a1c");
      webApp?.setBackgroundColor?.(onAdmin ? "#07110c" : "#070a1c");
      const pub = await api<PublicConfig>("/api/public");
      setConfig(pub);
      const initData = readInitData();
      const wantDemo = new URLSearchParams(window.location.search).get("demo") === "1";
      if (initData && onAdmin) {
        try {
          const auth = await api<{ token: string; user: User }>("/api/auth/admin", {
            method: "POST",
            body: JSON.stringify({ init_data: initData }),
          });
          localStorage.setItem("yappo_token", auth.token);
          setUser(auth.user);
        } catch (reason) {
          const message = reason instanceof ApiError ? reason.message : "Нет доступа";
          throw new Error(message || "Нет доступа");
        }
      } else if (initData) {
        try {
          const auth = await api<{ token: string; user: User }>("/api/auth/telegram", {
            method: "POST",
            body: JSON.stringify({ init_data: initData }),
          });
          localStorage.setItem("yappo_token", auth.token);
          setUser(await refreshBilling(auth.user));
        } catch {
          throw new Error(OPEN_IN_BOT);
        }
      } else if (localStorage.getItem("yappo_token")) {
        try {
          setUser(await refreshBilling(await api<User>("/api/me")));
        } catch (reason) {
          if (!(reason instanceof ApiError && reason.status === 401)) throw reason;
          localStorage.removeItem("yappo_token");
          if (wantDemo) await enterDemo(setUser);
          else setUser(null);
        }
      } else if (wantDemo) {
        await enterDemo(setUser);
      } else {
        setUser(null);
      }
      setReady(true);
    } catch (reason) {
      setUser(null);
      setError(reason instanceof Error && reason.message ? reason.message : OPEN_IN_BOT);
      setReady(true);
    }
  }

  async function refresh() {
    const next = await api<User>("/api/me");
    setUser(next);
  }

  useEffect(() => {
    // The standalone partner portal has its own authentication and never needs a learner session.
    if (/^\/partners(\/|$)/.test(window.location.pathname)) return;
    void boot();
  }, []);

  useEffect(() => {
    if (!user || user.is_guest || !readInitData()) return;
    let timer = 0;
    const run = () => {
      if (document.visibilityState === "hidden") return;
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        void syncBilling().then((result) => {
          if (result.user) setUser(result.user);
        }).catch(() => undefined);
      }, 400);
    };
    document.addEventListener("visibilitychange", run);
    const webApp = window.Telegram?.WebApp;
    webApp?.onEvent?.("activated", run);
    return () => {
      document.removeEventListener("visibilitychange", run);
      webApp?.offEvent?.("activated", run);
      window.clearTimeout(timer);
    };
  }, [user?.id, user?.is_guest]);

  const value = useMemo(
    () => ({ ready, error, config, user, toast, setUser, notify, refresh, boot }),
    [ready, error, config, user, toast],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

async function refreshBilling(user: User) {
  if (user.is_guest || !readInitData()) return user;
  try {
    const synced = await syncBilling();
    return synced.user || user;
  } catch {
    return user;
  }
}

async function enterDemo(setUser: (user: User) => void) {
  const auth = await api<{ token: string; user: User }>("/api/auth/demo", {
    method: "POST",
    body: JSON.stringify({ device_id: deviceId(), start_param: readStartParam() }),
  });
  localStorage.setItem("yappo_token", auth.token);
  let next = auth.user;
  if (!next.onboarded) {
    try {
      const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Moscow";
      next = await api<User>("/api/onboarding", {
        method: "POST",
        body: JSON.stringify({
          language: "en",
          mascot: "parrot",
          daily_goal: 15,
          reminder_time: "19:00",
          timezone: zone,
          english_level: "start",
          study_goal: "fun",
          languages: ["en"],
          placement_level: "start",
        }),
      });
    } catch {
      setUser(auth.user);
      return;
    }
  }
  setUser(next);
}

export function useApp() {
  const value = useContext(Ctx);
  if (!value) throw new Error("app state");
  return value;
}
