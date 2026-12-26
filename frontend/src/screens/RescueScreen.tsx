import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, api, haptic } from "../api";
import { ArrowLeft, Check, Coins, Fire, ShieldCheck } from "../components/icons";
import { useApp } from "../state";
import type { User } from "../types";
import "./rescue.css";

type Step = { place: string; context: string; prompt: string; options: string[]; answer: number; meanings: string[]; hint: string };
type Practice = {
  lesson: { id: string; minutes: number; steps: Step[] };
  shield: { day: string; open: boolean; eligible: boolean; held_today: boolean; protected: boolean;
    streak: number; cost: number; free_left: number; monthly: number; coins: number; premium: boolean };
};
type Result = { user: User; paid?: number; xp?: number; missed?: number };

function unit(n: number, one: string, few: string, many: string) {
  if (n % 100 >= 11 && n % 100 <= 14) return many;
  return n % 10 === 1 ? one : n % 10 >= 2 && n % 10 <= 4 ? few : many;
}

export function RescueScreen() {
  const { user, setUser } = useApp();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [data, setData] = useState<Practice>();
  const [mode, setMode] = useState<"intro" | "practice" | "shield" | "done">("intro");
  const [attempt, setAttempt] = useState(0);
  const [answers, setAnswers] = useState<number[]>([]);
  const [first, setFirst] = useState<number[]>([]);
  const [picked, setPicked] = useState<number>();
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController>();
  const offer = params.get("shield") === "1";
  const leave = () => navigate("/", {replace:true, state:{skipShield:true}});

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 12000);
    let disposed = false;
    setError("");
    setData(undefined);
    setBusy(false);
    setAnswers([]);
    setFirst([]);
    setPicked(undefined);
    setResult(undefined);
    api<Practice>("/api/shield", {signal:controller.signal}).then(response => {
      if (disposed) return;
      if (!response.lesson?.steps?.length || !response.shield) throw new Error();
      setData(response);
      setMode(offer && response.shield.eligible ? "shield" : "intro");
    }).catch(() => {
      if (!disposed) setError("Не удалось загрузить практику. Проверь соединение и попробуй снова.");
    }).finally(() => clearTimeout(timer));
    return () => {
      disposed = true;
      controller.abort();
      clearTimeout(timer);
      pending.current?.abort();
      pending.current = undefined;
    };
  }, [attempt, offer, user?.id, user?.language]);

  const at = answers.length;
  const step = data?.lesson.steps[at];
  const correct = step && picked === step.answer;
  const shield = data?.shield;
  const cost = shield?.free_left ? 0 : shield?.cost;
  const count = result?.user.streak ?? shield?.streak ?? user?.streak ?? 0;
  const retry = () => setAttempt(n => n + 1);

  useEffect(() => {
    if (error) document.querySelector(".rescue-error")?.scrollIntoView({block:"nearest"});
  }, [error]);

  function pick(index: number) {
    if (!step || correct || pending.current || index === picked) return;
    setFirst(prev => prev.length > at ? prev : [...prev, index]);
    setPicked(index);
    haptic(index === step.answer ? "success" : "light");
  }

  async function save(protect: boolean) {
    if (!data || !shield || pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError("");
    const timeout = window.setTimeout(() => controller.abort(), 12000);
    try {
      const body = protect ? {day:shield.day, expected_cost:cost}
        : {lesson_id:data.lesson.id, first, answers:[...answers, picked]};
      const saved = await api<Result>(protect ? "/api/shield" : "/api/rescue/complete", {
        method:"POST", body:JSON.stringify(body), signal:controller.signal,
      });
      if (pending.current !== controller) return;
      setUser(current => current?.id === saved.user.id ? saved.user : current);
      setResult(saved);
      setMode("done");
      haptic("success");
    } catch (reason) {
      if (pending.current === controller) setError(reason instanceof ApiError
        ? reason.message : "Нет подтверждения от сервера. Проверь соединение и повтори.");
    } finally {
      clearTimeout(timeout);
      if (pending.current === controller) {
        pending.current = undefined;
        setBusy(false);
      }
    }
  }

  function next() {
    if (!data || !correct || picked === undefined || pending.current) return;
    if (at + 1 === data.lesson.steps.length) return void save(false);
    setAnswers([...answers, picked]);
    setPicked(undefined);
  }

  const canStart = Boolean(shield?.open);
  const back = () => {
    if (mode === "shield") { setError(""); setMode("intro"); }
    else leave();
  };
  return <main className={"rescue-session " + mode}>
    <header>
      <button type="button" aria-label="Назад" onClick={back} disabled={busy}><ArrowLeft size={21}/></button>
      <h1>Серия</h1>
      <b><Fire size={20} weight="fill"/>{count} {unit(count, "день", "дня", "дней")}</b>
    </header>
    {!data && !error && <p role="status">Загружаю практику…</p>}
    {error && <div className="rescue-error" role="alert">
      {error}<button onClick={retry}>Обновить данные</button>
    </div>}
    {data && shield && mode === "intro" && <>
      <section className="rescue-hero">
        <img src="/journey/map-book.webp" alt=""/>
        <small>{user?.language_name}</small>
        <h2>{shield.held_today ? (shield.protected ? "Щит уже действует" : "Занятие учтено")
          : canStart ? "Два коротких диалога" : count ? "Время для практики" : "Начни свою серию"}</h2>
        <p>{shield.held_today ? "На сегодня всё готово. Можно вернуться к урокам в удобное время."
          : canStart ? data.lesson.steps.filter((_,i) => i % 2 === 0).map(row => row.place).join(" · ")
          : shield.eligible ? "Короткий урок открывается в 21:00 по твоему времени. Практика дня доступна уже сейчас."
          : "Для начала достаточно одного занятия. Выбери удобный темп."}</p>
        {canStart && <small>{data.lesson.steps.length} реплики · {data.lesson.minutes} минуты · +8 XP</small>}
      </section>
      <button className="rescue-primary" onClick={() => {
        if (canStart) setMode("practice");
        else if (shield.held_today) leave();
        else navigate("/daily");
      }}>{canStart ? "Начать практику" : shield.held_today ? "К карте" : "Практика дня"}</button>
      {shield.eligible && <button className="rescue-option" onClick={() => setMode("shield")}>
        <ShieldCheck size={25}/><span>Щит на сегодня<small>{shield.free_left ? `Осталось в Premium · ${shield.free_left} из ${shield.monthly}` : `Баланс · ${shield.coins} ${unit(shield.coins,"монета","монеты","монет")}`}</small></span>
        <b>{cost === 0 ? "В Premium" : `${cost} монет`}</b>
      </button>}
    </>}
    {data && shield && mode === "shield" && cost !== undefined && <>
      <section className="rescue-hero">
        <ShieldCheck size={76} weight="fill"/>
        <h2>Щит на сегодня</h2>
        <p>Можно взять выходной. Щит сохранит текущую серию до конца дня без добавления опыта.</p>
        {cost === 0 ? <small>В Premium осталось {shield.free_left} из {shield.monthly} щитов на этот месяц. Монеты не спишутся.</small>
          : <small><Coins size={18}/> На счету {shield.coins} {unit(shield.coins,"монета","монеты","монет")}</small>}
      </section>
      {cost > shield.coins ? <p role="status">Для щита нужно {cost} монет. Их можно получить за уроки и игры.</p>
        : <button className="rescue-primary" disabled={busy} onClick={() => void save(true)}>
          {busy ? "Проверяю…" : cost === 0 ? "Использовать щит Premium" : `Потратить ${cost} монет`}
        </button>}
      <button className="rescue-back" disabled={busy} onClick={back}>Вернуться к практике</button>
    </>}
    {data && mode === "practice" && step && <>
      <div className="rescue-track">
        <progress value={at + Number(!!correct)} max={data.lesson.steps.length} aria-label="Прогресс"/>
        <span>{at+1} / {data.lesson.steps.length}</span>
      </div>
      <section className="rescue-task">
        {step.place && <small>{step.place} · {user?.language_name}</small>}
        {step.context && <p lang={user?.language}>{step.context}</p>}
        <h2>{step.prompt}</h2>
      </section>
      <div className="rescue-choices" role="group" aria-label="Выбери реплику">
        {step.options.map((option, i) => <button key={option} type="button" lang={user?.language}
          aria-pressed={picked === i} disabled={!!correct || busy} className={picked !== i ? "" : correct ? "right" : "wrong"}
          onClick={() => pick(i)}>
          {option}{correct && picked === i && <Check size={21}/>}
        </button>)}
      </div>
      <div className="rescue-feedback" role="status">
        {picked === undefined ? "Выбери реплику по смыслу."
          : correct ? <><b>Верно! </b>{step.hint || "Так и можно ответить."}</>
          : <>{step.meanings?.[picked] && <>Это «{step.meanings[picked]}». </>}Попробуй другой вариант.</>}
      </div>
      <button className="rescue-primary" onClick={next} disabled={!correct || busy}>
        {busy ? "Сохраняю…" : at + 1 === data.lesson.steps.length ? "Завершить практику" : "Дальше"}
      </button>
    </>}
    {result && mode === "done" && <>
      <section className="rescue-hero">
        <Check size={62}/>
        <h2>{result.paid !== undefined ? "Щит действует" : result.xp ? "Практика завершена" : "Сегодня уже учтено"}</h2>
        <p>{result.paid !== undefined ? result.paid ? `Списано ${result.paid} монет. Остаток — ${result.user.coins}.` : "Щит Premium использован без списания монет."
          : result.xp ? `+${result.xp} XP. ${result.missed ? "Фразы для повторения сохранены в ошибках." : "Все реплики с первого раза."}`
          : "Повторного начисления опыта нет."}</p>
      </section>
      <button className="rescue-primary" onClick={leave}>К карте</button>
      {!!result.missed && <button className="rescue-back" onClick={() => navigate("/mistakes")}>Повторить ошибки</button>}
    </>}
  </main>;
}
