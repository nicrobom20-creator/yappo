import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, haptic } from "../api";
import { Companion } from "../components/Companion";
import { LondonWings } from "../components/LondonWings";
import { ArrowLeft, Check, Coins, Gift, Lightning, Lock, X } from "../components/icons";
import { useApp } from "../state";
import type { MascotId, User } from "../types";
import "./wardrobe.css";

type Slot = "head" | "face" | "neck" | "body" | "accessory";
type Rarity = "common" | "rare" | "epic" | "legendary";

interface ShopItem {
  id: string;
  name: string;
  price: number;
  premium: boolean;
  promo?: boolean;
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
const TRIP_PIN = "london-trip";
const WINGS_ID = "pin-" + TRIP_PIN;

const coinCount = new Intl.NumberFormat("ru-RU");
const coinPlural = new Intl.PluralRules("ru-RU");
function coins(value: number) {
  const form = coinPlural.select(value);
  return `${coinCount.format(value)} ${form === "one" ? "монета" : form === "few" ? "монеты" : "монет"}`;
}

export function ShopScreen() {
  const { user, setUser, notify } = useApp();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const pin = params.get("pin");
  const [shop, setShop] = useState<Shop | null>(null);
  const [tab, setTab] = useState<Slot | "all" | "sets" | "mine" | "pins">(pin ? "pins" : "all");
  const [busy, setBusy] = useState("");
  const [previewId, setPreviewId] = useState("");
  const [current, setCurrent] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [retry, setRetry] = useState(0);
  const fitting = useRef<HTMLDialogElement>(null);
  const tabs = useRef<HTMLElement>(null);
  const sending = useRef(false);
  const tripPreviewShown = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError("");
    api<Shop>("/api/shop", { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setShop(data);
    }).catch(() => {
      if (!controller.signal.aborted) setLoadError("Не удалось открыть гардероб");
    });
    return () => controller.abort();
  }, [retry]);

  useLayoutEffect(() => {
    const dialog = fitting.current;
    if (previewId && dialog && !dialog.open) {
      dialog.showModal();
      dialog.scrollTop = 0;
    }
  }, [previewId]);

  // A slot beside the mirror can select a filter outside the visible strip.
  useLayoutEffect(() => {
    const bar = tabs.current;
    const active = bar?.querySelector<HTMLButtonElement>(".is-on");
    if (bar && active) bar.scrollLeft = active.matches(":nth-child(-n+4)")
      ? 0 : active.offsetLeft - (bar.clientWidth - active.offsetWidth) / 2;
  }, [tab]);

  const byId = useMemo(() => new Map((shop?.items || []).map((item) => [item.id, item])), [shop]);
  const hasWings = byId.get(WINGS_ID)?.souvenir === TRIP_PIN;
  useLayoutEffect(() => {
    if (pin !== TRIP_PIN) {
      tripPreviewShown.current = false;
      return;
    }
    // A catalogue refresh after equipping must not reopen the fitting room.
    if (!user || !hasWings || tripPreviewShown.current) return;
    tripPreviewShown.current = true;
    setTab("pins");
    showPreview(WINGS_ID);
  }, [pin, hasWings, user]);

  if (!user) return null;
  const mascot = (user.mascot || "parrot") as MascotId;
  const equipped = shop?.equipped || ({} as Record<Slot, string>);
  const worn = SLOTS.map((slot) => equipped[slot.id]).filter(Boolean);
  const preview = byId.get(previewId);
  const english = user.language === "en";
  const wingsHint = english
    ? "Пройди 3 остановки в Лондоне на английском и получи значок бесплатно."
    : "Выбери английский в настройках и пройди 3 остановки в Лондоне.";
  const unearnedWings = preview?.id === WINGS_ID && !preview.owned;
  const emptySlotLabel = preview?.id === WINGS_ID ? "Значок за 3 штампа" : "Ничего снимать не нужно";
  const previous = preview && byId.get(equipped[preview.slot]);
  const tryOn = SLOTS.map(slot => preview?.slot === slot.id ? preview.id : equipped[slot.id]).filter(Boolean);
  const changes = preview ? [
    { label: previous ? `Надето · ${previous.name}` : "Без этой вещи", detail: previous?.blurb || "Остальной образ не изменится." },
    { label: preview.equipped ? "Уже надето" : previous ? `${previous.name} → ${preview.name}` : emptySlotLabel,
      detail: preview.owned ? "В твоём гардеробе" : unearnedWings ? wingsHint : preview.blurb },
  ] : [];
  const balance = shop?.coins ?? user.coins;
  const price = preview?.price ?? 0;
  const items = (shop?.items || []).filter((item) => {
    if (tab === "mine") return item.owned;
    if (tab === "pins") return Boolean(item.souvenir);
    return !item.souvenir && (tab === "all" || item.slot === tab);
  });
  if (pin && tab === "pins") items.sort((a, b) => Number(b.souvenir === pin) - Number(a.souvenir === pin));
  const collected = items.filter(item => item.owned).length;

  function back() {
    if (window.history.state?.idx > 0) navigate(-1);
    else navigate(pin === TRIP_PIN ? "/journal" : "/", { replace: true });
  }

  function showPreview(id: string) {
    if (sending.current) return;
    setPreviewError("");
    setCurrent(false);
    setPreviewId(id);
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
    <main className="wr-screen wardrobe">
      <header className="wr-head">
        <button type="button" className="journey-round" onClick={back} aria-label="Назад">
          <ArrowLeft size={20} weight="bold" />
        </button>
        <h1>Гардероб</h1>
        <span className="wr-balance" role="status" aria-live="polite">
          <Coins size={19} weight="fill" aria-hidden/>
          <span aria-hidden>{coinCount.format(balance)}</span>
          <span className="sr-only">Игровой баланс · {coins(balance)}</span>
        </span>
      </header>

      <dialog ref={fitting} className="wr-preview" aria-label="Примерка" aria-describedby="wr-item wr-change"
        onClose={() => setPreviewId("")}>
        {preview && <>
          <div className="wr-preview-head">
            <h2 id="wr-item">{preview.name}</h2>
            <button type="button" aria-label="Закрыть примерку" onClick={() => fitting.current?.close()}><X size={21}/></button>
          </div>
          <div className="wr-fit-stage">
            <Companion studio mascot={mascot} pose="idle" outfits={current ? worn : tryOn} pet="grown" />
          </div>
          {!preview.equipped && <div className="wr-compare" role="group" aria-label="Сравнить образы">
            <button type="button" aria-pressed={current} onClick={() => setCurrent(true)}>Сейчас</button>
            <button type="button" aria-pressed={!current} onClick={() => setCurrent(false)}>Примерка</button>
          </div>}
          <div className="wr-details" id="wr-change" aria-live="polite">
            {changes.map(({label, detail}, i) => <div key={i} aria-hidden={current !== (i === 0)}>
              <p>{label}</p><p>{detail}</p>
            </div>)}
          </div>
          {previewError && <p className="wr-error" role="alert">{previewError}</p>}
          <div className="wr-confirm" aria-busy={Boolean(busy)}>
            {!preview.owned && !preview.promo && !preview.souvenir && <p className="wr-price-line">
              <Coins size={17} weight="fill" aria-hidden/>
              {balance < price || preview.locked ? `Цена · ${coins(price)}` : `Баланс · ${coins(balance)}`}
            </p>}
            {unearnedWings && !current ?
                <button type="button" className="nw-go" onClick={() => navigate(english ? "/trip" : "/settings#language", { replace: pin === TRIP_PIN })}>
                  {english ? "К поездке по Лондону" : "Выбрать язык"}
                </button>
              : current || preview.equipped || (preview.souvenir && !preview.owned) ?
                <button className="nw-ghost" onClick={() => fitting.current?.close()}>Закрыть</button>
              : preview.owned ? <button className="nw-go" disabled={Boolean(busy)} onClick={() => void act("/api/shop/equip", {item_id:preview.id}, preview.id)}>Надеть</button>
              : preview.promo ? <button className="nw-go" onClick={() => navigate("/profile#promo")}>Ввести промокод в профиле</button>
              : preview.locked ? <button className="nw-gold" onClick={() => navigate("/premium")}>Узнать о Premium</button>
              : <button className="nw-gold" disabled={Boolean(busy) || balance < price}
                  onClick={() => void act("/api/shop/buy", {item_id:preview.id}, preview.id)}>
                  {busy ? "Покупка…" : balance < price ? `Нужно ещё ${coins(price - balance)}` : `Купить за ${coins(price)}`}
                </button>}
          </div>
        </>}
      </dialog>
      <section className="wr-stage" aria-label="Примерочная">
        <div className="wr-mirror">
          <Companion studio mascot={mascot} pose="idle" outfits={worn} pet="grown" className="wr-parrot" />
        </div>
        <ul className="wr-slots">
          {SLOTS.map((slot) => {
            const item = byId.get(equipped[slot.id]);
            return (
              <li key={slot.id}>
                <button type="button" aria-pressed={tab === slot.id} className={`wr-slot ${item ? "is-on" : ""} ${tab === slot.id ? "is-picked" : ""}`} onClick={() => setTab(slot.id)}>
                  <span className="wr-slot-name">{slot.label}</span>
                  {item && <b>{item.name}</b>}
                </button>
                {item && (
                  <button
                    type="button"
                    className="wr-slot-off"
                    aria-label={`Снять с персонажа · ${item.name}`}
                    disabled={Boolean(busy)}
                    onClick={() => void act("/api/shop/unequip", { slot: slot.id }, "off-" + slot.id)}
                  >
                    <X size={16} weight="bold" />
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      <nav ref={tabs} className="wr-tabs" aria-label="Разделы гардероба">
        {[{ id: "all", label: "Вещи" }, { id: "mine", label: "Мои" }, { id: "pins", label: "Города" }, { id: "sets", label: "Наборы" }, ...SLOTS].map((item) => (
          <button key={item.id} type="button" aria-pressed={tab === item.id} className={`wr-tab ${tab === item.id ? "is-on" : ""}`} onClick={() => setTab(item.id as typeof tab)}>
            {item.label}
          </button>
        ))}
      </nav>

      {!shop && !loadError && <p className="sr-only" role="status">Загружаю гардероб…</p>}
      {loadError && <p role="alert">{loadError} <button className="p-2 text-gold2 underline" onClick={() => setRetry(retry + 1)}>Ещё раз</button></p>}
      {shop && tab === "pins" && <p className="my-2 text-sm">Значки · {collected} из {items.length}. Нажми на значок, чтобы примерить его.</p>}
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
                  <span className="wr-set-bonus"><Coins size={15} weight="fill" aria-hidden/>+{coins(set.bonus_coins)}</span>
                </div>
                <div className="wr-set-items">
                  {set.items.map((id) => {
                    const item = byId.get(id);
                    return (
                      <button type="button" key={id} disabled={!item || Boolean(busy)} onClick={() => showPreview(id)}
                        aria-label={`Примерить · ${item?.name || id} · ${item?.owned ? "в гардеробе" : "не получено"}`}
                        className={`wr-set-piece ${item?.owned ? "is-owned" : ""}`}>
                        {item?.owned ? <Check size={13} weight="bold" /> : <Lock size={13} weight="bold" />}
                        {item?.name || id}
                      </button>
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
                  <button type="button" className="flat-pill is-sun" aria-label={`Купить «${boost.name}» за ${coins(boost.price)}`} disabled={Boolean(busy)} onClick={() => void act("/api/shop/boost", { item_id: boost.id }, "boost-" + boost.id)}>
                    <Coins size={16} weight="fill" aria-hidden/>{coins(boost.price)}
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
              <span className="wr-rarity">{item.id === WINGS_ID ? "За поездку" : item.souvenir ? "Сувенир" : RARITY[item.rarity]}</span>
              <button type="button" className="wr-thumb" disabled={Boolean(busy)} aria-haspopup="dialog" aria-label={`Примерить · ${item.name}`} onClick={() => showPreview(item.id)}>
                {item.id === WINGS_ID ? <LondonWings className="wr-wings"/> : <Companion mascot={mascot} pose="idle" outfit={item.id} pet="grown" />}
              </button>
              <b className="wr-name">{item.name}</b>
              <p className="wr-blurb">{item.souvenir && item.owned ? "Значок получен" : item.id === WINGS_ID ? wingsHint : item.blurb}</p>
              {!item.owned && !item.souvenir && !item.promo && <span className="wr-price">
                <Coins size={16} weight="fill" aria-hidden/>{coins(item.price)}
              </span>}
              {item.equipped ? (
                <button type="button" className="wr-act is-worn" aria-label={`Снять · ${item.name}`} disabled={Boolean(busy)} onClick={() => void act("/api/shop/unequip", { slot: item.slot }, item.id)}>
                  <X size={15} weight="bold" /> Снять
                </button>
              ) : item.owned ? (
                <button type="button" className="wr-act" aria-label={`Надеть · ${item.name}`} disabled={Boolean(busy)} onClick={() => void act("/api/shop/equip", { item_id: item.id }, item.id)}>
                  Надеть
                </button>
              ) : item.souvenir || item.promo ? (
                <button type="button" className="wr-act" aria-haspopup="dialog" disabled={Boolean(busy)} aria-label={`${item.promo ? "Промокод" : "Примерить"} · ${item.name} · условия получения`}
                  onClick={() => showPreview(item.id)}>{item.promo ? "Промокод" : "Примерить"}</button>
              ) : item.locked ? (
                <button type="button" className="wr-act is-locked" aria-label={`Premium · ${item.name}`} onClick={() => navigate("/premium")}>
                  <Lock size={14} weight="bold" /> Premium
                </button>
              ) : (
                <button type="button" className="wr-act is-buy" aria-haspopup="dialog" disabled={Boolean(busy)}
                  aria-label={`Примерить · ${item.name} · ${coins(item.price)}`} onClick={() => showPreview(item.id)}>
                  Примерить
                </button>
              )}
            </article>
          ))}
        </div>
      )}
    </main>
  );
}
