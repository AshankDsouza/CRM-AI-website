# CRM

React (Vite) frontend + FastAPI backend + SQLite.

## Backend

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

### Auth endpoints

| Method | Path               | Body                               |
|--------|--------------------|------------------------------------|
| POST   | `/api/auth/signup` | `{ email, full_name, password }`   |
| POST   | `/api/auth/login`  | `{ email, password }`              |
| GET    | `/api/auth/me`     | `Authorization: Bearer <token>`    |

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to the backend on port 8000.
