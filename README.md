# FlowBoard

Multi-tenant SaaS project manager with PostgreSQL Row-Level Security (RLS), FastAPI, Celery, Redis, and React + Tailwind.

## Quick Start (Docker Compose)

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Start all services (PostgreSQL, Redis, FastAPI, Celery worker/beat, Vite frontend):
   ```bash
   docker compose up --build
   ```
3. Access:
   - Frontend: http://localhost:5173
   - API Docs (OpenAPI): http://localhost:8000/docs

Seeded demo accounts (password `Password123!`):
- `alice@acme.io` (Acme Corp, `owner`)
- `bob@acme.io` (Acme Corp, `member`)
- `carol@globex.io` (Globex Inc, `owner`)
- `dave@globex.io` (Globex Inc, `viewer`)

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | Non-superuser PostgreSQL URL (`flowboard_app`) for RLS enforcement | `postgresql+psycopg2://flowboard_app:flowboard_app@localhost:5432/flowboard` |
| `MIGRATION_DATABASE_URL` | Superuser PostgreSQL URL for Alembic migrations and seeding | `postgresql+psycopg2://postgres:postgres@localhost:5432/flowboard` |
| `REDIS_URL` | Redis URL for refresh tokens, rate limiting, and caching | `redis://localhost:6379/0` |
| `CELERY_BROKER_URL` | Redis broker URL for Celery worker and beat | `redis://localhost:6379/1` |
| `JWT_SECRET` | Secret key for signing JWT access and refresh tokens | `change-me-in-production-32-chars-min` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173` |
| `VITE_API_URL` | Backend base URL for the frontend | `http://localhost:8000` |

## Local Testing

```bash
cd backend
ruff check .
pytest -v
```
