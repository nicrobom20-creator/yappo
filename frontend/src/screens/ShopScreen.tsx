import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, haptic } from "../api";
import { Companion } from "../components/Companion";
import { ArrowLeft, Check, Coins, Gift, Lightning, Lock, X } from "../components/icons";
import { useApp } from "../state";
import type { MascotId, User } from "../types";

type Slot = "head" | "face" | "neck" | "body" | "accessory";
type Rarity = "common" | "rare" | "epic" | "legendary";

interface ShopItem {
  id: string;
  name: string;
  price: number;
  premium: boolean;
  blurb: string;
  owned: boolean;
  equipped: boolean;
  locked: boolean;
  slot: Slot;
  rarity: Rarity;
  set: string | null;
}

interface Boost {
  id: string;
  name: string;
  price: number;
  blurb: string;
  owned: number;
}

interface WardrobeSet {
  id: string;
  name: string;
  items: string[];
  owned_count: number;
  total: number;
  bonus_coins: number;
  claimed: boolean;
}

interface Shop {
  coins: number;
  equipped: Record<Slot, string>;
  premium: boolean;
  items: ShopItem[];
  sets?: WardrobeSet[];
  boosts?: Boost[];
  user?: User;
}

const SLOTS: { id: Slot; label: string }[] = [
  { id: "head", label: "Голова" },
  { id: "face", label: "Лицо" },
  { id: "neck", label: "Шея" },
  { id: "body", label: "Тело" },
  { id: "accessory", label: "Аксессуар" },
];
const RARITY: Record<Rarity, string> = { common: "Обычная", rare: "Редкая", epic: "Эпическая", legendary: "Легендарная" };

export function ShopScreen() {
  const { user, setUser, notify } = useApp();
  const navigate = useNavigate();
  const [shop, setShop] = useState<Shop | null>(null);
  const [tab, setTab] = useState<Slot | "all" | "sets">("all");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    api<Shop>("/api/shop").then(setShop).catch((error: Error) => notify(error.message));
  }, []);

  const byId = useMemo(() => new Map((shop?.items || []).map((item) => [item.id, item])), [shop]);
  if (!user) return null;
  const mascot = (user.mascot || "parrot") as MascotId;
  const equipped = shop?.equipped || ({} as Record<Slot, string>);
  const worn = SLOTS.map((slot) => equipped[slot.id]).filter(Boolean);
  const items = (shop?.items || []).filter((item) => tab === "all" || item.slot === tab);

  async function act(path: string, body: object, key: string) {
    setBusy(key);
    try {
      const next = await api<Shop>(path, { method: "POST", body: JSON.stringify(body) });
      setShop(next);
      if (next.user) setUser(next.user);
      haptic("light");
    } catch (error) {
      haptic("error");
      notify(error instanceof Error ? error.message : "Не получилось");
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="wr-screen">
      <header className="wr-head">
        <button type="button" className="flat-pill is-icon" onClick={() => navigate(-1)} aria-label="Назад">
          <ArrowLeft size={20} weight="bold" />
        </button>
        <h1>Гардероб</h1>
        <span className="flat-pill is-sun" aria-label="Монеты"><Coins size={16} weight="fill" />{shop?.coins ?? user.coins}</span>
      </header>

      <section className="wr-stage" aria-label="Примерочная">
        <div className="wr-mirror">
          <Companion mascot={mascot} pose="idle" outfits={worn} className="wr-parrot" />
        </div>
        <ul className="wr-slots">
          {SLOTS.map((slot) => {
            const item = byId.get(equipped[slot.id]);
            return (
              <li key={slot.id}>
                <button type="button" className={`wr-slot ${item ? "is-on" : ""} ${tab === slot.id ? "is-picked" : ""}`} onClick={() => setTab(slot.id)}>
                  <span className="wr-slot-name">{slot.label}</span>
                  <b>{item ? item.name : "пусто"}</b>
                </button>
                {item && (
                  <button
                    type="button"
                    className="wr-slot-off"
                    aria-label={`Снять: ${item.name}`}
                    disabled={Boolean(busy)}
                    onClick={() => void act("/api/shop/unequip", { slot: slot.id }, "off-" + slot.id)}
                  >
                    <X size={11} weight="bold" />
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      <nav className="wr-tabs" aria-label="Разделы гардероба">
        {[{ id: "all", label: "Все" }, ...SLOTS, { id: "sets", label: "Наборы" }].map((item) => (
          <button key={item.id} type="button" className={`wr-tab ${tab === item.id ? "is-on" : ""}`} onClick={() => setTab(item.id as typeof tab)}>
            {item.label}
          </button>
        ))}
      </nav>

      {tab === "sets" ? (
        <div className="wr-sets">
          {(shop?.sets || []).map((set) => {
            const ready = set.owned_count >= set.total && !set.claimed;
            return (
              <article key={set.id} className="flat-card wr-set">
                <div className="wr-set-head">
                  <div>
                    <p className="flat-kicker">Набор</p>
                    <h2>{set.name}</h2>
                  </div>
                  <span className="wr-set-bonus"><Coins size={15} weight="fill" />+{set.bonus_coins}</span>
                </div>
                <div className="wr-set-items">
                  {set.items.map((id) => {
                    const item = byId.get(id);
                    return (
                      <span key={id} className={`wr-set-piece ${item?.owned ? "is-owned" : ""}`}>
                        {item?.owned ? <Check size={13} weight="bold" /> : <Lock size={13} weight="bold" />}
                        {item?.name || id}
                      </span>
                    );
                  })}
                </div>
                <div className="wr-meter"><span style={{ width: `${(set.owned_count / Math.max(1, set.total)) * 100}%` }} /></div>
                {set.claimed ? (
                  <p className="wr-set-note">Бонус получен</p>
                ) : (
                  <button
                    type="button"
                    className="flat-btn is-sun w-full"
                    disabled={!ready || Boolean(busy)}
                    onClick={() => void act(`/api/shop/sets/${set.id}/claim`, {}, "set-" + set.id)}
                  >
                    <Gift size={17} weight="fill" />
                    {ready ? "Забрать бонус" : `${set.owned_count} из ${set.total}`}
                  </button>
                )}
              </article>
            );
          })}
          {shop?.boosts && shop.boosts.length > 0 && (
            <>
              <h2 className="wr-sub">Усиления</h2>
              {shop.boosts.map((boost) => (
                <article key={boost.id} className="flat-card wr-boost">
                  <span className="wr-boost-ic"><Lightning size={20} weight="fill" /></span>
                  <div className="min-w-0 flex-1">
                    <b>{boost.name}</b>
                    <p>{boost.blurb} · есть {boost.owned}</p>
                  </div>
                  <button type="button" className="flat-pill is-sun" disabled={Boolean(busy)} onClick={() => void act("/api/shop/boost", { item_id: boost.id }, "boost-" + boost.id)}>
                    <Coins size={14} weight="fill" />{boost.price}
                  </button>
                </article>
              ))}
            </>
          )}
        </div>
      ) : (
        <div className="wr-grid">
          {!shop && Array.from({ length: 4 }, (_, index) => <div key={index} className="wr-card is-ghost" />)}
          {items.map((item) => (
            <article key={item.id} className={`wr-card rarity-${item.rarity} ${item.equipped ? "is-worn" : ""}`}>
              <span className="wr-rarity">{RARITY[item.rarity]}</span>
              <div className="wr-thumb">
                <Companion mascot={mascot} pose="idle" outfit={item.id} />
              </div>
              <b className="wr-name">{item.name}</b>
              <p className="wr-blurb">{item.blurb}</p>
              {item.equipped ? (
                <button type="button" className="wr-act is-worn" disabled={Boolean(busy)} onClick={() => void act("/api/shop/unequip", { slot: item.slot }, item.id)}>
                  <Check size={14} weight="bold" /> Надето
                </button>
              ) : item.owned ? (
                <button type="button" className="wr-act" disabled={Boolean(busy)} onClick={() => void act("/api/shop/equip", { item_id: item.id }, item.id)}>
                  Надеть
                </button>
              ) : item.locked ? (
                <button type="button" className="wr-act is-locked" onClick={() => navigate("/premium")}>
                  <Lock size={14} weight="bold" /> Premium
                </button>
              ) : (
                <button type="button" className="wr-act is-buy" disabled={Boolean(busy) || (shop?.coins ?? 0) < item.price} onClick={() => void act("/api/shop/buy", { item_id: item.id }, item.id)}>
                  <Coins size={14} weight="fill" /> {item.price}
                </button>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
