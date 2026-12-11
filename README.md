This files only contains instructions on how to run the application. The other types of documentation is in documentation.md. 
### How to login
URL: http://localhost:8080/login
Username: alice.white@crm.com
Pswd: test@123

### How to test with alternate data
1. Navigate to /claims page and click upload and upload with the new data file. 
2. Navigate to the /payments page and click upload and upload with the new data file.

### How to install without docker

## Frontend

```bash
cd frontend
npm install
npm run dev
```

## Backend
Requires **Python 3.10 or newer** (3.13 recommended: it is what the Docker image uses and what the app is tested on).
If `python3 --version` shows an older version, use a specific one instead, e.g. `python3.13`.

From the repo root:

```bash
cd backend
# you might have to change this to python and not python3 or vice versa
python -m venv .venv                 # one-time: create the virtual environment
source .venv/bin/activate             # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                  # one-time: then set SECRET_KEY (and LLM_* for the AI features)
python -m app.seed                    # demo user + sample data from data/ (only fills empty tables)
uvicorn app.main:app --reload --port 8000
```

The API runs at http://localhost:8000 (docs at http://localhost:8000/docs). Start it before the frontend:
the frontend dev server forwards `/api` requests to port 8000. Sign in as `alice.white@crm.com` / `test@123`.

Or run both at once with `./run_entire_app.sh` from the repo root (Ctrl+C stops both).


### How to install with docker

1.enter your own values into .env

You will need to set it up something like this:

```bash
LLM_BASE_URL=your-url
LLM_MODEL=your-model
LLM_API_KEY=your-api-key
LLM_TIMEOUT_SECONDS=560
LLM_MAX_TOKENS=10000
```
2. Keep your data files in /data foler 

3. and then run: 

docker compose up -d --build
