import { useMinimal } from "../lib/presentation";
import { MusicButton } from "./MusicControls";
import { useLessonVoice } from "../lib/lessonVoice";
import { ArrowRight, CaretDown, Check, Fire, Star } from "./icons";
import { Character } from "./Character";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { cityPhrases, italianRome } from "../lib/cityPhrases";
import { speakAloud, stopSpeech } from "../lib/speech";
import { haptic, showNotice } from "../api";
import type { WorldCity, WorldSection, WorldStop } from "../lib/world";
import type { User } from "../types";

const LAND: Record<string, string> = {
  en: "АНГЛИЯ",
  fr: "ФРАНЦИЯ",
  es: "ИСПАНИЯ",
  de: "ГЕРМАНИЯ",
  zh: "КИТАЙ",
  it: "ИТАЛИЯ",
};

const GREETING: Record<string, string> = {
  en: "Hello!", fr: "Salut !", de: "Hallo!", es: "¡Hola!", zh: "你好！", it: "Ciao!",
};

function MapCompanion({ user, talking }: { user: User; talking: boolean }) {
  const [pose, setPose] = useState<"wave" | "idle" | "celebrate">("wave");
  const greeting = pose === "celebrate";
  useEffect(() => {
    if (pose === "idle") return;
    const timeout = window.setTimeout(() => setPose("idle"), greeting ? 2200 : 2500);
    return () => window.clearTimeout(timeout);
  }, [pose, greeting]);
  return (
    <div className="map-guide">
      <Character studio outfits={user.outfits} className="nw-parrot" talking={talking}
        mascot={user.mascot || "parrot"} pose={pose} />
      <button className="greet-guide" type="button" aria-label="Поздороваться со спутником" onClick={() => {
        if (greeting) return;
        haptic("light");
        setPose("celebrate");
      }} />
      <span className="guide-hello" role="status">
        {greeting && <span lang={user.language}>{GREETING[user.language] || "Привет!"}</span>}
      </span>
    </div>
  );
}

export function NightMap({
  user,
  cities,
  city,
  section,
  bubble,
  onCity,
  onSection,
  onStart,
}: {
  user: User;
  cities: WorldCity[];
  city?: WorldCity;
  section: WorldSection | null;
  bubble: string;
  onCity: (city: WorldCity) => void;
  onSection: (id: string) => void;
  onStart: (stop: WorldStop) => void;
}) {
  const navigate = useNavigate();
  const talking = useLessonVoice();
  const minimal = useMinimal();
  const [shieldOpen, setShieldOpen] = useState(Boolean(user.home?.shield?.open));
  const artKey = city?.def.key || "london";
  const [broken, setBroken] = useState("");
  const art = broken === artKey ? "/art/london-720.webp"
    : artKey === "london" ? "/journey/street.webp" : `/art/${artKey}-720.webp`;
  const [choosing, setChoosing] = useState(false);
  const limit = user.usage?.lessons_limit;
  const used = user.usage?.lessons || 0;
  const left = limit == null ? null : Math.max(0, limit - used);
  const done = section?.doneStops || [];
  const current = section?.current || null;
  const locked = section?.locked[0];
  const ratio = section && section.total > 0 ? Math.round((section.done / section.total) * 100) : 0;
  const card = artKey === "rome" && user.language === "it" ? italianRome : cityPhrases[artKey];
  const land = card?.[0].toUpperCase() || LAND[user.language] || user.language_name;
  const [now, setNow] = useState(Date.now);
  const hour = new Date(now).getHours();
  const light = hour < 6 || hour >= 21 ? "night" : hour < 10 ? "morning" : hour < 17 ? "day" : "dusk";
  // Decorative city weather. No location or external weather requests.
  const rain = ["london","paris","edinburgh","hamburg"].includes(artKey) && new Date(now).getDay()%3===0;
  const cityTab = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    const tab = cityTab.current;
    const strip = tab?.parentElement;
    if (tab && strip) strip.scrollLeft = tab.offsetLeft - (strip.clientWidth - tab.offsetWidth) / 2;
    return () => stopSpeech();
  }, [artKey, choosing]);
  let time = "";
  try {
    if (card && city) time = new Intl.DateTimeFormat("ru-RU", {timeZone:city.def.tz, hour:"2-digit", minute:"2-digit"}).format(now);
  } catch { /* Older WebViews may not ship all time zones. */ }

  return (
    <div className="nw journey-map" data-light={minimal ? undefined : light}>
      {!minimal && <img
        className="nw-bg"
        src={art}
        alt=""
        onError={() => setBroken(artKey)}
      />}
      <div className="nw-shade" aria-hidden="true">{!minimal && <i className={rain ? "light-rain" : "city-glow"}/>}</div>
      <header className="nw-top">
        <div className="nw-brand"><Character mascot="parrot" pose="wave" className="h-10 w-10" /><b>Yappo</b></div>
        <button type="button" className="nw-pill" onClick={() => navigate("/settings")} aria-label="Язык обучения">
          <span>{user.language.toUpperCase()}</span><CaretDown size={12} />
        </button>
        <span className="nw-pill" aria-label={`Звёзды · ${user.coins || 0}`}><Star size={18} color="#ffcb59" weight="fill" />{user.coins || 0}</span>
        <span className="nw-pill" aria-label={`Серия · ${user.streak}`}><Fire size={19} color="#ff8660" weight="fill" />{user.streak}</span>
      </header>
      <div className="nw-city">
        <MusicButton />
        <p>{land} · РАЗДЕЛ {section?.index || 1}</p>
        <h1><button type="button" onClick={() => setChoosing(!choosing)} aria-expanded={choosing} aria-label="Выбрать город">
          {city?.def.name || section?.cityName || "Город"} <CaretDown size={17} />
        </button></h1>
        <div className="nw-meter">
          <span className="nw-track"><i style={{ width: `${ratio}%` }} /></span>
          <span>{section ? `${section.done} из ${section.total} тем` : ""}</span>
        </div>
      </div>
      {choosing && cities.length > 1 && (
        <div className="nw-cities">
          {cities.map((item) => (
            <button
              key={item.def.key}
              ref={item.def.key === city?.def.key ? cityTab : undefined}
              aria-pressed={item.def.key === city?.def.key}
              type="button"
              className={item.def.key === city?.def.key ? "is-on" : ""}
              onClick={() => {
                onCity(item);
                setChoosing(false);
              }}
            >
              {item.state === "locked" ? "Секрет" : item.def.name}{item.total > 0 && item.done === item.total ? " ✓" : ""}
            </button>
          ))}
        </div>
      )}
      {section && city && city.chapters.length > 1 && (
        <label className="nw-sections">
          Раздел
          <select aria-label="Раздел" value={section.id} onChange={(event) => onSection(event.target.value)}>
            {city.chapters.map((item) => (
              <option key={item.id} value={item.id}>{item.index} · {item.title}</option>
            ))}
          </select>
        </label>
      )}
      {minimal ? <section className="focus-path" aria-label="Маршрут">
        {done.slice(-1).map(item => <button key={item.id} onClick={() => onStart(item)}>
          <span><Check size={17}/></span>{item.title}<small>Повторить</small>
        </button>)}
        {current && city?.state !== "locked" && <button className="here" onClick={() => onStart(current)}>
          <span>{current.lessonNumber}</span>{current.title}<ArrowRight size={19}/></button>}
        {section?.locked.slice(0,2).map(item => <div key={item.id}>
          <span>{item.lessonNumber}</span>{item.title}<small>Далее</small></div>)}
      </section> : <div className="journey-path">
        <svg viewBox="0 0 360 340" preserveAspectRatio="none" aria-hidden="true">
          <path d="M194 310 Q187 269 139 238 C76 180 266 164 215 107 Q202 76 164 46" fill="none" stroke="#fff4cc" strokeLinecap="round" strokeWidth="5" strokeDasharray="1 13"/>
        </svg>
        {section?.locked.slice(0, 2).map((item, index) => (
          <button type="button" key={item.id} className={`journey-node upcoming-${index}`} aria-label={`Закрыто · ${item.title}`}
            onClick={() => showNotice(`«${item.title}» откроется после предыдущих заданий`)}>
            {index === 0 && artKey === "london" ? <img src="/journey/bus.webp" alt="" /> : <img className="journey-lock" src="/journey/padlock.webp" alt="" />}
          </button>
        ))}
        {current && city?.state !== "locked" && <button type="button" className="journey-node here"
          aria-label={`Открыть · ${current.title}`} onClick={() => onStart(current)}>
          <img alt="" src={current.id === "en-1-story" ? "/journey/cup.webp" : "/journey/passport.webp"} />
        </button>}
        {done.length > 0 && <button type="button" className="journey-node past"
          aria-label={`Повторить · ${done[done.length - 1].title}`} onClick={() => onStart(done[done.length - 1])}><Check size={21} /></button>}
        <MapCompanion key={artKey} user={user} talking={talking} />
      </div>}
      {city?.state === "locked" ? (
        <article className="nw-now">
          <p>СЕКРЕТНЫЙ ГОРОД</p>
          <h2>{city.def.name}</h2>
          <button type="button" className="nw-go" onClick={() => navigate("/premium")}>Открыть с Premium</button>
        </article>
      ) : current ? (
        <article className="nw-now">
          <div>
            <p>{"story" === current.kind ? "СЦЕНА" : "УРОК"} {current.lessonNumber} · СЕЙЧАС</p>
            <h2>{current.title}</h2>
          </div>
          <b><Star weight="fill" size={16}/> +{current.xp} XP</b>
          <div className="journey-goal">{current.id === "en-1-story" ? "Потренируй диалог в лондонском кафе." : bubble}</div>
          <button type="button" className="nw-go" onClick={() => onStart(current)}>{current.kind === "story" ? "Начать сцену" : "Начать урок"} <ArrowRight size={20}/></button>
        </article>
      ) : section?.complete ? (
        <article className="nw-now">
          <p>{city && city.done === city.total ? "ГОРОД ПРОЙДЕН" : "РАЗДЕЛ ПРОЙДЕН"}</p>
          <h2>{section.cityName}</h2>
          <button type="button" className="nw-go" onClick={() => navigate(`/postcard/${section.cityKey}`)}>Открытка</button>
        </article>
      ) : null}
      {done.length > 0 && <details className="nw-local">
        <summary>Пройденные темы · повторить</summary>
        {done.map(stop => <button key={stop.id} onClick={() => onStart(stop)}>✓ {stop.title}</button>)}
      </details>}
      <p className="nw-free">
        {left == null ? "Premium: уроки без лимита" : `Сегодня бесплатно: осталось ${left} из ${limit} уроков`}
      </p>
      {card && city?.state === "open" && <details className="nw-local" key={artKey}>
        <summary>Фраза города · {card[1]} {time && `· ${time}`}</summary>
        <img className="nw-panorama" alt={`Панорама · ${city.def.name}`} src={art} />
        <button type="button" onClick={() => void speakAloud(card[2], user.language)}>▶ {card[2]}</button>
        <p>{card[3]}</p>
        <button type="button" onClick={() => navigate("/shop?pin=" + artKey)}>
          {city.chapters.some(c => c.complete) ? "Значок открыт · примерить" : "Значок за раздел · посмотреть"}
        </button>
      </details>}
      <button type="button" className="nw-boss" onClick={() => navigate("/daily")}>
        <span><b>Практика дня</b><small>{user.home?.week?.daily_done
          ? "Сегодня пройдено · можно повторить"
          : "4 задания без расхода уроков"}</small></span><em>{user.home?.week?.daily_done ? "✓" : "2 мин"}</em>
      </button>
      {section && (
        <button type="button" className="nw-boss" onClick={() => navigate("/quests")}>
          <span>
            <b>{section.rewardTitle}</b>
            <small>{section.title}</small>
          </span>
          <em>+{section.rewardXp} XP</em>
        </button>
      )}
      {locked && (
        <button
          type="button"
          className="nw-lock"
          onClick={() => {
            haptic("light");
            showNotice(current ? `Сначала пройди «${current.title}»` : "Сначала пройди предыдущие разделы.");
          }}
        >
          {locked.title}
        </button>
      )}
      <div className="nw-links">
        <button type="button" onClick={() => navigate("/words")}>Слова</button>
        <button type="button" onClick={() => navigate("/chest")}>Сундук</button>
        <button type="button" onClick={() => navigate("/games")}>Игры</button>
        <button type="button" onClick={() => navigate("/shop")}>Гардероб</button>
        <button type="button" onClick={() => navigate("/pet")}>Дом Яппо</button>
        <button type="button" onClick={() => navigate("/mistakes")}>Мои ошибки</button>
        <button type="button" onClick={() => navigate("/gift")}>Подарок</button>
      </div>
      {shieldOpen && user.home?.shield?.open && (
        <div className="nw-sheet" role="dialog" aria-label="Занятие на сегодня">
          <p className="nw-sheet-fire">🔥</p>
          <h2>Есть пара минут для практики?</h2>
          <p>Можно пройти короткий урок или вернуться в другой день.</p>
          <button type="button" className="nw-go" onClick={() => navigate("/rescue")}>
            Быстрый урок <small>2 минуты · бесплатно</small>
          </button>
          <button type="button" className="nw-gold" onClick={() => navigate("/rescue")}>
            Щит серии <small>{user.home.shield.free_left ? "в Premium" : `${user.home.shield.cost} ★`}</small>
          </button>
          <button type="button" className="nw-later" onClick={() => setShieldOpen(false)}>Не сейчас</button>
        </div>
      )}
    </div>
  );
}
