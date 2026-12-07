import os

from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-secret-key-change-me-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./crm.db")
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

# --- AI (any server that speaks the OpenAI Chat Completions API: Ollama, LM Studio, vLLM, ...) ---
# Nothing is hard-coded: if LLM_BASE_URL or LLM_MODEL is unset, AI features report "not configured".
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "120"))
# Max generated tokens per AI request. Reasoning models spend most of it on hidden reasoning.
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "2000"))
