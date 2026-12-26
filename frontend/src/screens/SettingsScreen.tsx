import { StylePicker, VoicePicker } from "../components/Presentation";
import { MusicSettings } from "../components/MusicControls";
import { DailyGoal } from "../components/DailyGoal";
import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { AccountFields } from "../components/AccountFields";
import { Companion } from "../components/Companion";
import { ArrowLeft, Check } from "../components/icons";
import "./preferences.css";
import { setLessMotion, useMotionPreference } from "../lib/motion";
import { useApp } from "../state";
import type { MascotId, User } from "../types";

const ZONES: Record<string, string> = {
  UTC: "Всемирное время (UTC)",
  "Europe/Kaliningrad": "Калининград",
  "Europe/Moscow": "Москва",
  "Europe/Samara": "Самара",
  "Asia/Yekaterinburg": "Екатеринбург",
  "Asia/Omsk": "Омск",
  "Asia/Novosibirsk": "Новосибирск",
  "Asia/Irkutsk": "Иркутск",
  "Asia/Yakutsk": "Якутск",
  "Asia/Vladivostok": "Владивосток",
  "Asia/Kamchatka": "Камчатка",
};

export function SettingsScreen() {
  const motion = useMotionPreference();
  const { user, config, setUser, notify } = useApp();
  const navigate = useNavigate();
  const { hash } = useLocation();
  const back = () => navigate(hash === "#language" ? "/" : "/profile", { replace: true });
  useEffect(() => {
    if (hash === "#language") document.getElementById("language")?.scrollIntoView();
  }, [hash]);
  const [goal, setGoal] = useState(user?.daily_goal || 15);
  const initialTime = user?.reminders === false ? "" : user?.reminder_time || "";
  const [time, setTime] = useState(initialTime);
  const [hour, minute] = time.split(":");
  const [zone, setZone] = useState(user?.timezone || "Europe/Moscow");
  const [language, setLanguage] = useState(user?.language || "fr");
  const [mascot, setMascot] = useState<MascotId>((user?.mascot || "parrot") as MascotId);
  const [busy, setBusy] = useState(false);
  const [kids, setKids] = useState(Boolean(user?.kids_mode));
  const [voice, setVoice] = useState(Boolean(user?.consent_voice));
  const [privateProfile, setPrivateProfile] = useState(Boolean(user?.private_profile));

  async function save() {
    if (busy) return;
    setBusy(true);
    try {
      const next = await api<User>("/api/settings", {
        method: "PATCH",
        body: JSON.stringify({
          daily_goal: goal === user?.daily_goal ? undefined : goal,
          reminders: time === initialTime ? undefined : Boolean(time),
          reminder_time: time && time !== user?.reminder_time ? time : undefined,
          timezone: zone === user?.timezone ? undefined : zone,
          kids_mode: kids === Boolean(user?.kids_mode) ? undefined : kids,
          consent_voice: voice === Boolean(user?.consent_voice) ? undefined : voice,
          private_profile: privateProfile === Boolean(user?.private_profile) ? undefined : privateProfile,
          language: language === user?.language ? undefined : language,
          mascot: mascot === user?.mascot ? undefined : mascot,
        }),
      });
      setUser(next);
      notify("Сохранено");
      back();
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "Не сохранилось");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="preferences">
      <header>
        <button type="button" disabled={busy} onClick={back} aria-label="Назад"><ArrowLeft size={21}/></button>
        <h1>Настройки</h1>
        <button type="button" className="prefs-save" onClick={save} disabled={busy}>{busy ? "Сохраняем…" : "Сохранить"}</button>
      </header>
      <div className="prefs-body">
        <StylePicker />
        <VoicePicker language={language} allowTest={!!user?.consent_voice && voice}/>
        <label className="prefs-consent">
          <input type="checkbox" checked={voice} onChange={event => setVoice(event.target.checked)} />
          Разрешаю обработку голоса для распознавания речи
        </label>
        {voice !== Boolean(user?.consent_voice) && <p className="prefs-note" role="status">
          Нажми «Сохранить», чтобы {voice ? "включить микрофон в заданиях и разговорах" : "отключить распознавание голоса"}.
        </p>}
        <h2 className="mt-5 mb-2 font-bold">Минут в день</h2>
        <DailyGoal value={goal} onChange={setGoal} />
        <MusicSettings />
        <div className="glass mt-3 px-4 py-3">
          <label className="flex min-h-10 items-center justify-between gap-3 text-sm font-bold">
            Меньше движения
            <input type="checkbox" className="h-5 w-5 accent-emerald-400"
              checked={motion.reduced} disabled={motion.system} onChange={event => setLessMotion(event.target.checked)} />
          </label>
          <p className="text-xs text-cream/75">{motion.system
            ? "Включено в настройках устройства."
            : "Персонажи меняют выражение лица без анимации. Настройка действует на этом устройстве."}</p>
        </div>
        <h2>Напоминания</h2>
        <p className="prefs-note">Выбери время или отключи напоминания. Если урок уже пройден, Яппо не напишет.</p>
        <fieldset className="mt-3">
          <legend className="text-xs text-cream/60">Время напоминания</legend>
          <div className="mt-1 flex items-center gap-2">
            <select aria-label="Часы" className="glass flex-1 p-3" value={hour}
              onChange={event => setTime(event.target.value ? `${event.target.value}:${minute || "00"}` : "")}>
              <option value="">Выключено</option>
              {Array.from({ length: 24 }, (_, i) => <option key={i}>{String(i).padStart(2, "0")}</option>)}
            </select>
            {time && <>
              <span>:</span>
              <select aria-label="Минуты" className="glass flex-1 p-3" value={minute}
                onChange={event => setTime(`${hour}:${event.target.value}`)}>
                {Array.from({ length: 60 }, (_, i) => <option key={i}>{String(i).padStart(2, "0")}</option>)}
              </select>
            </>}
          </div>
        </fieldset>
        <label className="mt-3 block text-xs text-cream/60">
          Часовой пояс
          <select value={zone} onChange={(event) => setZone(event.target.value)} className="glass mt-1 w-full bg-black/40 px-3 py-3 text-cream">
            {!ZONES[zone] && <option value={zone}>{zone}</option>}
            {Object.entries(ZONES).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
        <label className="mt-4 flex items-center gap-3 text-sm">
          <input type="checkbox" checked={kids} onChange={(event) => setKids(event.target.checked)} />
          Детский режим: крупнее кнопки и спокойнее текст
        </label>
        <label className="mt-4 flex items-center gap-3 text-sm">
          <input type="checkbox" checked={privateProfile} onChange={event => setPrivateProfile(event.target.checked)} />
          Скрыть меня в рейтингах других учеников
        </label>
        <h2 id="language">Язык</h2>
        <div className="mt-2 grid gap-2">
          {config?.languages.map((item) => (
            <button key={item.code} onClick={() => setLanguage(item.code)} className="prefs-language" aria-pressed={language === item.code}>
              {item.name} · {item.city}{language === item.code && <Check size={18}/>}
            </button>
          ))}
        </div>
        <h2>Спутник</h2>
        <div className="prefs-friends">
          {config?.mascots.filter(item => !item.secret || user?.mascots_unlocked?.includes(item.id) || user?.mascot === item.id).map((item) => (
            <button key={item.id} onClick={() => setMascot(item.id)} aria-pressed={mascot === item.id}>
              <Companion mascot={item.id} pose={mascot === item.id ? "wave" : "idle"} className="h-16 w-full" />
              <div className="text-[10px]">{item.name}</div>
            </button>
          ))}
        </div>
        {user?.has_telegram && !user.email && (
          <details className="glass mt-5 p-4">
            <summary>Привязать почту для входа на других устройствах</summary>
            <p className="my-2 text-sm">Придумай пароль для Yappo. Прогресс и Premium останутся в этом аккаунте.</p>
            <AccountFields optional loginMode={false} busy={busy} onSubmit={fields => {
              setBusy(true);
              void api<User>("/api/auth/link", { method: "POST", body: JSON.stringify(fields) })
                .then(next => { setUser(next); notify("Почта привязана"); })
                .catch((error: Error) => notify(error.message))
                .finally(() => setBusy(false));
            }} />
          </details>
        )}
      </div>
    </main>
  );
}
