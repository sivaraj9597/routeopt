# RouteOpt — Delivery Route Optimizer

Plan multi-stop delivery routes that minimize distance or travel time while respecting **vehicle capacity** and **delivery time windows**, then visualize, compare and save them.

**Stack:** Python · FastAPI · SQLAlchemy · SQLite or PostgreSQL · Google OR-Tools (optional offline fallback) · Vanilla JavaScript · Leaflet + OpenStreetMap

```
routeopt/
├── backend/            FastAPI app (app/), tests (tests/)
│   └── app/            main.py (REST API) · solver.py (OR-Tools CVRPTW) · geo.py · models.py · schemas.py · seed.py
├── frontend/           Dependency-free JavaScript dashboard
├── docker-compose.yml  PostgreSQL 16
└── .env.example
```

## Quick start

Prerequisites: Python 3.10+ and Node.js 18+. SQLite is used for a local demo, so Docker/PostgreSQL and frontend package installation are not required.

```bash
# 1. Backend (http://localhost:8000, docs at /docs)
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# Optional: use SQLite for a local demo instead of PostgreSQL
# Linux/macOS:
export DATABASE_URL=sqlite:///./routeopt.db
# Windows PowerShell:
# $env:DATABASE_URL = "sqlite:///./routeopt.db"
uvicorn app.main:app --reload

# 2. Frontend (http://localhost:5173; proxies /api to :8000)
# In a second terminal:
cd frontend
npm run dev
```

Tables are created on startup, and 13 sample Bengaluru locations (1 depot + 12 stops) are inserted when the DB is empty (`SEED_ON_START=0` disables this). Use **Stops → Load sample data** to reset them, or `python -m app.seed`.

Try it: open the app → **Optimize** tab → 2 vehicles, capacity 30 → **Optimize routes**.

## Frontend build

The frontend has no npm dependencies. Build the static files with:

```bash
cd frontend
npm run build
```

The output is written to `frontend/dist`. For local development, `npm run dev` starts the included Node.js server and proxies `/api` requests to the backend on port 8000.

## Tests

```bash
cd backend && pytest
```
Tests use a throwaway SQLite file, so no PostgreSQL is needed. They cover the solver (capacity, time windows, unassigned handling, never worse than input order) and the API (validation, CRUD, single depot, geocoding errors, optimize/save/history).

**Offline development:** if Google OR-Tools is not installed, RouteOpt automatically uses a dependency-free insertion + 2-opt fallback that still enforces capacity and delivery time windows. The fallback is intended for local testing and offline demos; install the `ortools` requirement to use the full CVRPTW solver with Guided Local Search.

## How optimization works

`solver.py` models a Capacitated VRP with Time Windows in OR-Tools:

- **Objective:** arc cost = road-distance (metres) or travel minutes, selectable per plan.
- **Capacity:** a `Load` dimension caps total demand per vehicle.
- **Time windows:** a `Time` dimension tracks arrival; vehicles may wait for a window to open; service time is added per stop. Time is minutes after midnight, all vehicles depart at the chosen time.
- **Infeasible stops** (too heavy, window unreachable) are dropped with a large penalty and reported as `unassigned` rather than failing the plan.
- **Search:** `PATH_CHEAPEST_ARC` first solution + Guided Local Search, bounded by `time_limit_s` (default 3 s).
- **Comparison:** each result includes a baseline (served stops visited in the order entered, one vehicle) and `savings_pct`.

Distances are haversine × 1.3 (urban detour factor) at a configurable average speed. To use real road data, replace `geo.build_matrices` with OSRM or Google Distance Matrix; the solver only needs a metres matrix and a minutes matrix. Map lines connect stops directly (no turn-by-turn geometry).

## Geocoding

Addresses without coordinates are geocoded server-side with OpenStreetMap Nominatim (please respect its usage policy), or Google Geocoding if `GOOGLE_MAPS_API_KEY` is set. You can also click the map to set coordinates.

## REST API (`/api`, interactive docs at `/docs`)

| Method | Path | Purpose |
|---|---|---|
| GET/POST | `/locations` | List / create (geocodes if no lat/lng) |
| PUT/DELETE | `/locations/{id}` | Update / delete |
| POST | `/seed` | Replace locations with sample data |
| GET | `/geocode?q=` | Address lookup |
| POST | `/optimize` | Solve and (by default) save a plan |
| GET | `/routes`, `/routes/{id}` | Saved plans |
| DELETE | `/routes/{id}` | Delete a saved plan |

Example:
```bash
curl -X POST localhost:8000/api/optimize -H 'Content-Type: application/json' \
  -d '{"vehicles":2,"capacity":30,"objective":"time","start_min":480,"name":"Morning"}'
```

Errors are JSON `{"detail": ...}`: 422 for validation/infeasible input, 404 for missing records, 502 if the geocoder is unreachable.

## Configuration

| Variable | Default |
|---|---|
| `DATABASE_URL` | `postgresql+psycopg://routeopt:routeopt@localhost:5432/routeopt` |
| `CORS_ORIGINS` | `http://localhost:5173` (the frontend uses a same-origin API proxy in development) |
| `SEED_ON_START` | `1` |
| `GOOGLE_MAPS_API_KEY` | unset (uses Nominatim) |
| `API_URL` (frontend dev proxy) | `http://127.0.0.1:8000` |

## Production notes

Run `npm run build` and serve `frontend/dist` from a static host/reverse proxy that forwards `/api` to `uvicorn`. Add authentication and migrations (Alembic) before multi-user use; currently tables are created with `create_all`.

**Known scope limits:** route distances are estimated from straight-line distance with an urban detour factor; displayed map lines are straight segments, not road-following navigation. Address geocoding and map tiles require internet access. The application currently has no user authentication or database migration system.
