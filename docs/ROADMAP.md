# Yappo — Product & Growth Roadmap (for Codex)

Owner-approved roadmap (2026-12-21) for turning Yappo into a high-retention, viral, profitable Telegram Mini App.
**Important pricing rule:** keep the current subscription pricing (**199 ₽/month** and **1 999 ₽/year** — do NOT discount the annual plan below 1 999 ₽; the owner considers it already affordable).

---

## Priority 0 — Fix First-30-Seconds Drop-Off (In Progress)
Before scaling traffic, eliminate everything that breaks the first impression:
- Fix all 14 bugs and visual glitches listed in `docs/KNOWN-BUGS.md` (unreadable age onboarding screen, `/pet` infinite loading, old light `<CityScene>` banner overlapping night screens, broken World screen layout, `mistakes_post` saving correct answers as mistakes, etc.).
- **Frictionless first-minute onboarding:** new user opens the bot → completes a 60-second interactive micro-lesson and gets an immediate win → only then picks goal/profile.

## Priority 1 — Partner Portal 50% (In Progress)
See `docs/PARTNER-PORTAL-SPEC.md` for full specification:
- Email/phone + strong password auth (no Telegram login), email 6-digit code via SMTP, phone verification via `@YappoLang_Bot` contact share.
- 50% lifetime net revenue share (`t.me/YappoLang_Bot?start=p_<code>`), multiple links, 14-day hold, payouts twice a month (card/SBP or USDT TON, min 1 000 ₽).
- Applications & payout requests routed to `@Yappoadmin_bot` with Approve/Reject/Mark paid buttons + admin mini app "Партнёры" tab.
- `/partner` command and link in `@YappoLang_Bot` description and `@yappolang` channel description.

## Priority 2 — Killer Feature: "Звонок с Яппо" (Voice Call Upgrade)
Make voice practice the #1 reason users subscribe and share:
- Remember the user's past mistakes and adapt call difficulty/topics to their level.
- After every call, generate a concise **post-call breakdown**:
  - Top 3 mistakes + natural native phrasing.
  - **Shareable Accent / Speaking Score Card** (e.g. *"7.8/10 — почти лондонец"*) optimized for Telegram Stories (`shareToStory`) and forwarding to friends.

## Priority 3 — Built-In Telegram Virality (Zero-CAC Growth)
- **One-Click Friend Duel:** shareable deep link (`"Спорим, обгоню тебя в английском за 60 секунд?"`) that launches a live/async head-to-head duel directly inside Telegram with zero downloads.
- **Friend Streak (Парная серия):** pair up with a friend; if one misses a day, both lose the shared streak — organic mutual accountability.
- **Interactive Bot Chat Quizzes:** replace dry "time to study" reminders with witty, in-character messages from Yappo containing a 1-tap inline quiz button right inside the Telegram chat.

## Priority 4 — Smarter Monetization & Funnel Analytics
- **3-day free Premium trial** offered right after the user completes their first lesson (peak motivation), without requiring a card upfront.
- **Contextual paywalls at high-intent moments:** when the 3-minute free daily call hits its limit mid-conversation, or when a Streak Shield saves a streak.
- **Highlight the annual plan (1 999 ₽/year)** clearly alongside 199 ₽/month to maximize upfront cash flow for marketing.
- **Built-in funnel analytics** (in DB + admin mini app): track `app_open` → `onboarding_done` → `first_lesson_done` → `day2_return` → `paywall_view` → `checkout_start` → `paid`, broken down by partner link (`p_<code>`), so every drop-off is visible in numbers.

## Infrastructure Notes (Updated 2026-12-21)
- **Production DB:** migrated to free **Neon Postgres 16** (project `yappo`, ID `floral-recipe-20558972`, region `aws-eu-central-1` Frankfurt). Render service `srv-dbuq5j2jnfac73e0oukg` connects via direct `DATABASE_URL` with `sslmode=require`.
- **UI/UX rule:** All new features and UI changes must match the approved night redesign and be shown as a mockup to the owner before shipping major visual changes. Never mention AI-assisted development in user-facing copy.
