# Yappo

Telegram Mini App for learning English (and more) with the parrot Яппо. Bot: [@YappoLang_Bot](https://t.me/YappoLang_Bot) · channel [@yappolang](https://t.me/yappolang).

Stack: FastAPI + SQLAlchemy + aiogram (`backend/`), Vite + React + TypeScript (`frontend/`), deployed on Render via Docker.

## Quick start
```bash
cp .env.example .env
cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload --port 8000
cd frontend && npm install && npm run dev
```
Tests: `cd backend && pytest` · build: `cd frontend && npm run build`.

## Docs
- [AGENTS.md](AGENTS.md) — full guide for Codex / agents
- [docs/PARTNER-PORTAL-SPEC.md](docs/PARTNER-PORTAL-SPEC.md)
- [docs/KNOWN-BUGS.md](docs/KNOWN-BUGS.md)
- [DEPLOY.md](DEPLOY.md), [docs/ADMIN_MINIAPP.md](docs/ADMIN_MINIAPP.md), [docs/STARS_API.md](docs/STARS_API.md), [docs/GAMES_WARDROBE_API.md](docs/GAMES_WARDROBE_API.md)

Private repository. Secrets are never stored here.
