# Battle Results Parser

Reads screenshots of a game's battle results, performs OCR via Mistral vision models, and parses the data into structured form stored in Postgres. Currently supports Total War titles (Medieval 2 and Warhammer 3).

A screenshot is uploaded to the API, classified by game, then the player's kill values and the enemy's deployed-strength values are extracted and saved. Results are returned as JSON and listed on a small web page.

## Project layout

```
results_parser/
├── backend/            # FastAPI app (Poetry project)
│   ├── app/
│   │   ├── main.py     # API endpoints
│   │   ├── ocr.py      # Mistral pipeline (classify → extract)
│   │   ├── prompts.py  # per-game extraction prompts
│   │   ├── db.py       # SQLAlchemy model + engine
│   │   └── static/     # upload page
│   ├── docker-compose.yml  # local Postgres 16
│   ├── .env.example
│   └── pyproject.toml
├── notebooks/          # original Jupyter notebook (API_ViT.ipynb)
└── assets/             # sample screenshots for testing
```

## Requirements

- Python ≥ 3.12
- [Poetry](https://python-poetry.org/) ≥ 2.0
- Docker with Compose (for the local Postgres)
- A [Mistral API key](https://console.mistral.ai/)

## Installation

```bash
cd backend
poetry install
cp .env.example .env
```

Edit `.env` and set your API key:

```
MISTRAL_API_KEY=your-key-here
DATABASE_URL=postgresql+psycopg://results_parser:results_parser@localhost:5432/results_parser
```

The default `DATABASE_URL` matches the docker-compose Postgres below; only change it if you point at another database.

## Database

The app needs a Postgres instance reachable at `DATABASE_URL`. Two ways to run one locally:

### Option A — Docker (recommended)

From `backend/`:

```bash
docker compose up -d     # start Postgres 16 in the background
docker compose ps        # check it is running
docker compose logs db   # inspect logs if something is wrong
```

This starts a `postgres:16` container with user, password, and database all set to `results_parser`, listening on `localhost:5432`. Data persists in the `pgdata` Docker volume across restarts. The default `DATABASE_URL` in `.env.example` matches this setup — nothing else to configure.

### Option B — native local Postgres (no Docker)

If you already have (or prefer) Postgres installed directly on your machine:

```bash
# Ubuntu/Debian install, if needed
sudo apt install postgresql

# create the user and database
sudo -u postgres psql -c "CREATE USER results_parser WITH PASSWORD 'results_parser';"
sudo -u postgres psql -c "CREATE DATABASE results_parser OWNER results_parser;"
```

The default `DATABASE_URL` works unchanged (`localhost:5432`). If your local Postgres uses a different port, user, or password, adjust it in `.env`:

```
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:PORT/DBNAME
```

Don't run both options at once on port 5432 — the Docker container can't bind the port if a native Postgres already occupies it (change the port mapping in `docker-compose.yml`, e.g. `"5433:5432"`, if you need both).

In all cases the `analysis_results` table is created automatically when the API starts — no migrations to run.

## Running

Start the database (see above), then the API from `backend/`:

```bash
poetry run uvicorn app.main:app --reload --port 8001
```

Open http://localhost:8001/ and drop a screenshot on the page, or use the API directly:

```bash
# analyze a screenshot
curl -X POST -F file=@../assets/2004111.webp http://localhost:8001/analyze

# list stored results (newest first)
curl http://localhost:8001/results
```

Interactive API docs are at http://localhost:8001/docs.

### Example response

```json
{
  "id": 1,
  "created_at": "2026-08-20T14:30:00+00:00",
  "player": "",
  "filename": "2004111.webp",
  "game": "Warhammer 3 Total War",
  "kill_values": [12, 34, 0, 7],
  "enemy_deployed_values": [120, 96],
  "total_killed": 53,
  "total_deployed": 216
}
```

`player` is stored empty for now (not yet extracted from the screenshot).

## Stopping

```bash
docker compose down        # stop Postgres (data is kept in the pgdata volume)
docker compose down -v     # stop Postgres and delete the data
```

## Deployment

### Vercel (with free Neon Postgres)

Vercel auto-detects a FastAPI instance named `app` at `app/main.py`, which is exactly this project's layout — the whole API becomes a single Vercel Function.

**1. Push the project to a Git host**

```bash
git init
git add .
git commit -m "Battle Results Parser"
git remote add origin <your-github-repo-url>
git push -u origin main
```

(`.env` is gitignored, so the API key never leaves your machine.)

**2. Export `requirements.txt`**

Poetry is used for local development (`pyproject.toml` declares the dependencies, `poetry.lock` pins the exact versions that were tested). Vercel's Python builder, however, does not read Poetry files — the only dependency format it installs natively is a plain `requirements.txt`. The bridge is Poetry's export command, which converts the lockfile into that format:

```bash
# one-time setup: the export command is a plugin in Poetry 2.x
# (if Poetry was installed with pipx, inject is more reliable than `poetry self add`,
# which can corrupt Poetry's own environment while self-updating)
pipx inject poetry poetry-plugin-export

# from backend/: generate requirements.txt from poetry.lock
poetry export -f requirements.txt --output requirements.txt --without-hashes
```

What the flags mean:

- `-f requirements.txt` — output format;
- `--output requirements.txt` — write to a file instead of stdout;
- `--without-hashes` — omit per-package hashes, which otherwise make the install fail when pip resolves a platform-specific wheel that differs from the locked one.

Because the export reads `poetry.lock`, the deployed versions are exactly the ones you tested locally. Commit `requirements.txt` and re-run the export **every time you add, remove, or update a dependency** — an out-of-date file means Vercel deploys different package versions than you develop against. Day-to-day local work keeps using Poetry (`poetry install`, `poetry add ...`); the export is only for deployment.

**3. Add `backend/vercel.json`**

The Mistral extraction call can take 10–30 s, longer than the default function duration:

```json
{
  "functions": {
    "app/main.py": { "maxDuration": 60 }
  }
}
```

**4. Create the Vercel project**

At [vercel.com/new](https://vercel.com/new), import the repository and set **Root Directory** to `backend/`. No other build settings are needed.

**5. Create the database**

In the Vercel dashboard: **Storage → Create Database → Neon (Postgres)** — free tier. Neon gives you a `postgres://...` connection string; SQLAlchemy with psycopg3 needs the scheme changed to `postgresql+psycopg://...`.

**6. Set environment variables**

In **Project Settings → Environment Variables**, add:

| Name | Value |
|---|---|
| `MISTRAL_API_KEY` | your Mistral key |
| `DATABASE_URL` | the Neon string, with the `postgresql+psycopg://` scheme |

**7. Deploy**

Push to the connected branch (or run `vercel deploy`). The `analysis_results` table is created automatically on the first request. Verify with:

```bash
curl https://<your-project>.vercel.app/results
```

### Railway (alternative)

Railway runs the app as a normal long-lived process and reads Poetry files directly — no `requirements.txt` or `vercel.json` needed:

1. Create a project from the repo and set the service **Root Directory** to `backend/`.
2. Add a managed **Postgres** from the Railway catalog.
3. Set `MISTRAL_API_KEY` and `DATABASE_URL` (Railway's Postgres URL, with the scheme changed to `postgresql+psycopg://`) on the service.
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

Note Railway has no permanent free tier (one-time trial credit, then ~$5/month), while Vercel + Neon can run free.
