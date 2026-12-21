# AGENTS.md — guide for Codex and other coding agents

## What Yappo is
Telegram bot **@YappoLang_Bot** + Telegram Mini App for learning languages (main: English) from Russian. UI is **Russian only**. Owner product of VRAEL STUDIO. Channel: **@yappolang**. Private admin bot: **@Yappoadmin_bot** (also admin Mini App).

## Repo layout
- `backend/` — Python 3.12, FastAPI app in `backend/app/` (`main.py` = all HTTP routes incl. `/api/partners/*`, `bot.py` = aiogram learner bot, `admin_bot.py`/`admin_service.py`/`admin_channel.py` = admin bot & channel posting, `payments.py` = RollyPay, `stars.py` = Telegram Stars, `partners.py` = partner ledger, `models.py` = SQLAlchemy models, `db.py` = engine + `init_db`, `config.py` = settings, `course_*.py` = course content, `speech.py`/`tts.py`/`llm.py` = voice & AI chat).
- `backend/tests/` — pytest suite (`pytest.ini` in `backend/`).
- `frontend/` — Vite + React 18 + TypeScript Mini App (react-router, framer-motion, three/@react-three, Rive). Static art in `frontend/public/`.
- `docs/` — API notes (`ADMIN_MINIAPP.md`, `GAMES_WARDROBE_API.md`, `STARS_API.md`, `PLAN_conversations_lessons.md`), `PARTNER-PORTAL-SPEC.md`, `KNOWN-BUGS.md`, `ROADMAP.md` (owner-approved growth & product roadmap).
- `Dockerfile` (node:22 builds frontend → python:3.12 serves API + built static from `/app/static`), `render.yaml`, `docker-compose.yml`, `DEPLOY.md`, `.env.example`.

## Commands
```bash
cp .env.example .env          # DEMO_MODE=true, empty BOT_TOKEN for local
cd backend && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
pytest                         # from backend/
cd frontend && npm install
npm run dev                    # vite on :5173
npm run build                  # tsc --noEmit && vite build
```
Always run `pytest` and `npm run build` before committing.

## Database
SQLAlchemy 2, SQLite locally, Postgres (psycopg 3) in production; `DATABASE_URL` is normalized to `postgresql+psycopg://`. **No Alembic.** `init_db()` in `backend/app/db.py` runs `create_all` plus hand-written `_migrate_*` functions that ADD missing columns (create_all never alters existing tables). Rule: new table → just add a model; new column on an existing table → add it to the matching `_migrate_*` dict with SQLite + Postgres types. Never drop/rename columns.
Tables: users, trial_grants, duels, word_cards, owned_items, progress, usage_days, xp_events, achievements, payments, mistakes, game_results, game_rounds, premium_reminders, payment_events, channel_posts, admins, partners, partner_links, partner_clicks, partner_accruals, partner_payouts, partner_logins, referral_rewards.

## Deploy (Render + Neon)
- Service `srv-dbuq5j2jnfac73e0oukg`, live URL https://yappo-8jvt.onrender.com, Docker runtime, health check `/health`.
- Live commit at time of writing: `ea7ede8` (night redesign). Code here corresponds to `4db550a` (adds partner ledger `39b534c` + partial partner cabinet/admin tab `4db550a`, NOT yet deployed).
- **Production Postgres:** free **Neon Postgres 16** (project `yappo`, ID `floral-recipe-20558972`, region `aws-eu-central-1` Frankfurt), connected via direct `DATABASE_URL` with `sslmode=require` (migrated from Render Postgres on 2026-12-21).
- Telegram webhook: `PUBLIC_BASE_URL/webhooks/telegram` (BOT_MODE=webhook).

## Payments
- **RollyPay** (card/СБП): Premium 199 ₽/month, 1999 ₽/year (keep annual price at 1999 ₽). Premium only activates after a verified `payment.paid` webhook; refunds/chargebacks handled.
- **Telegram Stars**: 150 / 1500 stars, subscriptions cancellable (/subscription).

## Environment variables (names only — values live ONLY in Render, never commit them)
- `BOT_TOKEN`
- `BOT_USERNAME`
- `BOT_MODE`
- `WEBAPP_URL`
- `WEBAPP_SHORT_NAME`
- `PUBLIC_BASE_URL`
- `ADMIN_TELEGRAM_ID`
- `ADMIN_BOT_TOKEN`
- `OWNER_TELEGRAM_ID`
- `YAPPO_CHANNEL`
- `APP_SECRET`
- `DATABASE_URL`
- `DEMO_MODE`
- `PUBLIC_DEMO`
- `EXPOSE_DOCS`
- `FREE_LESSONS_PER_DAY`
- `FREE_CHAT_MESSAGES_PER_DAY`
- `LLM_PROVIDER`
- `LLM_API_KEY`
- `LLM_BASE_URL`
- `LLM_MODEL`
- `GEMINI_API_KEY`
- `GEMINI_MODEL`
- `GEMINI_STT_FALLBACK`
- `STT_API_KEY`
- `STT_BASE_URL`
- `STT_MODEL`
- `ROLLYPAY_API_KEY`
- `ROLLYPAY_SIGNING_SECRET`
- `ROLLYPAY_TEST`
- `ROLLYPAY_API_URL`
- `PREMIUM_MONTH_RUB`
- `PREMIUM_YEAR_RUB`
- `PREMIUM_MONTH_DAYS`
- `PREMIUM_YEAR_DAYS`
- `STARS_PRICE_MONTH`
- `STARS_PRICE_YEAR`
- `REFERRAL_JOIN_XP`
- `REFERRAL_PREMIUM_DAYS`
- `PARTNER_SHARE`
- `PARTNER_HOLD_DAYS`
- `PARTNER_MIN_PAYOUT_RUB`
- `PARTNER_STARS_FEE_RATE`
- `PARTNER_ROLLYPAY_FEE_RATE`
- `REMINDER_POLL_SECONDS`
- `WEBHOOK_MAX_AGE_SECONDS`
- `STATIC_DIR`
- `VITE_API_URL (frontend, build time)`

## Product rules
- All user-facing text in Russian; tone friendly; mascot parrot Яппо.
- Current visual style = "night" redesign (`.night` / `.nw` classes). New screens must follow it.
- Never mention that the product/site was built with AI in client-facing text.
- UI/feature changes: owner approves a mockup first. Bug fixes are fine.
- Never commit secrets, `.env`, databases.
- See `docs/ROADMAP.md` for the owner-approved product & growth roadmap.
