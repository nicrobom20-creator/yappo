import { StylePicker } from "../components/Presentation";
import { DailyGoal } from "../components/DailyGoal";
import { motion } from "framer-motion";
import { AccountFields } from "../components/AccountFields";
import { useLayoutEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, api, deviceId, haptic, readInitData, readStartParam } from "../api";
import { Companion } from "../components/Companion";
import { CityAir } from "../components/CityAir";
import { ArrowLeft, Check } from "../components/icons";
import { useMinimal } from "../lib/presentation";
import { useMotionPreference } from "../lib/motion";
import "./welcome.css";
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

const viewport = {
  minHeight:"var(--tg-viewport-stable-height, 100dvh)",
  paddingBottom:"calc(12px + env(safe-area-inset-bottom))",
};

const STEP_INDEX: Partial<Record<Phase, number>> = {
  langs: 1,
  goal: 2,
  level: 3,
  time: 4,
};

type Phase = "age" | "langs" | "level" | "goal" | "time" | "quiz" | "results" | "account" | "trial";
type AgeBand = "under14" | "teen" | "adult";

interface Question {
  id: string;
  prompt: string;
  options: string[];
}

export function Onboarding({ guestSignIn = false }: { guestSignIn?: boolean }) {
  const { config, user: current, setUser, notify } = useApp();
  const user = guestSignIn ? null : current;
  const navigate = useNavigate();
  const telegramTrial = Boolean(user?.has_telegram && !user?.is_guest);
  const { starsPrices, starsPricesState } = useStarsPrices();
  const rubMonth = rubPrice(config?.prices.month);
  const rubYear = rubPrice(config?.prices.year);
  const [phase, setPhase] = useState<Phase>(guestSignIn ? "account" : "age");
  const [age, setAge] = useState<AgeBand | "">("");
  const [termsOk, setTermsOk] = useState(false);
  const [voiceOk, setVoiceOk] = useState(false);
  const [parentOk, setParentOk] = useState(false);
  const [remindersOk, setRemindersOk] = useState(false);
  const [languages, setLanguages] = useState<string[]>(["en"]);
  const [level, setLevel] = useState("start");
  const [goal, setGoal] = useState("fun");
  const [minutes, setMinutes] = useState(10);
  const [mascot, setMascot] = useState<MascotId>("parrot");
  const [questions, setQuestions] = useState<Question[]>([]);
  const [quizAt, setQuizAt] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<{level: string; correct: number; total: number} | null>(null);
  const [loginMode, setLoginMode] = useState(guestSignIn);
  const [busy, setBusy] = useState(false);
  const inTelegram = Boolean(readInitData() || window.Telegram?.WebApp?.initData);
  const mascotNow = (user?.mascot || mascot) as MascotId;
  const minimal = useMinimal();
  const { reduced } = useMotionPreference();
  const previous = ({langs:"age", goal:"langs", level:"goal", time:"level"} as Partial<Record<Phase,Phase>>)[phase];
  useLayoutEffect(() => { window.scrollTo(0,0); }, [phase,quizAt]);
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
      const data = await api<{ questions: Question[] }>("/api/placement/english");
      setResult(null);
      setAnswers({});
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
    if (!question || busy) return;
    const next = { ...answers, [question.id]: option };
    if (quizAt + 1 < questions.length) {
      setAnswers(next);
      setQuizAt(quizAt + 1);
      return;
    }
    setBusy(true);
    try {
      const graded = await api<NonNullable<typeof result>>("/api/placement/english", {
        method: "POST",
        body: JSON.stringify({ answers: next }),
      });
      setResult(graded);
      setPhase("results");
    } catch {
      notify("Не удалось проверить ответы. Повтори последний ответ или выбери уровень сам.");
    } finally {
      setBusy(false);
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
    if (!auth.user.onboarded) {
      if (age && termsOk) await finish(false);
      else setPhase("age");
    }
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
    if (!user && !inTelegram && !config?.demo) {
      setPhase("account");
      return;
    }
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
    if (!age || !ageReady) {
      setPhase("age");
      setBusy(false);
      return;
    }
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
          placement_level: level,
          age_band: age,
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
    langs: "Выбери до трёх языков. Последний выбранный станет основным.",
    level: "Как оценишь свой уровень?",
    goal: "Зачем тебе этот язык?",
    time: "Сколько минут в день тебе удобно заниматься?",
    quiz: `${quizAt + 1} из ${questions.length} · ${questions[quizAt]?.prompt || ""}`,
    results: "Вот с какой сложности я предлагаю начать.",
    account: inTelegram
      ? "Можно войти через Telegram. Почта не нужна — её можно привязать позже."
      : "Сохрани прогресс: почта и пароль.",
    trial: telegramTrial
      ? "Три дня Premium без карты. Потом сам вернёшься на бесплатный тариф, списаний не будет."
      : "Три дня Premium открываются через Telegram. По почте его можно подключить в профиле.",
  }[phase];
  const ageReady = Boolean(age) && termsOk && (age !== "under14" || parentOk);

  if (phase === "age") {
    return (
      <div className="age-screen welcome" style={viewport}>
        {!minimal && <div className="arrival-sky"><CityAir/></div>}
        <header className="welcome-hello">
          <div><b>Yappo</b><p>Давай знакомиться!</p></div>
          <div className="hello-guide"><Companion studio mascot="parrot" pose="wave" /></div>
        </header>
        <h1>Сколько тебе лет?</h1>
        <p className="fine">Это поможет подобрать уроки и настройки безопасности.</p>
        <div className="profile-grid" style={{ marginTop: 16 }}>
          {([["under14", "до 14"], ["teen", "14–17"], ["adult", "18+"]] as const).map(([id, label]) => (
            <button key={id} type="button" aria-pressed={age === id} className={`age-choice ${age === id ? "is-on" : ""}`} onClick={() => setAge(id)}>{label}</button>
          ))}
        </div>
        <section className="welcome-permissions" aria-label="Согласия">
          <div className="checks"><button type="button" className={termsOk ? "is-on" : ""} onClick={() => setTermsOk((v) => !v)} id="agree-termsOk" aria-labelledby="termsOk-text" aria-pressed={termsOk}>{termsOk ? "✓" : ""}</button><label htmlFor="agree-termsOk" id="termsOk-text">Принимаю <a href="/terms">Условия использования</a> и <a href="/privacy">Политику конфиденциальности</a></label></div>
          <div className="checks" style={{ marginTop: 12 }}><button type="button" className={voiceOk ? "is-on" : ""} onClick={() => setVoiceOk((v) => !v)} id="agree-voiceOk" aria-labelledby="voiceOk-text" aria-pressed={voiceOk}>{voiceOk ? "✓" : ""}</button><label htmlFor="agree-voiceOk" id="voiceOk-text">Разрешаю распознавание моей речи. Можно учиться без микрофона.</label></div>
          <div className="checks" style={{ marginTop: 12 }}><button type="button" className={remindersOk ? "is-on" : ""} onClick={() => setRemindersOk((v) => !v)} id="agree-remindersOk" aria-labelledby="remindersOk-text" aria-pressed={remindersOk}>{remindersOk ? "✓" : ""}</button><label htmlFor="agree-remindersOk" id="remindersOk-text">Хочу получать напоминания об уроках в Telegram</label></div>
          {age === "under14" && (
            <div className="checks" style={{ marginTop: 12 }}><button type="button" className={parentOk ? "is-on" : ""} onClick={() => setParentOk((v) => !v)} id="agree-parentOk" aria-labelledby="parentOk-text" aria-pressed={parentOk}>{parentOk ? "✓" : ""}</button><label htmlFor="agree-parentOk" id="parentOk-text">Рядом взрослый, он согласен. Включим детский режим.</label></div>
          )}
        </section>
        <button type="button" className="nw-go" disabled={!ageReady} onClick={() => setPhase("langs")}>Поехали</button>
        {!user && !inTelegram && (
          <button type="button" className="nw-ghost" onClick={() => { setLoginMode(true); setPhase("account"); }}>Войти по почте</button>
        )}
        <p className="fine">До 14 лет включается детский режим. Для начала понадобится согласие взрослого.</p>
      </div>
    );
  }

  return (
    <div className="onboard-night welcome-flow" data-phase={phase}>
      {!minimal && <div className="arrival-sky"><CityAir/></div>}
      <div className="welcome-steps" style={viewport}>
        {previous && <div className="welcome-position">
          <button type="button" aria-label="На шаг назад" disabled={busy} onClick={() => setPhase(previous)}>
            <ArrowLeft size={20}/>
          </button>
          <div className="onb-progress" aria-hidden>
            {[1, 2, 3, 4].map(step => <i key={step} className={step <= (STEP_INDEX[phase] || 0) ? "is-on" : ""}/>)}
          </div>
          <span>Шаг {STEP_INDEX[phase]} из 4</span>
        </div>}
        <header className="welcome-prompt">
          <div className="hello-guide">
            <Companion studio mascot={mascotNow} pose={phase === "results" ? "celebrate" : "wave"} />
          </div>
          <motion.h1 key={phase + quizAt} initial={reduced || minimal ? false : { opacity: .7, y: 4 }} animate={{ opacity: 1, y: 0 }}
            transition={{duration:.15}}>{prompt}</motion.h1>
        </header>
        <div className="welcome-options">
          {phase === "langs" && (
            <div className="welcome-languages">
              <StylePicker compact />
              {(config?.languages || [{ code: "en", name: "Английский", native: "English", city: "Лондон", country: "", tts: "en-GB", available: true }]).map((item) => {
                const available = item.available !== false;
                const on = languages.includes(item.code);
                return (
                  <button
                    key={item.code}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggleLanguage(item.code, available)}
                    disabled={!available || busy} className={`choice-btn language-item ${on ? "choice-on" : ""}`}
                  >
                    <span>
                      <span className="block font-medium">{item.name}</span>
                      <span className="text-xs text-cream/60">{item.city}</span>
                    </span>
                    <small>{available ? (languages[0] === item.code ? "Основной" : on ? <Check size={17}/> : "") : "Скоро"}</small>
                  </button>
                );
              })}
            </div>
          )}
          {phase === "level" && (
            <div className="grid gap-2">
              {languages[0] === "en" && <p className="pace-intro">Это точка старта. Яппо подстроит сложность по ответам в уроках. Её можно менять в любой момент.</p>}
              {LEVELS.map(([id, label]) => (
                <button key={id} type="button" disabled={busy} aria-pressed={level === id} onClick={() => setLevel(id)} className={`choice-btn px-3 py-3 text-left ${level === id ? "choice-on" : ""}`}>{label}</button>
              ))}
            </div>
          )}
          {phase === "goal" && (
            <div className="grid gap-2">
              {GOALS.map(([id, label]) => (
                <button key={id} type="button" aria-pressed={goal === id} onClick={() => setGoal(id)} className={`choice-btn px-3 py-3 text-left ${goal === id ? "choice-on" : ""}`}>{label}</button>
              ))}
            </div>
          )}
          {phase === "time" && <>
            <DailyGoal value={minutes} onChange={setMinutes}/>
            <p className="onb-time-hint">Цель можно изменить в профиле</p>
          </>}
          {phase === "quiz" && questions[quizAt] && (
            <div className="grid gap-2">
              {questions[quizAt].options.map((option) => (
                <button key={option} type="button" className="choice-btn px-3 py-3 text-left" disabled={busy} onClick={() => void answerQuiz(option)}>{option}</button>
              ))}
            </div>
          )}
          {phase === "results" && result && (
            <div className="glass p-4">
              <div className="text-xs uppercase tracking-[0.16em] text-gold2">{LEVEL_COPY[result.level].title}</div>
              <p className="mt-2 text-sm">Верно {result.correct} из {result.total}.</p>
              <p className="mt-2 text-sm text-cream/70">Это рекомендация для старта. Дальше Яппо подстроит уроки по вашим ответам. Тест не оценивает произношение и не определяет уровень CEFR.</p>
              <p className="mt-4 text-sm">Выбери спутника</p>
              <div className="mt-4 grid grid-cols-5 gap-1">
                {config?.mascots.filter(item => !item.secret || user?.mascots_unlocked?.includes(item.id) || user?.mascot === item.id).map((item) => (
                  <button key={item.id} type="button" aria-label={item.name} aria-pressed={mascot === item.id} onClick={() => setMascot(item.id)} className={`rounded-2xl border p-1 ${mascot === item.id ? "border-gold" : "border-white/10"}`}>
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
                onSubmit={(fields) => {
                  setBusy(true);
                  void ensureAccount(fields).catch((error: Error) => notify(error.message)).finally(() => setBusy(false));
                }}
              />
              {!user && <button type="button" className="text-sm" onClick={() => guestSignIn ? navigate(-1) : setPhase(age ? "time" : "age")}>Назад</button>}
              {!user && (
                <button type="button" className="text-sm text-gold2" onClick={() => setLoginMode((value) => !value)}>
                  {loginMode ? "Нет аккаунта — зарегистрироваться" : "Уже есть аккаунт — войти"}
                </button>
              )}
              {!user && ageReady && config?.demo && !inTelegram && (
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
                    .
                  </>
                ) : (
                  <>СБП или карта через RollyPay. {rubMonth} ₽ за месяц или {rubYear} ₽ за год без автопродления.</>
                )}
              </p>
            </div>
          )}
        </div>
        <div className="welcome-actions">
          {phase === "langs" && <>
            <GoldButton disabled={busy} onClick={() => void beginFirstLesson(false)}>
              {busy ? "Открываем урок…" : level === "start" ? "Начать с основ" : "Начать первый урок"}
            </GoldButton>
            <button type="button" className="welcome-tune" disabled={busy} onClick={() => setPhase("goal")}>
              Выбрать цель, уровень и время
            </button>
          </>}
          {phase === "goal" && <GoldButton onClick={() => setPhase("level")}>Дальше</GoldButton>}
          {phase === "level" && languages[0] === "en" && (
            <button type="button" className="choice-btn px-3 py-3 text-gold2" disabled={busy} onClick={() => void startQuiz()}>Проверить английский · 8 вопросов</button>
          )}
          {phase === "level" && <GoldButton disabled={busy} onClick={() => setPhase("time")}>Дальше</GoldButton>}
          {phase === "time" && <GoldButton disabled={busy} onClick={() => void beginFirstLesson(false)}>{busy ? "Открываем урок…" : "Начать первый урок"}</GoldButton>}
          {phase === "results" && result && (
            <GoldButton onClick={() => { setLevel(result.level); setPhase("time"); }}>Принять рекомендацию</GoldButton>
          )}
          {(phase === "quiz" || phase === "results") && (
            <button type="button" className="py-3 text-sm text-gold2" disabled={busy} onClick={() => setPhase("level")}>Выбрать уровень самому</button>
          )}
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
              <GoldButton onClick={() => void finish(false).then(() => navigate("/premium"))}>Смотреть Premium</GoldButton>
              <button type="button" className="text-sm text-gold2" disabled={busy} onClick={() => void finish(false)}>Начать бесплатно</button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
