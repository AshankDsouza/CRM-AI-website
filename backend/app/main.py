from contextlib import asynccontextmanager, closing

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import CORS_ORIGINS
from .database import connect, init_db
from .routers import accounts, activities, auth, claim_summary, claims, payments


@asynccontextmanager
async def lifespan(app: FastAPI):
    with closing(connect()) as db:
        init_db(db)
    yield


app = FastAPI(title="CRM API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(claims.router)
app.include_router(claim_summary.router)
app.include_router(payments.router)
app.include_router(activities.router)
app.include_router(accounts.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
