# AI Medicine Availability Finder

A Python project — CLI **and** web app — backed by a real database, that
helps users find which nearby pharmacies have a medicine in stock (even
with typos or brand/generic mix-ups), get AI-suggested substitutes when
it's unavailable, see predictive restock alerts, and **find pharmacies
near their current location** using the browser's geolocation.

## What's in this version

- **Real database**, not flat files: PostgreSQL (a real database *server*,
  via Docker Compose) or SQLite (zero-setup, used automatically when you
  just run it locally) — same code, same API, either backend.
- **Expanded catalog**: 30 medicines across 15+ categories (antibiotics,
  antihistamines, antidiabetics, statins, antihypertensives, NSAIDs,
  supplements, and more), each with real substitute mappings.
- **8-pharmacy network** across real Chennai localities (Anna Nagar,
  T Nagar, Velachery, Adyar, Nungambakkam, Mylapore, Tambaram,
  Sholinganallur/OMR) with real latitude/longitude.
- **Geolocation-aware "nearby" search**: the web app asks the browser for
  your current location and ranks/filters results by real-world distance
  (Haversine formula), with an adjustable radius (2/5/10/25 km).

Two front-ends on top of the same AI + database engine:
- **`main.py`** — interactive terminal app (supports a `nearby <lat> <lng>` command)
- **`app.py`** — Flask web app with the geolocation UI

## Project structure

```
med_finder/
├── db.py             # DB abstraction: SQLite (stdlib) or PostgreSQL (psycopg2)
├── seed_data.py       # medicine catalog + pharmacy network (with lat/lng)
├── init_db.py         # creates schema + seeds data (idempotent, safe on every startup)
├── ai_matcher.py       # AI engine: fuzzy search, substitutes, forecasting, Haversine distance
├── main.py             # interactive CLI
├── demo.py             # scripted, non-interactive demo of every feature
├── app.py               # Flask backend + web app entry point
├── templates/index.html # single-page web app UI
├── static/
│   ├── css/style.css     # apothecary/prescription-label design system
│   ├── js/app.js          # frontend logic + geolocation
│   ├── manifest.json       # installable web-app manifest
│   └── icons/icon-192.png
├── Dockerfile
├── docker-compose.yml    # web app + PostgreSQL database server
├── entrypoint.sh          # waits for DB, initializes it, starts gunicorn
├── requirements.txt
└── README.md
```

## Quick start — no setup, uses SQLite automatically

```bash
pip install -r requirements.txt
python3 app.py
```

Open **http://127.0.0.1:5000**. A `medfinder.db` SQLite file is created
and seeded automatically on first run — nothing else to configure.

Or use the CLI:

```bash
python3 main.py
```

```
Search medicine > paracetamol
Search medicine > nearby 13.0850 80.2101      # set your location (Anna Nagar coords)
Search medicine > paracetamol                  # now ranked by distance
Search medicine > alerts
Search medicine > quit
```

Scripted demo (every feature, no input needed):

```bash
python3 demo.py
```

## Full setup — real PostgreSQL database server, via Docker

```bash
docker compose up --build
```

This starts **two containers**: a `postgres:16-alpine` database server
and the web app (behind `gunicorn`, a production WSGI server), wired
together with `DATABASE_URL`. Open **http://127.0.0.1:5000**.

The app waits for Postgres to become healthy, creates the schema, and
seeds the catalog automatically — same data as the SQLite path, just on
a real database server. Data persists in a named Docker volume
(`pgdata`) across restarts.

To point at your **own** existing Postgres server instead (no
docker-compose), just set `DATABASE_URL` before running:

```bash
export DATABASE_URL="postgresql://user:password@your-db-host:5432/medfinder"
python3 app.py
```

## Using the geolocation / nearby search

On the web app: click **"Use my location"** (the browser will ask for
permission), pick a radius, and search — results are ranked nearest-first
and distance is shown on every pharmacy row. There's also a dedicated
**Nearby Pharmacies** tab listing everything within radius, closest
first. If location access is denied or skipped, search still works
exactly as before, just without distance ranking.

### Web API

| Endpoint | Description |
|---|---|
| `GET /api/medicines` | List every known medicine name |
| `GET /api/search?q=<query>&lat=<lat>&lng=<lng>&radius_km=<n>` | Fuzzy search + availability + substitutes, optionally distance-ranked/filtered |
| `GET /api/pharmacies?lat=<lat>&lng=<lng>&radius_km=<n>` | Pharmacy network, or nearby-only + distance if lat/lng given |
| `GET /api/alerts?threshold_days=<n>` | Restock alerts under `n` days remaining |

Example:

```bash
curl "http://127.0.0.1:5000/api/search?q=azithromicin%20500&lat=13.0850&lng=80.2101&radius_km=6"
```

## How the search works

Every medicine's brand name, generic name, and known substitute names are
indexed as character n-grams (3–5 letters). A search query is vectorized
the same way and compared via cosine similarity (TF-IDF, scikit-learn),
so typos and partial/brand names still resolve correctly.

## How nearby-ranking works

`ai_matcher.haversine_km()` computes real-world great-circle distance
between the user's coordinates and each pharmacy's stored lat/lng.
Results are sorted (in-stock first, then nearest) and optionally filtered
to a radius — the same function powers both `/api/search` and
`/api/pharmacies`.

## How restock forecasting works

For each pharmacy/medicine pair, a straight line is fit to the last 14
days of unit sales (`numpy.polyfit`), the next day's demand is projected,
and current stock is divided by that estimate to get "days remaining."
Anything ≤ 5 days (or already at 0) is flagged as a restock alert.

## Extending this project

- Swap in a real pharmacy API/live inventory feed instead of the seeded demo data.
- Add a real map (e.g. Leaflet + OpenStreetMap tiles) instead of a distance-sorted list.
- Add user accounts, saved medicines, or SMS/email restock notifications.
- Replace the linear-regression forecaster with a proper time-series model (ARIMA, Prophet) for high-volume pharmacies.
- Deploy `docker-compose.yml` as-is to any Docker host (Render, Railway, a VPS) for a real public URL.
