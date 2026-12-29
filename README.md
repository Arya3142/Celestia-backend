# Celestia — Python FastAPI Backend

> **Explore. Design. Simulate. Discover.**

Standalone Python 3.12+ FastAPI backend serving verified planetary data, a curated NASA mission catalogue, live official NASA scientific APIs, six server-validated educational mini-games, a rule-based mission simulation engine, and owner-scoped persistent results.

> **Runtime Note:** Google AI Studio Build mode runs Node.js natively and **cannot execute Python**. This `backend/` folder is kept completely independent so you can sync it to GitHub, verify it locally with Python 3.12 + `pytest`, and deploy it as a container on **Google Cloud Run**.

---

## 1. Architecture Overview

```text
React + TypeScript Frontend (Firebase Hosting)
        │  HTTPS + explicit CORS (credentials) + HttpOnly cookie
        ▼
Celestia FastAPI Service (Google Cloud Run)
  ├── Middleware: Request ID, body-size cap, security headers, rate limiter, TrustedHost, CORS
  ├── Catalog Routes: /api/planets, /api/dwarf-planets, /api/missions  ──► Supabase PostgreSQL
  ├── NASA Proxy Routes: /api/nasa/*  ──► Bounded TTL Cache ──► Official NASA APIs (server-side key)
  ├── Educational Games: /api/games/*  ──► Server-side scoring engines (6 games)
  ├── Mission Simulator: /api/simulations  ──► Rule-based compatibility/event engine
  └── Results Store: /api/results  ──► Owner-scoped, server-derived persistence
```

---

## 2. Verified Official NASA Integrations (Checked December 2026)

| Celestia Route | Official NASA Endpoint | Auth | Notes |
| --- | --- | --- | --- |
| `GET /api/nasa/apod` | Primary: `https://api.nasa.gov/planetary/apod`<br>Fallback: `https://science.nasa.gov/wp-json/wp/v2/apod-basic` | `NASA_API_KEY` (primary) / keyless (fallback) | Falls back only to NASA's official Science APOD feed if `api.nasa.gov` returns 5xx. Never invents data. |
| `GET /api/nasa/images/search` | `https://images-api.nasa.gov/search` | Keyless | NASA Image and Video Library API. |
| `GET /api/nasa/asteroids` | `https://api.nasa.gov/neo/rest/v1/feed` | `NASA_API_KEY` | Enforces NeoWs max 7-day range. Mirrors official CNEOS/NeoWs classification only. |
| `GET /api/nasa/earth-imagery` | `https://epic.gsfc.nasa.gov/api/natural` | Keyless | DSCOVR EPIC full-disk Earth archive PNG URLs. |
| `GET /api/nasa/events` | `https://eonet.gsfc.nasa.gov/api/v3/events` | Keyless | Earth Observatory Natural Event Tracker v3. |
| `GET /api/nasa/space-weather` | `https://ccmc.gsfc.nasa.gov/DONKI-API/get/{FLR\|CME\|GST\|IPS\|SEP}` | Keyless | Uses the current CCMC DONKI API path (replaces legacy `api.nasa.gov/DONKI/*` which returns 404). |

Retired APIs intentionally **not** used: Mars Rover Photos API, legacy Earth Imagery API.

Rate limits: `DEMO_KEY` allows **30 req/hr & 50 req/day** per IP. A free registered key from [https://api.nasa.gov/](https://api.nasa.gov/) allows **1,000 req/hr**.

---

## 3. Local Setup (Python 3.12+)

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your Supabase PostgreSQL `DATABASE_URL`, a free `NASA_API_KEY`, and a strong `SESSION_SIGNING_SECRET`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### Database Migrations & Seeding (Supabase PostgreSQL)

1. In Supabase, create a project on the **Free** tier.
2. Copy the PostgreSQL connection string from *Connect → Direct or Pooler URI* (append `?sslmode=require`).
3. Create a least-privilege application database role if desired (do **not** expose Supabase service-role keys to the frontend).
4. Run Alembic migrations and seed verified datasets:

```bash
alembic upgrade head
python -m app.database.seed
```

To update scientific records or missions later, edit `app/data/*.json` and re-run `python -m app.database.seed` (the script is idempotent).

### Run Locally

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

Interactive OpenAPI docs (disabled automatically when `ENVIRONMENT=production`):
- `http://localhost:8080/docs`
- `http://localhost:8080/openapi.json`

---

## 4. Automated Testing

All tests mock external NASA calls using `httpx.MockTransport` and run against an isolated temporary SQLite database.

```bash
cd backend
pytest -v
```

---

## 5. Exact API Contract & Examples

All endpoints return a consistent envelope:

**Success:**
```json
{
  "success": true,
  "data": {},
  "meta": {
    "source": "NASA",
    "last_updated": "2026-12-29T08:00:00Z"
  }
}
```

**Error:**
```json
{
  "success": false,
  "error": {
    "code": "EXTERNAL_SERVICE_UNAVAILABLE",
    "message": "The requested scientific data is temporarily unavailable."
  }
}
```

### Endpoint Reference

- `GET /api/health` — Returns `{ status, service, tagline, version, database }` (503 if DB is unreachable).
- `GET /api/planets` — Returns all 8 planets ordered from the Sun.
- `GET /api/planets/{id}` — Returns full verified metric record + linked NASA missions (e.g. `/api/planets/mars`).
- `GET /api/dwarf-planets` — Returns Ceres, Pluto, Haumea, Makemake, and Eris.
- `GET /api/missions?search=&destination=&status=&type=&sort=&page=1&limit=20` — Curated, expandable NASA mission catalogue (paginated with `page`, `limit`, `total`, `total_pages`).
- `GET /api/missions/{id}` — Returns full mission record with destination list and NASA link.
- `GET /api/nasa/apod?date=YYYY-MM-DD` — Astronomy Picture of the Day.
- `GET /api/nasa/images/search?search=apollo&page=1&limit=12` — NASA Image and Video Library search.
- `GET /api/nasa/asteroids?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` — NASA NeoWs feed (max 7 days).
- `GET /api/nasa/earth-imagery?limit=10` — DSCOVR EPIC natural-color Earth imagery metadata + PNG URLs.
- `GET /api/nasa/events?status=open&limit=20` — NASA EONET v3 natural events.
- `GET /api/nasa/space-weather?type=CME&start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` — NASA CCMC DONKI events (`FLR`, `CME`, `GST`, `IPS`, `SEP`, max 31 days).
- `GET /api/session`, `POST /api/session`, `POST /api/session/revoke` — Persistent, expiring, revocable HttpOnly guest session cookie lifecycle (no raw token returned in JSON).
- `GET /api/games` — Lists all 6 educational mini-games.
- `GET /api/games/{game_id}/questions?difficulty=easy|medium|hard` — Public questions/scenarios (server strips `answer_key`).
- `POST /api/games/{game_id}/attempts` — Submits answers/moves/designs/packets/matches. Rejects client-supplied `score`. Returns `server_score`, `attempt_status`, `explanation`, and sets the `HttpOnly` `celestia_session` cookie if none exists.
- `GET /api/games/{game_id}/attempts/{attempt_id}` — Owner-scoped attempt lookup via cookie.
- `GET /api/simulations/destinations` — Canonical list of all 14 supported destinations (8 planets, 5 dwarf planets, Moon).
- `POST /api/simulations` — Runs the rule-based educational mission simulator across all 14 destinations and persists the event timeline.
- `GET /api/simulations/{id}` — Returns simulation details (requires matching `HttpOnly` session cookie).
- `POST /api/results` — Body: `{"result_type": "game" | "simulation", "source_record_id": "<uuid>"}`. Copies score strictly from the server-computed record owned by the caller's cookie session.
- `GET /api/results/{id}` — Returns saved result (requires matching `HttpOnly` session cookie).
- `DELETE /api/results/{id}` — Allows guest owner to delete their saved result.

### Example Requests

```bash
# Submit Planet Identification quiz attempt
curl -X POST http://localhost:8080/api/games/planet-identification/attempts \
  -H "Content-Type: application/json" \
  -d '{"difficulty":"easy","answers":{"pi-easy-1":"venus","pi-easy-2":"jupiter"}}'

# Run Mars mission simulation
curl -X POST http://localhost:8080/api/simulations \
  -H "Content-Type: application/json" \
  -d '{
    "mission_name":"Ares Pathfinder",
    "destination":"mars",
    "scientific_objectives":["Search for subsurface ice"],
    "spacecraft":"small-orbiter",
    "instruments":["camera","spectrometer"],
    "power_system":"solar-high-eff",
    "comms_system":"xband-medium",
    "fictional_budget":120
  }'
```

---

## 6. Docker & Google Cloud Run Deployment

```bash
cd backend

# Build container locally
docker build -t celestia-api:latest .

# Test container locally (binds to 0.0.0.0:8080)
docker run --rm -p 8080:8080 --env-file .env celestia-api:latest

# Deploy to Google Cloud Run (replace REGION, PROJECT_ID, and origin/host values)
gcloud run deploy celestia-api \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --min-instances 0 \
  --max-instances 2 \
  --cpu 1 \
  --memory 512Mi \
  --set-env-vars "ENVIRONMENT=production,DEBUG=false,FRONTEND_ORIGINS=https://your-frontend.web.app,ALLOWED_HOSTS=celestia-api-xxxxx.run.app" \
  --set-secrets "DATABASE_URL=celestia-db-url:latest,NASA_API_KEY=celestia-nasa-key:latest,SESSION_SIGNING_SECRET=celestia-session-secret:latest"
```

After deployment (Render or Cloud Run), verify health and CORS preflight:
```bash
curl https://<YOUR-BACKEND-URL>/api/health

# CORS preflight OPTIONS check
curl -i -X OPTIONS https://<YOUR-BACKEND-URL>/api/planets \
  -H "Origin: https://your-frontend.web.app" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: Content-Type, Authorization"
```

On **Render**, set the `FRONTEND_ORIGINS` environment variable to a comma-separated list of exact allowed origins (no trailing slashes, no wildcards), e.g.:
```text
FRONTEND_ORIGINS=http://localhost:3000,http://localhost:5173,https://your-frontend-domain.com
```
*(In production, include only your real frontend origins and omit localhost unless actively testing locally against the deployed backend.)*

---

## 7. Security & Privacy Checklist

- [x] Secrets loaded exclusively via Pydantic `BaseSettings` / environment variables / Secret Manager.
- [x] No `.env` committed; `.env.example` contains placeholders only; `.dockerignore` excludes `.env*`.
- [x] Wildcard CORS (`*`) and `DEBUG=true` rejected at startup when `ENVIRONMENT=production`.
- [x] TrustedHostMiddleware, hardened security headers (`nosniff`, `DENY`, `HSTS` in prod, strict `CSP`), and request body size limit (`128 KiB`).
- [x] Parameterized SQLAlchemy 2 queries only; no raw SQL concatenation.
- [x] Safe JSON error envelopes; no internal stack traces or database URLs leaked.
- [x] Secret redaction applied in structured JSON logs (`api_key` and PostgreSQL passwords).
- [x] Server-side game & simulation scoring (`extra="forbid"` rejects client-supplied scores).
- [x] Guest mode collects zero personal information (no names, emails, phones, or passwords).
- [x] Persistent opaque guest session tokens hashed with SHA-256 in PostgreSQL (`guest_sessions`), delivered strictly via `HttpOnly` cookies (`Secure` + `SameSite=None` in prod), with expiry, revocation, and `Origin` CSRF checks.
- [x] React frontend requests to session-scoped endpoints must use `credentials: 'include'`.
- [x] `DELETE /api/results/{id}` supports user-initiated deletion; target data retention is `DATA_RETENTION_DAYS=90` (schedule a periodic cleanup job on Cloud Scheduler/Supabase pg_cron if running in production).

---

## 8. Free-Tier Cost & Operational Caveats

- **Google Cloud Run** requires a Google Cloud billing account attached even when staying within the free monthly allowance. **Budget alerts notify you—they are NOT a hard spending cap.**
- **Supabase Free** projects pause after prolonged inactivity (typically 7 days) and have limited connection counts; this backend uses small pool defaults (`pool_size=5`, `max_overflow=5`).
- **In-memory caching & rate limiting** are zero-cost and per-container instance. For globally strict multi-instance rate limiting, add Cloud Armor or an external cache later.
- **No background workers or polling loops** are started to keep scale-to-zero effective (`--min-instances 0`).
