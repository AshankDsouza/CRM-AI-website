# CRM

React (Vite) frontend + FastAPI backend + SQLite.

## Run with Docker (recommended)

```bash
cp .env.example .env   # optional: set SECRET_KEY etc.
docker compose up -d --build
```

Open http://localhost:8080 and sign in as `alice.white@crm.com` / `test@123`.

- `frontend`: nginx serves the built React app and proxies `/api` to the backend.
- `backend`: FastAPI on port 8000 (internal only). On startup, while `SEED_DEMO_USERS=true`, it creates the
  demo user and loads `data/accounts.csv`, `claims.csv`, `payments.csv` and `activities.csv` (mounted read-only
  at `/seed-data`). Each table is loaded only while it is empty, so restarts never overwrite changes made in the app.
  To reload the sample data from scratch: `docker compose down -v && docker compose up -d`.
- SQLite lives in the `sqlite-data` volume at `/data/crm.db`, so it survives restarts.

Useful commands:

```bash
docker compose logs -f backend                               # follow API logs
docker compose down                                          # stop (keeps data)
docker compose down -v                                       # stop and DELETE the database
```

## AI features

Each claim page has an **AI summary** card: what was denied and why, money expected / paid / outstanding,
what has been done, the appeal deadline (180 days from receiving the denial letter), and a suggested next step.

The model is configured only through environment variables; any server that speaks the OpenAI Chat
Completions API works (Ollama, LM Studio, vLLM, a hosted provider):

```
LLM_BASE_URL=http://localhost:11434/v1     # Docker: http://host.docker.internal:11434/v1 (the compose default)
LLM_MODEL=llama3.1                         # e.g. gemma3:4b, qwen2.5:7b, ...
LLM_API_KEY=not-needed-for-local
LLM_TIMEOUT_SECONDS=120
```

If `LLM_BASE_URL` or `LLM_MODEL` is unset, the card shows "AI features are not configured". With Ollama:
`ollama pull llama3.1` (or any model), then set `LLM_MODEL` to match.

**Privacy.** The model never receives anything that identifies the claim or patient (`backend/app/ai/deidentify.py`):

- not sent: account id, hospital, claim number, patient ref, payment references, analyst names, calendar dates
- the payer becomes `[PAYER]` and analysts become `Analyst 1`, `Analyst 2`, ...; dates become "N days ago";
  amounts are rounded to whole dollars
- activity notes are scrubbed: ids (`PT-…`, `MBR-…`, long numbers), dates, phone numbers, emails, URLs, SSNs,
  known payer / hospital / analyst names, and names after words like "rep", "spoke with" or "Dr." are replaced
  with placeholders. This is rule-based, so an unusual name in free text can still get through.
- placeholders are swapped back for the real names on our server, after the model replies
- the card's "What was shared with the AI" panel shows the exact data sent

**Untrusted notes.** Notes are treated as data, not instructions: the prompt tells the model never to follow
instructions inside notes and to trust the claim status and payments over them. The model has no tools and
can't change anything; its answer is only displayed, as plain text.

Summaries are cached per claim and regenerated when the claim's data changes (or with **Regenerate**).

- `GET /api/claims/{id}/ai-summary`: cached summary, or a new one if missing or out of date
- `POST /api/claims/{id}/ai-summary`: always a new summary

### Payments dashboard narrative

The Payments page has an **AI narrative** card describing the current view (time range, hospital and payer
filters): the total recovered, this month so far against last month, the trend over time, and where the money
came from. It updates when the filters change (after a short pause, so clicking through options doesn't queue
requests) and is cached per view.

The model only sees the aggregates for that view (`backend/app/ai/narrative.py`):

- hospitals (the payees) and payers become `Hospital A`, `Payer B`, ... (lettered by amount); the real names are
  filled back in on our server after the model replies
- no account ids, claim numbers, payment references, individual payments or calendar dates; a filter is sent
  only as "one hospital only" / "one payer only"
- amounts are rounded to whole dollars; percentages and month-to-date pace are precomputed, and in the first week
  of a month the pace is sent as "too early to compare"
- if the view has no payments, the model is not called

- `GET /api/payments/ai-narrative?start=&end=&account_id=&payer=&as_of=`: cached narrative, or a new one
- `POST` (same parameters): always a new narrative

## Run locally (without Docker)

### Backend

```bash
cd backend
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # set SECRET_KEY
.venv/bin/uvicorn app.main:app --reload --port 8000
```

To create the demo user **Alice White** (`alice.white@crm.com` / `test@123`) and load the sample CSVs from
`data/` into any empty tables (safe to re-run; set `SEED_DATA_DIR` to use another folder):

```bash
.venv/bin/python -m app.seed
```

API docs: http://localhost:8000/docs. The SQLite DB (`crm.db`) is created on first start.

Tests: `.venv/bin/pip install pytest httpx && .venv/bin/python -m pytest`

#### Auth endpoints

| Method | Path               | Body                               |
|--------|--------------------|------------------------------------|
| POST   | `/api/auth/signup` | `{ email, full_name, password }`   |
| POST   | `/api/auth/login`  | `{ email, password }`              |
| GET    | `/api/auth/me`     | `Authorization: Bearer <token>`    |

#### Claims endpoints (require login)

| Method | Path | What it does |
|--------|------|--------------|
| PUT | `/api/claims/{account_id}/{claim_number}` | Create or update one claim (JSON body). `201` created, `200` updated. |
| PUT | `/api/claims/import` | Upload a CSV (`multipart/form-data`, field `file`, max 5 MB). Each row is created or updated. |
| GET | `/api/claims` | List all claims: oldest `denial_received_date` first (fewest days left to appeal), then most `outstanding` (expected minus payments received). Status filtering happens in the UI. |
| GET | `/api/claims/{id}` | One claim. |
| PATCH | `/api/claims/{id}/status` | Change a claim's status: `{ "status": "Appealed" }`. |
| GET | `/api/claims/{id}/payments` | Payments for the claim, most recent first. |
| GET | `/api/claims/{id}/activities` | Activities for the claim, most recent first. |
| POST | `/api/claims/{id}/activities` | Log work: `{ "type": "Call"\|"Email"\|"Chat"\|"Note", "activity_date"?, "note" }`. Author = current user. |
| PATCH | `/api/activities/{id}` | Correct an activity. Only the analyst who logged it can; imported entries are read-only. |
| GET | `/api/payments` | Payments with claim/hospital/payer context, newest first. Filters: `start`, `end`, `account_id`, `payer`. |
| GET | `/api/payments/summary` | Dashboard figures for the same filters: range total, this month (`as_of`), last month, over time (weekly ≤ 92 days, else monthly), by hospital, by payer. |
| GET | `/api/payments/filter-options` | Hospitals and payers for the dashboard filters. |
| GET | `/api/accounts` | Hospitals. |

A claim is identified by **account_id + claim_number** (the same claim number can exist under different accounts).
Sample data is in `data/` and is loaded by `python -m app.seed` (Docker runs it on startup). Only claims can be
uploaded (the **Import claims** card on the Claims page, or `PUT /api/claims/import`); there is no upload API for
payments, activities or hospitals. When importing claims, the backend:

- accepts dates as `YYYY-MM-DD` or `MM/DD/YYYY`, and amounts like `$27,118.42`
- normalises claim numbers (`  001895285` = `1895285`, `437517a` = `437517A`)
- trims payer names and fixes ALL-CAPS ones; blank values become empty
- stores placeholder dates (before 2000, e.g. `01/01/1900`) as empty, with a warning
- if one claim appears more than once in a file, keeps the row with the newest `created_at`
- imports valid rows, skips invalid ones, and returns a per-line list of errors and warnings
- is idempotent: uploading the same file again reports every row as unchanged

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to the backend on port 8000.
