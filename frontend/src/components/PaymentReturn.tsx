import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, syncBilling } from "../api";
import { useApp } from "../state";

export function usePaymentReturn(gift = false) {
  const [params] = useSearchParams();
  const order = params.get("order_id") || "";
  const { setUser } = useApp();
  const [retry, setRetry] = useState(0);
  const [status, setStatus] = useState({ note: "", busy: false, link: "", paid: false });

  useEffect(() => {
    if (!order) return;
    let stopped = false;
    let timer = 0;
    let tries = 0;
    const finish = (note: string, paid = false, link = "") => {
      if (!stopped) setStatus({ note, paid, link, busy: false });
    };
    setStatus({ note: "Проверяем оплату…", busy: true, link: "", paid: false });
    async function check() {
      try {
        const result = await syncBilling(order);
        if (stopped) return;
        if (result.order_id !== order || (gift ? result.plan !== "gift" : !["month", "year"].includes(result.plan || ""))) {
          return finish("Счёт не найден. Проверь, что вошёл в аккаунт покупки.");
        }
        if (result.user) setUser(result.user);
        if (result.state === "paid") {
          if (!gift) return finish(result.user?.premium ? "Оплата подтверждена. Premium открыт." : "Оплата подтверждена. Проверь срок доступа в профиле.", true);
          const data = await api<{ link: string; claimed: boolean }>("/api/gifts?order_id=" + encodeURIComponent(order));
          if (data.claimed) return finish("Подарок уже активирован.", true);
          if (data.link) return finish("Подарок оплачен. Отправь ссылку другу.", true, data.link);
        }
        if (result.state === "failed") return finish("Счёт закрыт. Если деньги списались, обратись в поддержку.");
      } catch {
        // The bank can confirm the order even when the browser loses its connection.
      }
      if (stopped) return;
      if (++tries < 6) timer = window.setTimeout(check, 3000);
      else finish("Пока нет подтверждения. Если деньги списались, не плати повторно.");
    }
    void check();
    return () => { stopped = true; window.clearTimeout(timer); };
  }, [order, retry, gift, setUser]);

  const notice = order && (
    <div role="status">
      <p>{status.note}</p>
      {!status.busy && !status.paid && <button type="button" className="nw-ghost" onClick={() => setRetry(n => n + 1)}>Проверить оплату</button>}
    </div>
  );
  return { notice, link: order && status.link, locked: Boolean(order && (status.busy || status.paid)) };
}
