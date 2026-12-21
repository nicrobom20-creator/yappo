import type { User } from "../types";

export function premiumStatusLine(user: Pick<User, "premium_until_label" | "premium_left" | "premium_until">) {
  const when = user.premium_until_label || "";
  const left = user.premium_left || "";
  if (when && left) return `Premium активен до ${when} · ${left}`;
  if (when) return `Premium активен до ${when}`;
  if (user.premium_until) return `Premium активен до ${user.premium_until.slice(0, 10)}`;
  return "Premium активен";
}

export function botLink(username?: string) {
  const name = (username || "YappoLang_Bot").replace(/^@/, "");
  return `https://t.me/${name}`;
}
