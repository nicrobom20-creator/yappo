import { useEffect, useState } from "react";
import { api } from "../api";
import { useApp } from "../state";
import { AdminPartners } from "./AdminPartners";

import { ChartBarIcon } from "@phosphor-icons/react/dist/csr/ChartBar";
import { UsersIcon } from "@phosphor-icons/react/dist/csr/Users";
import { WalletIcon } from "@phosphor-icons/react/dist/csr/Wallet";
import { PaperPlaneTiltIcon } from "@phosphor-icons/react/dist/csr/PaperPlaneTilt";
import { HandshakeIcon } from "@phosphor-icons/react/dist/csr/Handshake";
import { ShieldCheckIcon } from "@phosphor-icons/react/dist/csr/ShieldCheck";
import { ArrowClockwiseIcon } from "@phosphor-icons/react/dist/csr/ArrowClockwise";
import { Stats, OpenPeople, useRead } from "./admin/shared";
import { Overview } from "./admin/Overview";
import { People, Target } from "./admin/People";
import { Money, Team } from "./admin/Operations";
import "./admin/admin.css";

const tabs = [
  ["stats", "Обзор", ChartBarIcon], ["people", "Люди", UsersIcon],
  ["money", "Деньги", WalletIcon], ["channel", "Канал", PaperPlaneTiltIcon],
  ["partners", "Партнёры", HandshakeIcon],
] as const;
type Tab = typeof tabs[number][0] | "team";

export function AdminScreen() {
  const { user, error, notify } = useApp();
  const [tab, setTab] = useState<Tab>("stats");
  const [target, setTarget] = useState<Target>({segment: "all"});
  const [revision, bump] = useState(0);
  const [post, setPost] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [photoUrl, setPhotoUrl] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [sending, setSending] = useState(false);
  const postSize = Array.from(post.trim()).length;
  const postLimit = photo ? 1000 : 3500;
  const photoError = photo && photo.size > 5_000_000 ? "Фото больше 5 МБ" : "";
  const blocked = sending || !postSize || postSize > postLimit || !!photoError;
  const access = user?.access;


  const owner = access?.role === "owner";
  const stats = useRead<Stats>(access && (tab === "stats" || tab === "money") ? "/api/admin/stats" : "");
  const info = useRead<{channel: string}>(access && tab === "channel" ? "/api/admin/stats/days" : "");
  const channel = info.data?.channel || "";
  const people: OpenPeople = (segment, id, language) => {
    setTarget({segment, id, language});
    setTab("people");
    window.scrollTo(0, 0);
  };
  function navigate(to: Tab) {
    if (to === "people") { people("all"); bump(n => n + 1); }
    else { setTab(to); window.scrollTo(0, 0); }
  }
  useEffect(() => {
    if (!photo) {
      setPhotoUrl("");
      return;
    }
    const url = URL.createObjectURL(photo);
    setPhotoUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  if (!user || !access) {
    return (
      <div className="grid min-h-dvh place-items-center px-6 text-center">
        <div>
          <h1 className="font-display text-4xl">Нет доступа</h1>
          <p className="mt-2 text-sm text-[#f3f6ee]/70">{error || "Эта панель только для администраторов Yappo."}</p>
        </div>
      </div>
    );
  }

  async function sendPost(path: string) {
    if (blocked) return;
    const body = new FormData();
    body.append("text", post);
    if (photo) body.append("photo", photo);
    setSending(true);
    try {
      await api(path, { method: "POST", body });
      notify(path.endsWith("preview") ? "Пост отправлен тебе в бот" : `Опубликовано в ${channel}`);
      setConfirming(false);
    } finally {
      setSending(false);
    }
  }


  return (
    <main className="adm">
      <header className="adm-head">
        <button className="adm-brand" aria-label="Yappo · Обзор" onClick={() => navigate("stats")}>
          <svg width="32" height="32" viewBox="0 0 32 32" fill="currentColor" aria-hidden="true">
            <path d="M1 4h6Q11 4 13 8l3 6-5 9zM22 4h9L19 26q-1 2-4 2h-6z"/>
          </svg>
          yappo <span>admin</span>
        </button>
        <button className="adm-icon" aria-label="Обновить" onClick={() => {stats.refresh(); info.refresh(); bump(n => n + 1);}}>
          <ArrowClockwiseIcon size={20}/></button>
        <button className="adm-icon" aria-label="Доступ и журнал" aria-pressed={tab === "team"} onClick={() => navigate("team")}>
          <ShieldCheckIcon size={21}/></button>
      </header>
      <div className="adm-spread adm-title">
        <h1>{tab === "team" ? "Доступ" : tabs.find(item => item[0] === tab)?.[1]}</h1>
        <span>{owner ? "Владелец" : "Администратор"}</span>
      </div>
      {stats.state}
      {tab === "stats" && stats.data && <Overview key={revision} stats={stats.data} people={people} owner={owner}/>}
      {tab === "people" && <People key={revision} owner={owner} target={target} refreshStats={stats.refresh}/>}
      {tab === "money" && stats.data && <Money stats={stats.data} people={people} owner={owner}/>}
      {tab === "team" && <Team key={revision} access={access}/>}
      {tab === "partners" && owner && <AdminPartners key={revision} notify={notify}/>}
      {info.state}
      {tab === "channel" && channel && (
        <div className="mt-4">
          <label className="text-xs text-[#f3f6ee]/60" htmlFor="channel-post">Текст поста</label>
          <textarea id="channel-post" className="admin-field mt-1 min-h-32 w-full" value={post} onChange={(event) => setPost(event.target.value)} placeholder="Что публикуем в канал" />
          <div className="adm-spread adm-muted">
            <span>{photo ? "Подпись к фото" : "Текст"}</span>
            <span className={postSize > postLimit ? "adm-danger" : ""}>{postSize} / {postLimit}</span>
          </div>
          {postSize > postLimit && <p role="alert">Сократи текст{photo ? " или убери фото" : ""}, чтобы он поместился целиком.</p>}
          {photoError && <p role="alert">{photoError}</p>}
          <label className="admin-choice mt-2 block cursor-pointer">
            {photo ? photo.name : "Фото, если нужно"}
            <input className="sr-only" key={photo ? "chosen" : "empty"} type="file" accept="image/*" onChange={(event) => setPhoto(event.target.files?.[0] || null)} />
          </label>
          {photo && <button className="adm-link" onClick={() => setPhoto(null)}>Убрать фото</button>}
          <p className="mt-4 text-xs uppercase tracking-[0.14em] text-[#c6f54a]">Как увидят в канале</p>
          <article className="admin-card mt-2 overflow-hidden">
            {photoUrl && <img src={photoUrl} alt="" className="max-h-56 w-full object-cover" />}
            <div className="p-4">
              <div className="text-xs text-[#c6f54a]">{channel}</div>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed">{post || "Текст появится здесь"}</p>
            </div>
          </article>
          <div className="mt-4 grid gap-2">
            <button className="admin-btn h-12" type="button" disabled={blocked} onClick={() => void sendPost("/api/admin/channel/preview").catch((reason: Error) => notify(reason.message))}>
              Предпросмотр мне
            </button>
            <button className="admin-btn h-12" type="button" disabled={blocked} onClick={() => setConfirming(true)}>
              Опубликовать в {channel}
            </button>
          </div>
        </div>
      )}

      {confirming && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-40 grid place-items-end bg-black/60 px-4 pb-28">
          <div className="admin-card w-full max-w-[480px] mx-auto p-4">
            <p className="font-display text-2xl">Опубликовать этот пост в {channel}?</p>
            <p className="mt-1 text-sm text-[#f3f6ee]/70">Его увидят подписчики канала.</p>
            <div className="mt-4 grid grid-cols-2 gap-2">
              <button type="button" className="admin-choice" onClick={() => setConfirming(false)}>Отмена</button>
              <button type="button" className="admin-btn h-12" disabled={blocked} onClick={() => void sendPost("/api/admin/channel/publish").catch((reason: Error) => notify(reason.message))}>Опубликовать</button>
            </div>
          </div>
        </div>
      )}


      <nav className="adm-nav" aria-label="Управление">
        {tabs.filter(([id]) => id !== "partners" || owner).map(([id, name, Icon]) =>
          <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => navigate(id)}>
            <Icon size={23} weight={id === tab ? "fill" : "regular"}/>{name}
          </button>)}
      </nav>
    </main>
  );
}
