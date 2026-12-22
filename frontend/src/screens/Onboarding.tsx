import { motion } from "framer-motion";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, api, deviceId, haptic, readInitData, readStartParam } from "../api";
import { Companion } from "../components/Companion";
import { CityScene } from "../components/CityScene";
import { GoldButton } from "../components/World";
import { LEVEL_COPY } from "../lib/plans";
import { StarsAmount, rubPrice, useStarsPrices } from "../components/StarsCheckout";
import { useApp } from "../state";
import type { MascotId, User } from "../types";

const LEVELS = [
  ["start", "Только начинаю"],
  ["words", "Знаю пару слов"],
  ["base", "Знаю базу"],
  ["talk", "Могу поддержать разговор"],
  ["confident", "Уверенный уровень"],
] as const;

const GOALS = [
  ["travel", "Путешествия"],
  ["career", "Работа"],
  ["growth", "Учёба"],
  ["fun", "Для души"],
] as const;

const MINUTES = [5, 10, 15];

type Phase = "age" | "langs" | "level" | "goal" | "time" | "ask" | "quiz" | "results" | "account" | "trial";
type AgeBand = "under14" | "teen" | "adult";

interface Question {
  id: string;
  prompt: string;
  options: string[];
}

export function Onboarding() {
  const { config, user, setUser, notify } = useApp();
  const navigate = useNavigate();
  const telegramTrial = Boolean(user?.has_telegram && !user?.is_guest);
  const { starsPrices, starsPricesState } = useStarsPrices();
  const rubMonth = rubPrice(config?.prices.month);
  const rubYear = rubPrice(config?.prices.year);
  const [phase, setPhase] = useState<Phase>("age");
  const [age, setAge] = useState<AgeBand | "">("");
  const [termsOk, setTermsOk] = useState(false);
  const [voiceOk, setVoiceOk] = useState(false);
  const [parentOk, setParentOk] = useState(false);
  const [remindersOk, setRemindersOk] = useState(false);
  const [languages, setLanguages] = useState<string[]>(["en"]);
  const [level, setLevel] = useState("start");
  const [goal, setGoal] = useState("fun");
  const [minutes, setMinutes] = useState(15);
  const [mascot, setMascot] = useState<MascotId>("parrot");
  const [questions, setQuestions] = useState<Question[]>([]);
  const [quizAt, setQuizAt] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [planLevel, setPlanLevel] = useState("start");
  const [loginMode, setLoginMode] = useState(false);
  const [busy, setBusy] = useState(false);
  const inTelegram = Boolean(readInitData() || window.Telegram?.WebApp?.initData);
  const mascotNow = (user?.mascot || mascot) as MascotId;
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Moscow";

  function toggleLanguage(code: string, available: boolean) {
    if (!available) return;
    setLanguages((current) => {
      if (current[0] === code) {
        if (current.length === 1) return current;
        return current.filter((item) => item !== code);
      }
      return [code, ...current.filter(item => item !== code)].slice(0, 3);
    });
  }

  async function startQuiz() {
    setBusy(true);
    try {
      const data = await api<{ questions: Question[] }>("/api/placement");
      setQuestions(data.questions);
      setQuizAt(0);
      setPhase("quiz");
    } catch (error) {
      notify(error instanceof Error ? error.message : "Тест не открылся");
    } finally {
      setBusy(false);
    }
  }

  async function answerQuiz(option: string) {
    const question = questions[quizAt];
    if (!question) return;
    const next = { ...answers, [question.id]: option };
    setAnswers(next);
    if (quizAt + 1 < questions.length) {
      setQuizAt((value) => value + 1);
      return;
    }
    setBusy(true);
    try {
      if (localStorage.getItem("yappo_token")) {
        const graded = await api<{ level: string }>("/api/placement", {
          method: "POST",
          body: JSON.stringify({ answers: next }),
        });
        setPlanLevel(graded.level);
      } else {
        setPlanLevel(level);
      }
      setPhase("results");
    } catch {
      setPlanLevel(level);
      setPhase("results");
    } finally {
      setBusy(false);
    }
  }

  async function savePlacement() {
    if (!Object.keys(answers).length || !localStorage.getItem("yappo_token")) return;
    try {
      const graded = await api<{ level: string }>("/api/placement", {
        method: "POST",
        body: JSON.stringify({ answers }),
      });
      setPlanLevel(graded.level);
    } catch {
      /* the self-assessed level still stands */
    }
  }

  async function continueTelegram() {
    setBusy(true);
    try {
      const initData = readInitData();
      if (!user) {
        if (!initData) {
          notify("Открой Yappo из бота, чтобы войти через Telegram");
          return;
        }
        const auth = await api<{ token: string; user: User }>("/api/auth/telegram", {
          method: "POST",
          body: JSON.stringify({ init_data: initData }),
        });
        localStorage.setItem("yappo_token", auth.token);
        setUser(auth.user);
        await savePlacement();
      }
      setPhase("trial");
    } catch (error) {
      notify(error instanceof Error ? error.message : "Не удалось войти через Telegram");
    } finally {
      setBusy(false);
    }
  }

  async function ensureAccount(fields: { email: string; password: string; name: string }) {
    if (user) {
      if (!user.email && fields.email && fields.password) {
        const linked = await api<User>("/api/auth/link", {
          method: "POST",
          body: JSON.stringify(fields),
        });
        setUser(linked);
      }
      setPhase("trial");
      return;
    }
    const path = loginMode ? "/api/auth/login" : "/api/auth/register";
    const auth = await api<{ token: string; user: User }>(path, {
      method: "POST",
      body: JSON.stringify(fields),
    });
    localStorage.setItem("yappo_token", auth.token);
    setUser(auth.user);
    await savePlacement();
    setPhase("trial");
  }

  async function demo() {
    const auth = await api<{ token: string; user: User }>("/api/auth/demo", {
      method: "POST",
      body: JSON.stringify({ device_id: deviceId(), start_param: readStartParam() }),
    });
    localStorage.setItem("yappo_token", auth.token);
    setUser(auth.user);
    setPhase("trial");
  }

  async function beginFirstLesson(trial: boolean) {
    setBusy(true);
    try {
      haptic("light");
      if (!localStorage.getItem("yappo_token")) {
        if (readInitData()) {
          const auth = await api<{ token: string; user: User }>("/api/auth/telegram", {
            method: "POST",
            body: JSON.stringify({ init_data: readInitData() }),
          });
          localStorage.setItem("yappo_token", auth.token);
          setUser(auth.user);
        } else {
          const auth = await api<{ token: string; user: User }>("/api/auth/demo", {
            method: "POST",
            body: JSON.stringify({ device_id: deviceId(), start_param: readStartParam() }),
          });
          localStorage.setItem("yappo_token", auth.token);
          setUser(auth.user);
        }
      }
      await finish(trial);
    } catch (error) {
      notify(error instanceof Error ? error.message : "Не получилось начать");
      setBusy(false);
    }
  }

  async function finish(trial: boolean) {
    setBusy(true);
    try {
      if (trial) {
        try {
          await api("/api/trial", { method: "POST" });
        } catch (error) {
          if (!(error instanceof ApiError) || (error.status !== 409 && error.status !== 403)) throw error;
        }
      }
      const saved = await api<User>("/api/onboarding", {
        method: "POST",
        body: JSON.stringify({
          language: languages[0],
          mascot,
          daily_goal: minutes,
          reminder_time: "19:00",
          timezone: zone,
          english_level: level,
          study_goal: goal,
          languages,
          placement_level: Object.keys(answers).length ? planLevel : level,
          age_band: age || "adult",
          consent_terms: termsOk,
          consent_voice: voiceOk,
          reminders: remindersOk,
        }),
      });
      sessionStorage.setItem("yappo_first_lesson", "1");
      setUser(saved);
    } catch (error) {
      notify(error instanceof Error ? error.message : "Не удалось сохранить");
    } finally {
      setBusy(false);
    }
  }

  const prompt = {
    age: "Сколько вам лет?",
    langs: "Выбери до трёх языков. Начнём с последнего выбранного.",
    level: "Как оценишь свой уровень?",
    goal: "Зачем тебе этот язык?",
    time: "Сколько минут в день отдадим языку?",
    ask: "Короткий тест покажет, с чего начать. Можно пропустить.",
    quiz: questions[quizAt]?.prompt || "",
    results: "Вот твой план. Я пойду рядом.",
    account: inTelegram
      ? "Можно войти через Telegram. Почта не нужна — её можно привязать позже."
      : "Сохрани прогресс: почта и пароль.",
    trial: telegramTrial
      ? "Три дня Premium без карты. Потом сам вернёшься на бесплатный тариф, списаний не будет."
      : "Три дня Premium открываются через Telegram. По почте его можно подключить в профиле.",
  }[phase];
  const plan = LEVEL_COPY[planLevel] || LEVEL_COPY.start;
  const ageReady = Boolean(age) && termsOk && (age !== "under14" || parentOk);

  if (phase === "age") {
    return (
      <div className="age-screen">
        <div className="flex items-center gap-2">
          <p className="nw-bubble">Привет! Я Яппо. Давай познакомимся?</p>
          <div className="aspect-square w-1/3"><Companion mascot="parrot" pose="wave" /></div>
        </div>
        <h1>Сколько вам лет?</h1>
        <p className="fine">Подберу уроки и включу нужные настройки безопасности</p>
        <div className="profile-grid" style={{ marginTop: 16 }}>
          {([["under14", "до 14"], ["teen", "14–17"], ["adult", "18+"]] as const).map(([id, label]) => (
            <button key={id} type="button" aria-pressed={age === id} className={`age-choice ${age === id ? "is-on" : ""}`} onClick={() => setAge(id)}>{label}</button>
          ))}
        </div>
        <div className="glass-card" style={{ marginTop: 16 }}>
          <div className="checks"><button type="button" className={termsOk ? "is-on" : ""} onClick={() => setTermsOk((v) => !v)} aria-labelledby="termsOk-text" aria-pressed={termsOk}>{termsOk ? "✓" : ""}</button><span id="termsOk-text">Принимаю <a href="/terms">Условия использования</a> и <a href="/privacy">Политику конфиденциальности</a></span></div>
          <div className="checks" style={{ marginTop: 12 }}><button type="button" className={voiceOk ? "is-on" : ""} onClick={() => setVoiceOk((v) => !v)} aria-labelledby="voiceOk-text" aria-pressed={voiceOk}>{voiceOk ? "✓" : ""}</button><span id="voiceOk-text">Разрешаю обработку голоса для распознавания речи. Можно учиться без микрофона.</span></div>
          <div className="checks" style={{ marginTop: 12 }}><button type="button" className={remindersOk ? "is-on" : ""} onClick={() => setRemindersOk((v) => !v)} aria-labelledby="remindersOk-text" aria-pressed={remindersOk}>{remindersOk ? "✓" : ""}</button><span id="remindersOk-text">Хочу получать напоминания об уроках от Яппо в Telegram</span></div>
          {age === "under14" && (
            <div className="checks" style={{ marginTop: 12 }}><button type="button" className={parentOk ? "is-on" : ""} onClick={() => setParentOk((v) => !v)} aria-labelledby="parentOk-text" aria-pressed={parentOk}>{parentOk ? "✓" : ""}</button><span id="parentOk-text">Рядом взрослый, он согласен. Включим детский режим.</span></div>
          )}
        </div>
        <button type="button" className="nw-go" disabled={!ageReady} onClick={() => setPhase("langs")}>Поехали</button>
        <p className="fine">Если вам нет 14 лет, занятия пойдут в детском режиме — темы спокойнее, и нужен взрослый рядом.</p>
      </div>
    );
  }

  return (
    <div className="relative min-h-dvh overflow-hidden">
      <CityScene language={languages[0]} />
      <div className="relative z-10 flex min-h-dvh flex-col px-4 pb-8 pt-[max(16px,env(safe-area-inset-top))]">
        <div className="flex items-end gap-3">
          <div className="h-28 w-24 shrink-0">
            <Companion mascot={mascotNow} pose={phase === "results" ? "celebrate" : "wave"} />
          </div>
          <motion.div key={phase + quizAt} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="glass flex-1 p-3 text-sm leading-relaxed">
            {prompt}
          </motion.div>
        </div>
        <div className="mt-4 flex-1 overflow-y-auto">
          {phase === "langs" && (
            <div className="grid gap-2">
              {(config?.languages || [{ code: "en", name: "Английский", native: "English", city: "Лондон", country: "", tts: "en-GB", available: true }]).map((item) => {
                const available = item.available !== false;
                const on = languages.includes(item.code);
                return (
                  <button
                    key={item.code}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggleLanguage(item.code, available)}
                    className={`choice-btn flex items-center justify-between px-3 py-3 text-left ${on ? "choice-on" : ""}`}
                  >
                    <span>
                      <span className="block font-medium">{item.name}</span>
                      <span className="text-xs text-cream/60">{item.city}</span>
                    </span>
                    <span className="text-xs text-gold2">{available ? (languages[0] === item.code ? "основной" : on ? "выбран" : "") : "скоро"}</span>
                  </button>
                );
              })}
            </div>
          )}
          {phase === "level" && (
            <div className="grid gap-2">
              {LEVELS.map(([id, label]) => (
                <button key={id} type="button" onClick={() => setLevel(id)} className={`choice-btn px-3 py-3 text-left ${level === id ? "choice-on" : ""}`}>{label}</button>
              ))}
            </div>
          )}
          {phase === "goal" && (
            <div className="grid gap-2">
              {GOALS.map(([id, label]) => (
                <button key={id} type="button" onClick={() => setGoal(id)} className={`choice-btn px-3 py-3 text-left ${goal === id ? "choice-on" : ""}`}>{label}</button>
              ))}
            </div>
          )}
          {phase === "time" && (
            <div className="grid grid-cols-2 gap-2">
              {MINUTES.map((value) => (
                <button key={value} type="button" onClick={() => setMinutes(value)} className={`choice-btn px-3 py-3 ${minutes === value ? "choice-on" : ""}`}>
                  {value === 60 ? "1 час и более" : `${value} мин`}
                </button>
              ))}
            </div>
          )}
          {phase === "quiz" && questions[quizAt] && (
            <div className="grid gap-2">
              {questions[quizAt].options.map((option) => (
                <button key={option} type="button" className="choice-btn px-3 py-3 text-left" onClick={() => void answerQuiz(option)}>{option}</button>
              ))}
            </div>
          )}
          {phase === "results" && (
            <div className="glass p-4">
              <div className="text-xs uppercase tracking-[0.16em] text-gold2">{plan.title}</div>
              <p className="mt-2 text-sm leading-relaxed">{plan.can}</p>
              <p className="mt-2 text-sm text-cream/70">Ориентир: {plan.when}. В день — {minutes === 60 ? "час и больше" : `${minutes} минут`}.</p>
              <div className="mt-4 grid grid-cols-5 gap-1">
                {config?.mascots.map((item) => (
                  <button key={item.id} type="button" onClick={() => setMascot(item.id)} className={`rounded-2xl border p-1 ${mascot === item.id ? "border-gold" : "border-white/10"}`}>
                    <Companion mascot={item.id} pose="idle" className="h-16 w-full" />
                  </button>
                ))}
              </div>
            </div>
          )}
          {phase === "account" && (
            <div className="grid gap-3">
              {inTelegram && (
                <GoldButton disabled={busy} onClick={() => void continueTelegram()}>Продолжить через Telegram</GoldButton>
              )}
              {user?.public_id && <p className="text-sm text-cream/70">Номер аккаунта {user.public_id}</p>}
              <AccountFields
                loginMode={loginMode}
                optional={inTelegram || Boolean(user)}
                busy={busy}
                onSubmit={(fields) => void ensureAccount(fields).catch((error: Error) => notify(error.message))}
              />
              {!user && (
                <button type="button" className="text-sm text-gold2" onClick={() => setLoginMode((value) => !value)}>
                  {loginMode ? "Нет аккаунта — зарегистрироваться" : "Уже есть аккаунт — войти"}
                </button>
              )}
              {!user && config?.demo && !inTelegram && (
                <button type="button" className="text-sm text-cream/60" onClick={() => void demo().catch((error: Error) => notify(error.message))}>Демо без почты</button>
              )}
            </div>
          )}
          {phase === "trial" && telegramTrial && (
            <div className="glass p-4 text-sm leading-relaxed">
              <p>Безлимитные уроки и собеседник на 3 дня. Карта не нужна, продления нет.</p>
            </div>
          )}
          {phase === "trial" && !telegramTrial && (
            <div className="glass p-4 text-sm leading-relaxed">
              <p>
                Почта сразу на бесплатном тарифе. Premium снимает лимиты уроков и собеседника:{" "}
                {starsPricesState === "ready" && starsPrices ? (
                  <>
                    <StarsAmount state={starsPricesState} value={starsPrices.month} /> в месяц или{" "}
                    <StarsAmount state={starsPricesState} value={starsPrices.year} /> в год
                    {rubMonth !== "—" && (
                      <>
                        {" "}(картой или СБП: <span className="whitespace-nowrap">{rubMonth} ₽</span> в месяц или{" "}
                        <span className="whitespace-nowrap">{rubYear} ₽</span> в год)
                      </>
                    )}
                    .
                  </>
                ) : (
                  <>{rubMonth} ₽ в месяц или {rubYear} ₽ в год.</>
                )}
              </p>
            </div>
          )}
        </div>
        <div className="mt-4 grid gap-2">
          {phase === "langs" && <GoldButton onClick={() => setPhase("goal")}>Дальше</GoldButton>}
          {phase === "goal" && <GoldButton onClick={() => setPhase("level")}>Дальше</GoldButton>}
          {phase === "level" && <GoldButton onClick={() => setPhase("time")}>Дальше</GoldButton>}
          {phase === "time" && <GoldButton disabled={busy} onClick={() => void beginFirstLesson(false)}>Начать первый урок</GoldButton>}
          {phase === "langs" && (
            <button type="button" className="text-sm text-cream/60" disabled={busy} onClick={() => void beginFirstLesson(false)}>Пропустить</button>
          )}
          {phase === "ask" && (
            <>
              <GoldButton disabled={busy} onClick={() => void startQuiz()}>Пройти тест</GoldButton>
              <button type="button" className="text-sm text-gold2" onClick={() => { setPlanLevel(level); setPhase("results"); }}>Пропустить</button>
            </>
          )}
          {phase === "results" && <GoldButton onClick={() => setPhase("account")}>К аккаунту</GoldButton>}
          {phase === "account" && user && !inTelegram && (
            <button type="button" className="text-sm text-cream/70" onClick={() => setPhase("trial")}>Продолжить без почты</button>
          )}
          {phase === "trial" && telegramTrial && (
            <>
              <GoldButton disabled={busy} onClick={() => void finish(true)}>Открыть 3 дня</GoldButton>
              <button type="button" className="text-sm text-gold2" disabled={busy} onClick={() => void finish(false)}>Позже</button>
            </>
          )}
          {phase === "trial" && !telegramTrial && (
            <>
              <GoldButton onClick={() => navigate("/premium")}>Смотреть Premium</GoldButton>
              <button type="button" className="text-sm text-gold2" disabled={busy} onClick={() => void finish(false)}>Начать бесплатно</button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function AccountFields({
  loginMode,
  optional,
  busy,
  onSubmit,
}: {
  loginMode: boolean;
  optional: boolean;
  busy: boolean;
  onSubmit: (fields: { email: string; password: string; name: string }) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit({ email: email.trim(), password, name: name.trim() });
  }

  return (
    <form className="grid gap-2" onSubmit={submit} autoComplete="on">
      <label className="text-xs text-cream/60" htmlFor="yappo-email">
        {optional ? "Почта, если хочешь привязать" : "Почта"}
      </label>
      <input
        id="yappo-email"
        name="email"
        className="field"
        type="email"
        inputMode="email"
        autoComplete="email"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        enterKeyHint="next"
        placeholder="name@example.com"
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />
      <label className="text-xs text-cream/60" htmlFor="yappo-password">Пароль</label>
      <input
        id="yappo-password"
        name="password"
        className="field"
        type="password"
        autoComplete={loginMode ? "current-password" : "new-password"}
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        enterKeyHint={loginMode ? "done" : "next"}
        placeholder="От 8 символов"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />
      {!loginMode && (
        <>
          <label className="text-xs text-cream/60" htmlFor="yappo-name">Имя</label>
          <input
            id="yappo-name"
            name="name"
            className="field"
            type="text"
            autoComplete="name"
            enterKeyHint="done"
            placeholder="Как к тебе обращаться"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </>
      )}
      <GoldButton type="submit" disabled={busy || !email.trim() || password.length < 8}>
        {loginMode ? "Войти" : optional ? "Привязать почту" : "Создать аккаунт"}
      </GoldButton>
    </form>
  );
}
