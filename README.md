# Battle Archive

Reads screenshots of a game's battle results, performs OCR via Mistral vision models, and parses the data into structured form stored in Postgres. Currently reads seven Total War titles (Rome, Rome 2, Medieval 2, Shogun 2, Attila, Napoleon and Warhammer 3).

A screenshot is uploaded to the API, classified by game, then every player's kill
values and enemy deployed-strength values are extracted. One result is stored for
each player the screenshot contains enough information to score; rows whose kills
are not visible remain in the shared transcription but are not filed as scored
results. The upload response shows the default player's result, and all stored
results are listed on the web pages.

## Quick start

Everything below in one pass. From `backend/`, with Docker and Poetry installed:

```bash
poetry install                                          # first time only
cp .env.example .env                                    # then put your Mistral key in it
docker compose up -d                                    # Postgres 16 on localhost:5432
poetry run uvicorn app.main:app --reload --port 8001    # the API and the page
```

Open <http://localhost:8001/> and drop a screenshot from `assets/test_data/` on the
page. `Ctrl-C` stops the API; `docker compose down` stops the database. The sections
below cover each step, and what to do when you have no Docker.

## Project layout

```
results_parser/
├── backend/            # FastAPI app (Poetry project)
│   ├── app/
│   │   ├── main.py     # API endpoints
│   │   ├── ocr.py      # Mistral pipeline (classify → extract)
│   │   ├── prompts.py  # per-game extraction prompts
│   │   ├── db.py       # SQLAlchemy model + engine
│   │   └── static/     # the three pages, their scripts, and the skin's textures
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
curl -X POST -F file=@../assets/test_data/S2TW_0.webp http://localhost:8001/analyze

# list stored results (newest first)
curl http://localhost:8001/results

# re-derive one result from a different player's row, by its 0-based position in
# the transcribed table — no second reading of the screenshot
curl -X PATCH -H 'Content-Type: application/json' \
     -d '{"submitter_index": 3}' http://localhost:8001/results/1
```

Interactive API docs are at http://localhost:8001/docs.

### The pages

Three routes, each its own file over the same header, stylesheet and scripts:

| Route | What it shows |
| --- | --- |
| `/` | Drop a screenshot; the parse lands on a card — the transcribed table, the submitted row picked out, the enemy deployed values that feed `E` underlined, and where the battle ranks among the ones already stored for its game. |
| `/stats` | Every stored battle: totals, a leaderboard by mean score, and the score distribution. The game chips scope all three. |
| `/players` | One captain — `?player=<name>`, or picked from the dropdown: their aggregates, their recent battles each against its own game's spread, monthly means, and battles per game. |

No page holds a number of its own. `GET /results` returns the records and each page
reckons its own totals from them, so a score on the leaderboard cannot drift from the
same score on the card: both are `N · K / E`, derived by `static/common.js`.

The look is the skin handoff's — rusted iron plate, marble reliefs, `#e07a34` orange
on parchment text — and it comes with two caveats worth keeping in view:

- **The photographic textures under `static/assets/` are stock placeholders.** Check
  each licence before this goes anywhere public. `tex-rust-streak.png`, used in the
  header rail, carries an Unsplash+ watermark and needs replacing outright.
- **Every texture sits under a scrim** — a gradient, or a filter with brightness below
  1. Remove one and the text above it stops being readable. That was the single
  biggest problem found while the skin was designed.

The layout is a fixed 1180px desktop panel. There is deliberately no mobile layout.

One panel on `/stats` is a marked placeholder: **factions taken to field**. There is no
faction column on `AnalysisResult` and the extraction prompts do not read army names,
so the panel reads `NA` — no invented faction names, no empty bars that look like a
reading of zero.

### Example response

`/analyze` and `/results` return the same envelope: the table as the model
transcribed it, and the report derived from it. Trimmed to two of the four rows:

```json
{
  "stats": {
    "outcome": "Niederlage",
    "duration": "00:16:58",
    "rows": [
      {"team": 1, "player": "(Arm)_HMS Artibella", "men_deployed": 2220,
       "men_lost": 1534, "men_remaining": null, "enemies_killed": 760,
       "prisoners": null, "skill_rating": null, "rating_change": null},
      {"team": 2, "player": "Romeo", "men_deployed": 2104,
       "men_lost": 435, "men_remaining": null, "enemies_killed": 1172,
       "prisoners": null, "skill_rating": null, "rating_change": null}
    ]
  },
  "submitter_index": 0,
  "submitter_selectable": true,
  "report": {
    "id": 1,
    "created_at": "2026-08-25T16:38:00+00:00",
    "player": "(Arm)_HMS Artibella",
    "filename": "S2TW_0.webp",
    "game": "Shogun 2 Total War",
    "kill_values": [760],
    "kill_rows": null,
    "enemy_deployed_values": [2104, 2000],
    "total_killed": 760,
    "total_deployed": 4104
  }
}
```

`stats` holds one row per player, in screen order, with `team` numbered from the top
of the panel. Every game fills the columns its own panel shows and leaves the rest
null — Shogun 2 has no survivors, prisoners or rating column, Medieval 2 no rating,
Napoleon no survivors. `duration` is null for the panels that do not time the battle.

`report` is what the page displays: `player` is whichever row `submitter_index`
points at, and `enemy_deployed_values` collects the deployed strength of every row
*not* on that player's team. `submitter_selectable` says whether a different scorable
row may be chosen with the `PATCH` above. `kill_rows` is the selected player's card
grid, empty slots included, and null for games that report kills in a table column.

New uploads store one such report per scorable row. For card-grid panels this means
the rows explicitly linked to the visible left and right grids; for table-kill panels
it means every row with a readable kills value and a non-zero enemy deployment total.
Choosing another scorable row switches to its sibling stored report rather than
overwriting the current one.

`stats` is null for records written before the whole table was transcribed.

### The two Romes

Rome Total War and Rome 2 Total War are different games with different results panels,
and the classifier is told to keep them apart:

- **Rome Total War** — the 2004 original. An ivory scroll with a rolled bar top and
  bottom, three numeric columns (engaged men, enemies defeated, survivors) and rows
  grouped under headings that name whose army each group is, so its teams come from
  the headings rather than from block order. Read by `PROMPT_ROME1`, checked against
  `assets/test_data/RTW_0.webp` and `RTW_1.webp`.
- **Rome 2 Total War** — the sequel. Its dark three-panel screen places unit-card
  grids at the sides and two team blocks in the centre, with deployed, losses and
  enemies-killed columns plus a battle-duration clock. The grids are retained for the
  digital twin; scoring uses the centre table's per-player kills total.

### When a read fails

`/analyze` answers every failure it can name as JSON with a `detail`, which the page
prints as it stands — there is no unhandled 500 whose body is not even JSON.

| Status | When |
| --- | --- |
| 400 | the upload is not an image Pillow can open |
| 502 | the screenshot reached the model but the answer was unusable — an unrecognised game, or a reply missing the fields the prompt asked for |
| 503 | the reader could not be used at all: no `MISTRAL_API_KEY`, or the provider refused the key, rate-limited the call, or was unreachable — a Cloudflare 522 in front of `api.mistral.ai` lands here |

A record is written only after a read succeeds, so a failed upload leaves the ledger
exactly as it was.

## Stopping

`Ctrl-C` in the terminal running uvicorn stops the API. The database outlives it:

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
git commit -m "Battle Archive"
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
