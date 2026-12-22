import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { Atmosphere, GoldButton } from "../components/World";
import { useApp } from "../state";
import type { User } from "../types";

export function ChestScreen() {
  const { setUser, notify } = useApp();
  const navigate = useNavigate();
  const [opened, setOpened] = useState(false);
  const [prize, setPrize] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<{ opened: boolean }>("/api/chest").then((data) => setOpened(data.opened)).catch((error: Error) => notify(error.message));
  }, []);

  async function open() {
    if (busy || opened) return;
    setBusy(true);
    try {
      const data = await api<{ coins: number; user: User }>("/api/chest", { method: "POST" });
      setUser(data.user);
      setPrize(data.coins);
      setOpened(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Atmosphere padNav={false}>
      <div className="min-h-dvh px-4 pb-8 pt-[max(16px,env(safe-area-inset-top))]">
        <button type="button" className="text-sm text-cream/70" onClick={() => navigate("/profile")}>← профиль</button>
        <h1 className="mt-2 font-display text-4xl">Сундук</h1>
        <p className="text-sm text-cream/70">Один раз в день. Внутри монеты для гардероба.</p>
        <div className="journey-prize mt-8">
          <img className={prize != null ? "chest-pop" : ""} src={opened ? "/journey/trunk-open.webp" : "/journey/trunk.webp"}
            alt={opened ? "Открытый сундук" : "Сундук с монетами"} />
        </div>
        {prize != null && <p role="status" className="mt-4 flex items-center justify-center gap-2 text-gold2">
          <img width="30" height="30" src="/journey/token.webp" alt="" />+{prize} монет
        </p>}
        <div className="mt-6">
          <GoldButton disabled={opened || busy} onClick={() => void open().catch((error: Error) => notify(error.message))}>
            {opened ? "Уже открыт сегодня" : busy ? "Открываем…" : "Открыть"}
          </GoldButton>
        </div>
      </div>
    </Atmosphere>
  );
}
