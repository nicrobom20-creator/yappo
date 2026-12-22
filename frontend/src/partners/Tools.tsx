import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { LinkRow, message, partnerApi, Payout, Profile, PromoBox, rub } from "./api";
import { Copy } from "./Dashboard";

function useCodes(enabled: boolean) {
  const [box, setBox] = useState<PromoBox | null>(null);
  const [error,setError] = useState("");
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    partnerApi<PromoBox>("/api/partners/promo-codes", {signal:controller.signal})
      .then(setBox).catch(reason => { if (!controller.signal.aborted) setError(message(reason)); });
    return () => controller.abort();
  }, [enabled]);
  return {box, setBox, error, setError};
}

export function PromoCodes({onFlash}: {onFlash:(text:string)=>void}) {
  const {box, setBox, error, setError} = useCodes(true);
  const [code,setCode] = useState("");
  const [busy,setBusy] = useState(false);
  async function change(id?: number, active?: boolean) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      setBox(await partnerApi<PromoBox>("/api/partners/promo-codes" + (id ? "/" + id : ""), {
        method:id ? "PATCH" : "POST", body:JSON.stringify(id ? {active} : {code}),
      }));
      if (!id) setCode("");
      onFlash(id ? "Статус изменён" : "Код создан");
    } catch (reason) { setError(message(reason)); }
    finally { setBusy(false); }
  }
  return <>
    <h1>Промокоды</h1>
    <p className="p-muted">От 4 до 16 символов. Подойдут латинские буквы, цифры, дефис и подчёркивание.</p>
    {box && <p>Активных кодов — {box.active} из {box.limit} · Уровень {box.tier}</p>}
    <form className="p-inline" onSubmit={e=>{ e.preventDefault(); void change(); }}>
      <input className="p-field" placeholder="Например TRAVEL-GO" aria-label="Промокод" minLength={4} maxLength={16}
        required value={code} onChange={e=>setCode(e.target.value.toUpperCase())} />
      <button className="p-btn" disabled={!box || busy || box.active >= box.limit}>Создать код</button>
    </form>
    {error && <p role="alert">{error}</p>}
    <div className="p-split">{box?.items.map(item => <article className="p-card" key={item.id}>
      <div className="p-row"><h2>{item.code}</h2><small>{item.active ? "Активен" : "Выключен"}</small></div>
      <p>Активаций {item.activations} · Учеников с покупками {item.paying_users} · Доход {rub(item.revenue)}</p>
      <p className="p-muted">За активацию — {item.reward.coins} монет{item.reward.premium_days ? " · Premium " + item.reward.premium_days + " дн." : ""}{item.reward.mascot ? " · секретный спутник" : ""}</p>
      <div className="p-row"><Copy text={item.code}/><button className="p-text" disabled={busy} onClick={()=>change(item.id,!item.active)}>{item.active ? "Отключить" : "Включить"}</button></div>
    </article>)}</div>
  </>;
}

export function Payouts({profile,update,onFlash}: {profile: Profile; update:(p:Profile)=>void; onFlash:(s:string)=>void}) {
  const [history, setHistory] = useState<Payout[] | null>(null);
  const [method, setMethod] = useState(profile.payout_method === "ton" ? "ton" : "rub");
  const [value,setValue] = useState("");
  const [error, setError] = useState("");
  const [busy,setBusy] = useState(false);
  const [confirm,setConfirm] = useState(false);
  type Result = {items:Payout[];profile:Profile};
  const url = "/api/partners/payouts";
  useEffect(() => {
    const controller = new AbortController();
    partnerApi<Result>(url, {signal:controller.signal})
      .then(data => { setHistory(data.items); update(data.profile); })
      .catch(reason => { if (!controller.signal.aborted) setError(message(reason)); });
    return () => controller.abort();
  }, [update]);
  const box = profile.balances;
  const min = profile.offer?.min_payout ?? "1000";
  const pending = history?.some(item => ["requested","approved"].includes(item.status));
  const blocked = profile.frozen ? "Выплаты на паузе. " + (profile.fraud_note || "Идёт проверка.")
    : pending ? "Предыдущая заявка ещё в работе." : !(Number(box?.available) >= Number(min)) ? "Минимум для вывода — " + rub(min)
    : !profile.payout_mask ? "Сначала укажите реквизиты." : value ? "Сохраните изменения реквизитов." : "";
  async function submit(request: boolean) {
    if (busy || !history || (request && (!confirm || blocked))) return;
    setBusy(true);
    setError("");
    try {
      if (request) {
        const data = await partnerApi<Result>(url, {method:"POST",body:JSON.stringify({amount:""})});
        setHistory(data.items);
        update(data.profile);
        onFlash("Заявка на выплату отправлена");
      } else {
        const data = await partnerApi<Profile>("/api/partners/requisites", {
          method:"POST",body:JSON.stringify({method,requisites:value.trim()}),
        });
        update(data);
        setValue("");
        onFlash("Реквизиты сохранены");
      }
    } catch (reason) { setError(message(reason)); }
    finally { setBusy(false); setConfirm(false); }
  }
  return <>
    <h1>Выплаты</h1>
    <p className="p-muted">Выплаты 1-го и 15-го числа · Удержание {profile.offer?.hold_days ?? 14} дн. · Вывод от {rub(min)}</p>
    {error && <p className="p-warning" role="alert">{error} {!history && <a href="/partners/payouts">Обновить</a>}</p>}
    <div className="p-split">
      <article className="p-card">
        <h2>Доступно к выводу</h2><div className="p-sum">{rub(box?.available)}</div>
        <p>На удержании · {rub(box?.held)}</p><p>Выплачено · {rub(box?.paid)}</p>
        {Number(box?.reserved)>0 && <p>В заявках · {rub(box?.reserved)}</p>}
        {Number(box?.debt)>0 && <p>Удержано за возвраты · {rub(box?.debt)}</p>}
        <p className="p-muted">{blocked || "На реквизиты " + profile.payout_mask}</p>
        {confirm && !blocked ? <div className="p-row">
          <button className="p-btn" disabled={busy} onClick={()=>submit(true)}>Подтвердить {rub(box?.available)}</button>
          <button className="p-ghost" disabled={busy} onClick={()=>setConfirm(false)}>Отмена</button>
        </div> : <button className="p-btn" disabled={!!blocked || busy || !history} onClick={()=>setConfirm(true)}>Запросить выплату</button>}
      </article>
      <form className="p-card" onSubmit={e=>{e.preventDefault();void submit(false);}}>
        <h2>Реквизиты</h2>
        <p className="p-muted">{profile.payout_mask || "Пока не указаны"}</p>
        <fieldset disabled={busy || pending || !history || confirm}>
          <div className="p-seg">{["rub","ton"].map(m => <button key={m} type="button" aria-pressed={method===m}
            onClick={()=>{ if (method!==m) {setMethod(m);setValue("");} }}>{m==="rub"?"Карта или СБП":"USDT в TON"}</button>)}</div>
          <input className="p-field" placeholder={method==="ton"?"Адрес кошелька":"Карта или телефон СБП"} aria-label="Реквизиты" value={value}
            maxLength={255} autoComplete="off" onChange={e=>setValue(e.target.value)} required />
          <button className="p-ghost" disabled={!value.trim()}>Сохранить реквизиты</button>
        </fieldset>
      </form>
    </div>
    <h2 className="p-heading">История выплат</h2>
    {!history && !error && <p role="status">Загружаем историю…</p>}
    {history?.length===0 && <p className="p-muted">Пока нет заявок на выплату.</p>}
    {history?.map(item=><div key={item.id} className="p-row p-metric"><span>{item.created_at} · {item.mask}</span>
      <b>{rub(item.amount)}</b><span>{labelStatus(item.status)} {item.paid_at}</span></div>)}
  </>;
}
function labelStatus(status: string) {
  if (status === "paid") return "Выплачено";
  if (status === "approved") return "Одобрено";
  if (status === "rejected") return "Отклонено";
  return "На проверке";
}

const templates = [
  ["Английский", "Как заказать кофе с собой по-английски? В Yappo можно отрепетировать диалог в кофейне прямо в Telegram."],
  ["Путешествия", "Кафе, дорога, отель. В Yappo можно потренировать фразы, которые пригодятся в поездке. Откройте первый урок в Telegram."],
  ["Учёба и работа", "Есть несколько минут между делами? Попробуйте короткий разговорный урок с Яппо прямо в Telegram."],
  ["Короткий пост", "Попробуйте говорить по-английски с Яппо в Telegram."],
];
const sizes = [[1080,1080],[1080,1920],[1280,720]];

function Banners({code,link}:{code:string;link:string}) {
  const [images,setImages] = useState<string[]>([]);
  const [error,setError] = useState(false);
  useEffect(()=>{
    let active=true;
    const art = new Image();
    art.src="/partners-art/phase-0.webp";
    setImages([]);
    setError(false);
    Promise.all([art.decode(),document.fonts.ready]).then(()=>{
      if (!active) return;
      setImages(sizes.map(([w,h])=>{
        const canvas=document.createElement("canvas");
        canvas.width=w; canvas.height=h;
        const ctx=canvas.getContext("2d")!;
        const g=ctx.createLinearGradient(0,0,w,h);
        g.addColorStop(0,"#251374");g.addColorStop(.5,"#080717");g.addColorStop(1,"#681344");
        ctx.fillStyle=g;
        ctx.fillRect(0,0,w,h);
        const size=Math.min(w*.96,h*.97);
        ctx.drawImage(art,w-size,(h-size*.83)*.5,size,size*.83);
        ctx.fillStyle="#fff";
        ctx.font="700 "+Math.round(w*.047)+"px Unbounded, sans-serif";
        ctx.fillText("Yappo",w*.055,h*.105);
        ctx.font="500 "+Math.round(w*.039)+"px Onest, sans-serif";
        ctx.fillText("Английский в Telegram",w*.055,h*.18);
        if(code) ctx.fillText("Промокод "+code,w*.055,h*.862,w*.89);
        ctx.font="500 "+Math.round(w*.032)+"px Onest, sans-serif";
        ctx.fillText(link.replace("https://",""),w*.055,h*.937,w*.89);
        return canvas.toDataURL("image/png");
      }));
    }).catch(()=>{if(active)setError(true);});
    return ()=>{active=false;};
  },[code,link]);
  if(error) return <p role="alert">Не удалось создать баннеры. Обновите страницу.</p>;
  return <div className="p-banners">{images.map((src,i)=>{
    const label=sizes[i].join("×");
    return <a key={i} href={src} download={"Yappo-"+label+".png"}><img src={src} alt="" />Скачать PNG · {label}</a>;
  })}</div>;
}

export function Materials({links,codesEnabled,pending}:{links:LinkRow[];codesEnabled:boolean;pending:boolean}) {
  const {box,error}=useCodes(codesEnabled);
  const [linkId,setLinkId]=useState(links[0]?.id);
  const [code,setCode]=useState("");
  const [index,setIndex]=useState(0);
  const link=links.find(item=>item.id===linkId)?.url || "";
  const text=useMemo(()=>[templates[index][1],link,code && "Промокод "+code].filter(Boolean).join("\n"),[index,link,code]);
  return <>
    <h1>Материалы</h1>
    <p className="p-muted">{pending ? "После одобрения сюда добавится партнёрская ссылка." : "Выберите площадку и текст для публикации."}</p>
    <div className="p-split">
      {!!links.length && <label>Ссылка<select className="p-field" value={linkId} onChange={e=>setLinkId(+e.target.value)}>
        {links.map(item=><option key={item.id} value={item.id}>{item.title} · {item.code}</option>)}
      </select></label>}
      {!pending && !link && <Link className="p-ghost" to="/partners/links">Создать ссылку</Link>}
      {codesEnabled && <label>Промокод<select className="p-field" value={code} onChange={e=>setCode(e.target.value)}>
        <option value="">Без кода</option>{box?.items.filter(item=>item.active).map(item=><option key={item.id}>{item.code}</option>)}
      </select></label>}
    </div>
    {error && <p role="alert">{error}</p>}
    <div className="p-card">
      <div className="p-seg">{templates.map(([name],i)=><button key={i} aria-pressed={i===index} onClick={()=>setIndex(i)}>{name}</button>)}</div>
      <p className="p-template">{text}</p><Copy text={text} title="Скопировать текст" />
    </div>
    <section className="p-card p-short">
      <video controls playsInline preload="none" poster="/partners-art/london-quiz.webp" src="/partners-art/london-quiz.mp4"
        aria-label="Мини-урок в автобусе"/>
      <div>
        <h2>Где мне выйти?</h2>
        <p>Вертикальное видео · 12 секунд · 720 × 1280</p>
        <p className="p-muted">Предложите подписчикам выбрать между get on и get off. Ответ появится через четыре секунды.</p>
        <a className="p-btn" href="/partners-art/london-quiz.mp4" download="Yappo-London.mp4">Скачать видео</a>
        {!!link && <Copy title="Скопировать подпись" text={["Как по-английски спросить в автобусе, где выйти? Выберите ответ в ролике и попробуйте пройти три остановки в Лондоне вместе с Яппо.", link, code && "Промокод "+code].filter(Boolean).join("\n")}/>}
      </div>
    </section>
    {link && <Banners link={link} code={code} />}
  </>;
}
