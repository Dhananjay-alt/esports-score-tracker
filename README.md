# Esports Score & Standings Tracker

Turns BGMI match-result screenshots into per-match points tables and cumulative
tournament standings — with a **mandatory human review step** before anything is
saved. Screenshots are read by Gemini Vision; the backend matches squads to the
roster, applies a configurable scoring scheme, and surfaces an editable review
grid.

> Status: **Phase 0** — monorepo scaffold, FastAPI health route, Vite React
> shell, docker-compose (api + db), env/secrets config.

## Stack

| Layer    | Tech                                                              |
| -------- | ---------------------------------------------------------------- |
| Backend  | Python 3.12, FastAPI, SQLAlchemy, Alembic, Pydantic v2           |
| DB       | Postgres (local via Docker; Supabase in prod)                    |
| Storage  | Supabase Storage (raw screenshots)                               |
| AI       | Google Gemini (vision)                                           |
| Frontend | React + TypeScript + Vite, TanStack Query                        |

## Layout

```
score-tracker/
├── backend/            FastAPI service
│   ├── app/
│   │   ├── main.py         app + routers
│   │   ├── config.py       pydantic-settings (env-driven)
│   │   ├── database.py     engine, session, Base
│   │   ├── models.py       all 8 ORM tables
│   │   ├── schemas.py      Pydantic request/response models
│   │   ├── normalization.py IGN normalization (Unicode-aware)
│   │   ├── extraction.py   Groq vision: prompt, parse, validate, retry
│   │   ├── matching.py     set-based squad→team matching (RapidFuzz)
│   │   ├── merge.py        multi-screenshot merge/dedupe by placement
│   │   ├── scoring.py      placement + finish points (scheme-driven)
│   │   ├── standings.py    aggregate confirmed matches + tiebreakers
│   │   ├── exports.py      standings CSV + rendered PNG (Pillow)
│   │   ├── drafts.py       merge→match→score→persist draft results
│   │   ├── seed.py         default BGMI scoring scheme
│   │   ├── storage/        pluggable backends: local, supabase
│   │   └── routers/        scoring_schemes, tournaments, matches
│   ├── tests/              normalization, extraction, matching, merge, scoring, standings, exports
│   ├── alembic/            migrations (env + versions/)
│   ├── alembic.ini, pytest.ini
│   ├── requirements.txt, requirements-dev.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/           Vite + React + TS + TanStack Query + Router
│   └── src/
│       ├── pages/      HomePage, TournamentPage, MatchPage, StandingsPage
│       ├── components/ RosterEditor, SchemeForm, MatchesPanel, ReviewGrid
│       └── lib/        api, types, recent
├── docker-compose.yml  api + db
└── .env.example
```

## Architecture (target)

```
┌──────────┐   upload    ┌─────────────┐   extract    ┌────────────┐
│ Frontend │ ─────────▶  │  FastAPI    │ ───────────▶ │  Gemini    │
│ (Vite)   │ ◀───────── │  backend    │ ◀─────────── │  Vision    │
└──────────┘  review     └─────┬───────┘  squads JSON └────────────┘
     ▲                         │
     │ standings / table       │ normalize → match squad→team → score
     │                         ▼
     │                   ┌─────────────┐        ┌──────────────────┐
     └──────────────────│  Postgres   │        │ Supabase Storage │
        confirmed only   │ (Supabase)  │        │ (screenshots)    │
                         └─────────────┘        └──────────────────┘
```

## Local development (WSL2 / Ubuntu native)

Prerequisites inside WSL: Python 3.12, Node (via nvm), and Docker Desktop with
**WSL integration enabled** for the Ubuntu distro (Settings → Resources → WSL
integration).

### 1. Configure env

```bash
cp backend/.env.example backend/.env
```

### 2. Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# → http://localhost:8000/health   ·   docs at /docs
```

### 2b. Database migrations + seed

Start Postgres (`docker compose up -d db`), then from `backend/`:

```bash
alembic upgrade head     # create/upgrade schema
python -m app.seed       # seed the default "BGMI Standard" scoring scheme

# when models change:
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

### 2c. Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest                   # normalization (matching/scoring tests land in later phases)
```

### 3. Frontend (Vite)

```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173  (proxies /api → http://localhost:8000)
```

### Or run with Docker (api + db)

```bash
docker compose up --build
# api → http://localhost:8000   ·   db → localhost:5432
```

## Exports

Cumulative standings can be exported from the standings screen or directly:

```
GET /tournaments/{id}/standings/export.csv   # spreadsheet-ready CSV
GET /tournaments/{id}/standings/export.png    # rendered standings image
```

The PNG is drawn with Pillow (bundled DejaVuSans, no system fonts required).

## Conventions

- **Secrets** live only in `.env` files (git-ignored). Commit only `.env.example`.
- **Never** auto-commit extraction output to standings — the review step is
  mandatory.
- The scoring scheme is **editable config**, never hardcoded.
- IGNs may contain CJK, Devanagari, accents, and symbols — handled as Unicode
  end to end.

## Build phases

- [x] **Phase 0** — scaffold, health route, Vite shell, docker-compose, env
- [x] **Phase 1** — data model + Alembic migrations + seed scoring scheme
- [x] **Phase 2** — roster CRUD + roster editor UI
- [x] **Phase 3** — image upload + storage (local/Supabase) + hashing/dedupe
- [x] **Phase 4** — Groq vision extraction (prompt, parser, validation, retry)
- [x] **Phase 5** — normalization + set-based squad→team matching + merge
- [x] **Phase 6** — scoring + draft squad/player results + `/review`
- [x] **Phase 7** — review grid UI (edit, reassign, highlights) + confirm
- [x] **Phase 8** — match table + cumulative standings + tiebreakers
- [x] **Phase 9** — CSV + PNG standings export
- [ ] Phase 10 — auth (Supabase) + per-user scoping + roles
