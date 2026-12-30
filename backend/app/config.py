import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _int(name: str, default: int) -> int:
    return int(os.getenv(name) or default)


DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{(ROOT / 'interview_practice.db').as_posix()}"
# Hosts hand out postgres:// URLs; SQLAlchemy needs the driver named.
for prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len(prefix):]

ALLOWED_ORIGINS = [
    o.strip().rstrip("/")
    for o in (os.getenv("ALLOWED_ORIGINS")
                  or "http://localhost:5173,http://127.0.0.1:5173,https://ai-interview-gamma-fawn.vercel.app").split(",")
    if o.strip()
]
DAILY_INTERVIEW_LIMIT = _int("DAILY_INTERVIEW_LIMIT", 20)
SESSION_DAYS = _int("SESSION_DAYS", 30)
MAX_RESUME_BYTES = 5 * 1024 * 1024
MAX_ANSWER_CHARS = 12_000
