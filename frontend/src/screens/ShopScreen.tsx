import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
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
  souvenir?: string;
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
  const [params] = useSearchParams();
  const pin = params.get("pin");
  const [shop, setShop] = useState<Shop | null>(null);
  const [tab, setTab] = useState<Slot | "all" | "sets" | "mine" | "pins">(pin ? "pins" : "all");
  const [busy, setBusy] = useState("");
  const [previewId, setPreviewId] = useState("");
  const [previewError, setPreviewError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [retry, setRetry] = useState(0);
  const fitting = useRef<HTMLDialogElement>(null);
  const sending = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError("");
    api<Shop>("/api/shop", { signal: controller.signal }).then(setShop).catch(() => {
      if (!controller.signal.aborted) setLoadError("Не удалось открыть гардероб");
    });
    return () => controller.abort();
  }, [retry]);

  const byId = useMemo(() => new Map((shop?.items || []).map((item) => [item.id, item])), [shop]);
  if (!user) return null;
  const mascot = (user.mascot || "parrot") as MascotId;
  const equipped = shop?.equipped || ({} as Record<Slot, string>);
  const worn = SLOTS.map((slot) => equipped[slot.id]).filter(Boolean);
  const preview = byId.get(previewId);
  const tryOn = preview ? [...worn.filter(id => byId.get(id)?.slot !== preview.slot), preview.id] : worn;
  const items = (shop?.items || []).filter((item) => {
    if (tab === "mine") return item.owned;
    if (tab === "pins") return Boolean(item.souvenir);
    return !item.souvenir && (tab === "all" || item.slot === tab);
  });
  if (pin && tab === "pins") items.sort((a, b) => Number(b.souvenir === pin) - Number(a.souvenir === pin));
  const collected = items.filter(item => item.owned).length;

  function showPreview(id: string) {
    setPreviewError("");
    setPreviewId(id);
    fitting.current?.showModal();
  }

  async function act(path: string, body: object, key: string) {
    if (sending.current) return;
    sending.current = true;
    setPreviewError("");
    setBusy(key);
    try {
      const next = await api<Shop>(path, { method: "POST", body: JSON.stringify(body) });
      setShop(next);
      if (next.user) setUser(next.user);
      if (path.endsWith("equip")) fitting.current?.close();
      haptic("light");
    } catch (error) {
      haptic("error");
      const message = error instanceof Error ? error.message : "Не получилось";
      if (fitting.current?.open) setPreviewError(message);
      else notify(message);
    } finally {
      sending.current = false;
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

      <dialog ref={fitting} className="wr-preview" aria-label="Примерка" onClose={() => setPreviewId("")}>
        {preview && <>
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-display text-xl">{preview.name}</h2>
            <button type="button" aria-label="Закрыть примерку" className="p-3" onClick={() => fitting.current?.close()}><X size={20}/></button>
          </div>
          <div className="mx-auto h-56 w-56 max-w-full">
            <Companion studio mascot={mascot} pose="wave" outfits={tryOn} pet="grown" />
          </div>
          <p className="my-3 text-center">{preview.owned ? "В твоём гардеробе" : preview.blurb}</p>
          {previewError && <p role="alert">{previewError}</p>}
          {preview.equipped ? <button className="nw-ghost" onClick={() => fitting.current?.close()}>Уже надето</button>
            : preview.owned ? <button className="nw-go" disabled={Boolean(busy)} onClick={() => void act("/api/shop/equip", {item_id:preview.id}, preview.id)}>Надеть</button>
            : preview.souvenir ? null
            : preview.locked ? <button className="nw-gold" onClick={() => navigate("/premium")}>Узнать о Premium</button>
            : <button className="nw-gold" disabled={Boolean(busy) || (shop?.coins ?? 0) < preview.price}
                onClick={() => void act("/api/shop/buy", {item_id:preview.id}, preview.id)}>
                {(shop?.coins ?? 0) < preview.price ? `Нужно ещё ${preview.price - (shop?.coins ?? 0)} ★` : `Купить за ${preview.price} ★`}
              </button>}
          <button className="mt-3 w-full p-2 text-gold2" onClick={() => fitting.current?.close()}>Закрыть</button>
        </>}
      </dialog>
      <section className="wr-stage" aria-label="Примерочная">
        <div className="wr-mirror">
          <Companion studio mascot={mascot} pose="idle" outfits={worn} className="wr-parrot" />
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
        {[{ id: "all", label: "Вещи" }, { id: "mine", label: "Мои" }, { id: "pins", label: "Города" }, ...SLOTS, { id: "sets", label: "Наборы" }].map((item) => (
          <button key={item.id} type="button" className={`wr-tab ${tab === item.id ? "is-on" : ""}`} onClick={() => setTab(item.id as typeof tab)}>
            {item.label}
          </button>
        ))}
      </nav>

      {loadError && <p role="alert">{loadError} <button className="p-2 text-gold2 underline" onClick={() => setRetry(retry + 1)}>Ещё раз</button></p>}
      {shop && tab === "pins" && <p className="my-2 text-sm">Значки · {collected} из {items.length}. Пройди один раздел в городе, чтобы получить его значок.</p>}
      {shop && tab === "mine" && !items.length && <p className="mt-4 text-sm">Пока здесь пусто. Примерь вещи или пройди раздел на карте, чтобы получить первый значок.</p>}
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
          {!shop && !loadError && Array.from({ length: 4 }, (_, index) => <div key={index} className="wr-card is-ghost" />)}
          {items.map((item) => (
            <article key={item.id} className={`wr-card rarity-${item.rarity} ${item.equipped ? "is-worn" : ""}`}>
              <span className="wr-rarity">{item.souvenir ? "Сувенир" : RARITY[item.rarity]}</span>
              <button type="button" className="wr-thumb" aria-label={`Примерить · ${item.name}`} onClick={() => showPreview(item.id)}>
                <Companion mascot={mascot} pose="idle" outfit={item.id} />
              </button>
              <b className="wr-name">{item.name}</b>
              <p className="wr-blurb">{item.souvenir && item.owned ? "Значок получен" : item.blurb}</p>
              {item.equipped ? (
                <button type="button" className="wr-act is-worn" disabled={Boolean(busy)} onClick={() => void act("/api/shop/unequip", { slot: item.slot }, item.id)}>
                  <Check size={14} weight="bold" /> Надето
                </button>
              ) : item.owned ? (
                <button type="button" className="wr-act" disabled={Boolean(busy)} onClick={() => void act("/api/shop/equip", { item_id: item.id }, item.id)}>
                  Надеть
                </button>
              ) : item.souvenir ? (
                <button type="button" className="wr-act" onClick={() => showPreview(item.id)}>Примерить</button>
              ) : item.locked ? (
                <button type="button" className="wr-act is-locked" onClick={() => navigate("/premium")}>
                  <Lock size={14} weight="bold" /> Premium
                </button>
              ) : (
                <button type="button" className="wr-act is-buy" disabled={Boolean(busy)} onClick={() => showPreview(item.id)}>
                  Примерить · {item.price} ★
                </button>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
