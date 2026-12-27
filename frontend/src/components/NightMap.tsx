import { useMinimal } from "../lib/presentation";
import { MusicButton } from "./MusicControls";
import { useLessonVoice } from "../lib/lessonVoice";
import { RoutePreview } from "./RoutePreview";
import { CityAir } from "./CityAir";
import { lessonArt, lessonGoal, shortCount } from "../lib/routeArt";
import { ArrowRight, BookOpen, CaretDown, CaretRight, Check, Fire, LockKey, Star, Timer, ArrowClockwise,
  Coins, Gift, TShirt, GameController, Trophy, User as Person } from "./icons";
import "./nightMap.css";
import { Character } from "./Character";
import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { usePracticeSession } from "../lib/conversation";
import { cityPhrases, italianRome } from "../lib/cityPhrases";
import { speakAloud, stopSpeech } from "../lib/speech";
import { haptic } from "../api";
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
  onResume,
  onSection,
  onStart,
}: {
  user: User;
  cities: WorldCity[];
  city?: WorldCity;
  section: WorldSection | null;
  bubble: string;
  onResume: () => void;
  onCity: (city: WorldCity) => void;
  onSection: (id: string) => void;
  onStart: (stop: WorldStop) => void;
}) {
  const navigate = useNavigate();
  const talking = useLessonVoice();
  const minimal = useMinimal();
  const skipShield = useLocation().state?.skipShield;
  const session = usePracticeSession();
  const [shieldOpen, setShieldOpen] = useState(() =>
    Boolean(user.home?.shield?.open && !skipShield && session.dismissedShieldDay !== user.usage.day));
  useEffect(() => {
    if (skipShield) session.dismissedShieldDay = user.usage.day;
  }, [session,skipShield,user.usage.day]);
  const artKey = city?.def.key || "london";
  const showPassport = user.language === "en" && artKey === "london";
  const [broken, setBroken] = useState("");
  const art = broken === artKey ? "/art/london-720.webp"
    : artKey === "london" ? "/journey/street.webp" : `/art/${artKey}-720.webp`;
  const [choosing, setChoosing] = useState(false);
  const limit = user.usage?.lessons_limit;
  const used = user.usage?.lessons || 0;
  const study = user.usage.study_today;
  const completed = study && [
    study.stories && `Сцены · ${study.stories}`, study.lessons && `Уроки · ${study.lessons}`,
    study.practices && `Практика · ${study.practices}`, study.stops && `Остановки · ${study.stops}`,
  ].filter(Boolean);
  const left = limit == null ? null : Math.max(0, limit - used);
  const done = section?.doneStops || [];
  const current = section?.current || null;
  const more = section?.locked || [];
  const [preview, setPreview] = useState(false);
  const [peek, setPeek] = useState<WorldStop>();
  const [phrase, setPhrase] = useState(false);
  const ratio = section && section.total > 0 ? Math.round((section.done / section.total) * 100) : 0;
  const card = artKey === "rome" && user.language === "it" ? italianRome : cityPhrases[artKey];
  const land = card?.[0].toUpperCase() || LAND[user.language] || user.language_name;
  const [now, setNow] = useState(Date.now);
  const hour = new Date(now).getHours();
  const light = hour < 6 || hour >= 21 ? "night" : hour < 10 ? "morning" : hour < 17 ? "day" : "dusk";
  // Decorative city weather. No location or external weather requests.
  const rain = ["london","paris","edinburgh","hamburg"].includes(artKey) && new Date(now).getDay()%3===0;
  const cityTab = useRef<HTMLButtonElement>(null);
  useEffect(() => { setPreview(false); setPhrase(false); }, [artKey,section?.id]);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    const tab = cityTab.current;
    const strip = tab?.parentElement;
    if (tab && strip && strip.scrollWidth > strip.clientWidth) strip.scrollLeft = tab.offsetLeft - (strip.clientWidth - tab.offsetWidth) / 2;
    return () => stopSpeech();
  }, [artKey, choosing]);
  let time = "";
  try {
    if (card && city) time = new Intl.DateTimeFormat("ru-RU", {timeZone:city.def.tz, hour:"2-digit", minute:"2-digit"}).format(now);
  } catch { /* Older WebViews may not ship all time zones. */ }

  return (
    <div className="nw journey-map" data-light={minimal ? undefined : light} data-london-trip={showPassport || undefined}>
      {!minimal && <img
        className="nw-bg"
        src={art}
        alt=""
        onError={() => setBroken(artKey)}
      />}
      {!minimal && <div className="nw-shade" aria-hidden="true">
        <CityAir london={artKey === "london" && broken !== artKey} rain={rain}/>
      </div>}
      <header className="nw-top">
        <div className="nw-brand">{!minimal && <Character mascot="parrot" pose="wave" className="h-10 w-10" />}<b>Yappo</b></div>
        <button type="button" className="nw-pill" onClick={() => navigate("/settings#language")} aria-label="Язык обучения">
          <span>{user.language.toUpperCase()}</span><CaretDown size={12} />
        </button>
        <button type="button" className="nw-pill" aria-label={`Гардероб · монеты · ${user.coins || 0}`} onClick={() => navigate("/shop")}><Coins size={18} color="#ffcb59" weight="fill" />{shortCount(user.coins || 0)}</button>
        <span className="nw-pill" aria-label={`Серия · ${user.streak}`}><Fire size={19} color="#ff8660" weight="fill" />{shortCount(user.streak)}</span>
      </header>
      <div className="nw-city">
        <MusicButton />
        <p>{minimal ? user.language_name : land}{section && <> · {minimal ? "Раздел" : "РАЗДЕЛ"} {section.index}</>}</p>
        <h1><button type="button" onClick={() => setChoosing(!choosing)} aria-expanded={choosing} aria-label="Выбрать город">
          {city?.def.name || section?.cityName || "Город"} <CaretDown size={17} />
        </button></h1>
        {section && <div className="nw-meter">
          {minimal ? <span className="topic-steps" aria-hidden="true">
            {Array.from({ length:section.total }, (_,n) => <i key={n} className={n < section.done ? "done" : n === section.done && current ? "studying" : ""}/>)}
          </span> : <span className="nw-track"><i style={{ width: `${ratio}%` }} /></span>}
          <span>{section.done} из {section.total} тем</span>
        </div>}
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
                window.scrollTo(0,0);
              }}
            >
              {item.state === "locked" && <LockKey size={14}/>}{item.def.name}{item.total > 0 && item.done === item.total ? " ✓" : ""}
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
      {!minimal && <div className={showPassport ? "journey-path london-route" : "journey-path"}>
        <svg viewBox="0 0 360 340" preserveAspectRatio="none" aria-hidden="true">
          <path d="M194 310 Q187 269 139 238 C76 180 266 164 215 107 Q202 76 164 46" fill="none" stroke="#fff4cc" strokeLinecap="round" strokeWidth="5" strokeDasharray="1 13"/>
        </svg>
        {section?.locked.slice(0, 2).map((item, index) => (
          <button type="button" key={item.id} className={`journey-node upcoming-${index}`} aria-label={`Закрыто · ${item.title}`}
            onClick={() => setPeek(item)}>
            <img src={lessonArt(item)} alt=""/>
            <span className="upcoming-lock"><LockKey size={12} weight="fill"/></span>
          </button>
        ))}
        {current && city?.state !== "locked" && <button type="button" className="journey-node here"
          aria-label={`Открыть · ${current.title}`} onClick={() => onStart(current)}>
          <img alt="" src={lessonArt(current)} />
        </button>}
        {done.length > 0 && <button type="button" className="journey-node past"
          aria-label={`Повторить · ${done[done.length - 1].title}`} onClick={() => onStart(done[done.length - 1])}><Check size={21} /></button>}
        <MapCompanion key={artKey} user={user} talking={talking} />
      </div>}
      <section className={minimal ? "focus-path" : "route-next"} aria-label="Маршрут">
      {city?.state === "locked" ? (
        <article className="nw-now">
          <p>СЕКРЕТНЫЙ ГОРОД</p>
          <h2>{city.def.name}</h2>
          <button type="button" className="nw-go" onClick={() => navigate("/premium")}>Открыть с Premium</button>
        </article>
      ) : current ? (
        <article className="nw-now">
          <div>
            <p>{current.kind === "story" ? "Сцена" : "Урок"} {current.lessonNumber}</p>
            <h2>{current.title}</h2>
          </div>
          <b><Star weight="fill" size={16}/> +{current.xp} XP</b>
          <div className="journey-goal">{lessonGoal(current, bubble)}</div>
          <button type="button" className="nw-go here" onClick={() => onStart(current)}>{current.kind === "story" ? "Начать сцену" : "Начать урок"} <ArrowRight size={20}/></button>
        </article>
      ) : section?.complete ? (
        <article className="nw-now">
          <p>{city && city.done === city.total ? "ГОРОД ПРОЙДЕН" : "РАЗДЕЛ ПРОЙДЕН"}</p>
          <h2>{section.cityName}</h2>
          <button type="button" className="nw-go" onClick={() => navigate(`/postcard/${section.cityKey}`)}>Открытка</button>
        </article>
      ) : (
        <article className="nw-now">
          <div><h2>{section ? "Этот раздел пока закрыт" : "Уроки скоро появятся"}</h2></div>
          <div className="journey-goal">{section ? "Сначала закончи предыдущий раздел." : "Продолжай учиться в открытых городах."}</div>
          <button type="button" className="nw-go" onClick={onResume}>Вернуться к занятиям</button>
        </article>
      )}
      </section>
      {showPassport && <button className="map-passport" type="button"
        onClick={() => navigate("/trip", {state:{origin:"world"}})}>
        <img src="/journey/passport.webp" alt=""/>
        <span><b>Паспорт<span> путешественника</span></b>
          <small>{user.passport?.position === 9 ? "Открыть коллекцию" : user.passport?.position
            ? `Продолжить · задание ${user.passport.position + 1} из 9` : "Поездка по Лондону"}</small></span>
        <span className="map-stamps" aria-label={`Штампы · ${user.passport?.stamps ?? 0} из 3`}>
          {user.passport?.stamps ?? 0}/3 <CaretRight size={15}/>
        </span>
      </button>}
      {done.length > 0 && <details className="nw-local">
        <summary>Пройденные темы · повторить</summary>
        {done.map(stop => <button key={stop.id} onClick={() => onStart(stop)}>✓ {stop.title}</button>)}
      </details>}
      <p className="nw-free">
        {left == null ? "Premium · уроки без лимита" : `Бесплатные уроки на сегодня · ${left} из ${limit}`}
      </p>
      <section className="route-practice" aria-label="Практика">
        <h2>Сегодня <small>{user.usage.studied_minutes > 0
          ? `Уроки ≈ ${user.usage.studied_minutes} из ${user.daily_goal} мин`
          : `План · ${user.daily_goal} мин`}</small></h2>
        {!!completed?.length && <ul className="today-progress" aria-label="Пройдено сегодня">
          {completed.map(item => <li key={item}><Check size={15}/>{item}</li>)}
        </ul>}
        <button type="button" onClick={() => navigate("/daily")}>
          <Timer size={22}/><span><b>Практика дня</b><small>{user.home?.week?.daily_done
            ? "Сегодня пройдено · можно повторить"
            : "4 задания без расхода уроков"}</small></span>
          <em>{user.home?.week?.daily_done ? <Check size={19}/> : "2 мин"}</em>
        </button>
        <button type="button" onClick={() => navigate("/words")}>
          <BookOpen size={22}/><b>Слова</b><CaretRight size={17}/>
        </button>
        <button type="button" onClick={() => navigate("/mistakes")}>
          <ArrowClockwise size={22}/><b>Мои ошибки</b><CaretRight size={17}/>
        </button>
      </section>
      {card && city?.state === "open" && <details className="nw-local" key={artKey} onToggle={event => {
        setPhrase(event.currentTarget.open);
        if (!event.currentTarget.open) stopSpeech();
      }}>
        <summary>Фраза города · {card[1]} {time && `· ${time}`}</summary>
        {phrase && !minimal && <img className="nw-panorama" alt={`Панорама · ${city.def.name}`} src={art} />}
        <button type="button" onClick={() => void speakAloud(card[2], user.language)}>▶ {card[2]}</button>
        <p>{card[3]}</p>
        <button type="button" onClick={() => navigate("/shop?pin=" + artKey)}>
          {city.chapters.some(c => c.complete) ? "Значок открыт · примерить" : "Значок за раздел · посмотреть"}
        </button>
      </details>}
      {more.length > 0 && city?.state === "open" && <section className="route-future">
        <h2>Дальше по маршруту</h2>
        {more.slice(0, preview ? undefined : 2).map(item =>
          <button type="button" className="topic-preview" key={item.id} onClick={() => setPeek(item)} aria-haspopup="dialog">
            <span>{item.lessonNumber}</span>{item.title}<LockKey size={16}/></button>)}
        {more.length > 2 && <button aria-expanded={preview} onClick={() => setPreview(!preview)}>
          {preview ? "Свернуть" : "Все темы раздела"}<CaretDown size={16}/></button>}
      </section>}
      {section && (
        <button type="button" className="nw-boss" onClick={() => navigate("/quests")}>
          <span>
            <b>{section.rewardTitle}</b>
            <small>{section.title}</small>
          </span>
          <em>+{section.rewardXp} XP</em>
        </button>
      )}
      <div className="nw-links">
        <button type="button" onClick={() => navigate("/chest")}><Trophy/>Сундук</button>
        <button type="button" onClick={() => navigate("/games")}><GameController/>Игры</button>
        <button type="button" onClick={() => navigate("/shop")}><TShirt/>Гардероб</button>
        <button type="button" onClick={() => navigate("/pet")}><Person/>Дом Яппо</button>
        <button type="button" onClick={() => navigate("/gift")}><Gift/>Подарок</button>
      </div>
      {peek && <RoutePreview stop={peek} current={city?.state === "locked" ? null : current}
        onClose={() => setPeek(undefined)} proceed={() => current && city?.state !== "locked" ? onStart(current) : onResume()}/>}
      {shieldOpen && user.home?.shield?.open && (
        <div className="nw-sheet" role="dialog" aria-label="Занятие на сегодня">
          <p className="nw-sheet-fire">🔥</p>
          <h2>Есть пара минут для практики?</h2>
          <p>Можно пройти короткий урок или вернуться в другой день.</p>
          <button type="button" className="nw-go" onClick={() => navigate("/rescue")}>
            Быстрый урок <small>2 минуты · бесплатно</small>
          </button>
          <button type="button" className="nw-gold" onClick={() => navigate("/rescue?shield=1")}>
            Щит серии <small>{user.home.shield.free_left ? "в Premium" : `${user.home.shield.cost} монет`}</small>
          </button>
          <button type="button" className="nw-later" onClick={() => {
            session.dismissedShieldDay = user.usage.day;
            setShieldOpen(false);
          }}>Не сейчас</button>
        </div>
      )}
    </div>
  );
}
