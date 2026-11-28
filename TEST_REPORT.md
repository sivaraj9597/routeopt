# RouteOpt verification report

Verification was performed in an offline Linux environment on 2026-11-29.

## Backend

- Python bytecode compilation: **passed** (`python -m compileall -q app tests`).
- Automated tests: **10 passed** (`python -m pytest -v`).
- API smoke test: **passed**.
  - `GET /api/health`: HTTP 200.
  - `POST /api/seed`: inserted 13 sample locations.
  - `POST /api/optimize`: HTTP 200; generated and saved a plan.
  - `GET /api/routes`: returned saved route history.
- Tests and smoke checks used SQLite; PostgreSQL was not required.

### Solver note

Google OR-Tools was not installed, and package downloads were unavailable because this environment has no network access. The backend includes an offline fallback (capacity/time-window-aware insertion heuristic with feasible 2-opt improvements). The 10 passing tests exercised this fallback, **not** the full OR-Tools Guided Local Search solver. When `ortools` is installed from `backend/requirements.txt`, the original OR-Tools solver remains the preferred implementation.

## Frontend

- `npm run build`: **passed** using the included dependency-free Node.js build script.
- `npm run dev`: **passed**; the frontend served its HTML and JavaScript with HTTP 200.
- API proxy smoke test: **passed**; `/api/health` returned `{"status":"ok"}`, `/api/locations` returned 13 seeded locations, and `/api/routes` returned a list.
- JavaScript syntax checks: **passed** (`node --check src/main.js` and `node --check scripts/dev-server.mjs`).
- The frontend uses vanilla JavaScript and does not require Vite, React, or `npm install`.
- A full interactive browser session was not available, so visual rendering and map interactions have not been manually verified. Leaflet tiles and external fonts still require internet access.

## Remaining environment-dependent verification

- Install Python requirements (including OR-Tools and the PostgreSQL driver) in an online environment to verify the full production dependency set.
- Start PostgreSQL with Docker Compose to verify the PostgreSQL connection specifically.
