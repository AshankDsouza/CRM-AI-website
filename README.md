# CRM

React (Vite) frontend + FastAPI backend + SQLite.

## Run with Docker (recommended)

```bash
cp .env.example .env   # optional: set SECRET_KEY etc.
docker compose up -d --build
```

Open http://localhost:8080 and sign in as `alice.white@crm.com` / `test@123`.

- `frontend`: nginx serves the built React app and proxies `/api` to the backend.
- `backend`: FastAPI on port 8000 (internal only). Demo users are seeded on startup
  while `SEED_DEMO_USERS=true`.
- SQLite lives in the `sqlite-data` volume at `/data/crm.db`, so it survives restarts.

Useful commands:

```bash
docker compose logs -f backend                               # follow API logs
docker compose down                                          # stop (keeps data)
docker compose down -v                                       # stop and DELETE the database
```

## Run locally (without Docker)

### Backend

```bash
cd backend
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # set SECRET_KEY
.venv/bin/uvicorn app.main:app --reload --port 8000
```

To create the demo user **Alice White** (`alice.white@crm.com` / `test@123`):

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
| GET | `/api/claims` | List claims, oldest `denial_date` first. Filter with `?status=New` (repeatable). |
| GET | `/api/claims/{id}` | One claim. |
| PATCH | `/api/claims/{id}/status` | Change a claim's status: `{ "status": "Appealed" }`. |
| GET | `/api/claims/{id}/payments` | Payments for the claim, most recent first. |
| GET | `/api/claims/{id}/activities` | Activities for the claim, most recent first. |
| POST | `/api/claims/{id}/activities` | Log work: `{ "type": "Call"\|"Email"\|"Chat"\|"Note", "activity_date"?, "note" }`. Author = current user. |
| PATCH | `/api/activities/{id}` | Correct an activity. Only the analyst who logged it can; imported entries are read-only. |
| PUT | `/api/payments/import` | Upload payments CSV (`data/payments.csv`). Payments are matched by `reference`. |
| PUT | `/api/activities/import` | Upload activities CSV (`data/activities.csv`). Re-uploading the same file adds nothing. |
| GET | `/api/payments` | Payments with claim/hospital/payer context, newest first. Filters: `start`, `end`, `account_id`, `payer`. |
| GET | `/api/payments/summary` | Dashboard figures for the same filters: range total, this month (`as_of`), last month, over time (weekly ≤ 92 days, else monthly), by hospital, by payer. |
| GET | `/api/payments/filter-options` | Hospitals and payers for the dashboard filters. |
| GET | `/api/accounts` | Hospitals. |
| PUT | `/api/accounts/import` | Upload hospitals CSV (`data/accounts.csv`), upserted by `account_id`. |

A claim is identified by **account_id + claim_number** (the same claim number can exist under different accounts).
Sample data is in `data/`. Import **claims first**, then payments and activities (they attach to existing
claims; rows for unknown claims are skipped and reported). Use the **Import data** card on the Claims page and
pick the file type. When importing claims, the backend:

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
