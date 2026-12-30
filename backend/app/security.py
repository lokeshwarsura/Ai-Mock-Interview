import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta
from threading import Lock

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import SESSION_DAYS
from .database import SessionLocal
from .models import AuthToken, User, utcnow

_N, _R, _P = 2**14, 8, 1
_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=_N, r=_R, p=_P)
    return hmac.compare_digest(candidate.hex(), digest)


# Checked when an email is unknown, so timing doesn't reveal who has an account.
DUMMY_HASH = hash_password(secrets.token_hex(8))


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    db.query(AuthToken).filter(AuthToken.user_id == user.id, AuthToken.expires_at < utcnow()).delete()
    db.add(AuthToken(token_hash=_digest(token), user_id=user.id, expires_at=utcnow() + timedelta(days=SESSION_DAYS)))
    db.commit()
    return token


# These two use their own short sessions. Requests that keep a connection while they wait for a thread can use up the
# whole pool, and then nothing moves: about 30 people opening the site together froze it.
def current_token(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> AuthToken:
    token = None
    if credentials:
        with SessionLocal() as db:
            token = db.get(AuthToken, _digest(credentials.credentials))
    if token is None or token.expires_at < utcnow():
        raise HTTPException(401, "Log in to continue.")
    return token


def current_user(token: AuthToken = Depends(current_token)) -> User:
    with SessionLocal() as db:
        user = db.get(User, token.user_id)
    if user is None:
        raise HTTPException(401, "Log in to continue.")
    return user


class AttemptLimiter:
    """In-memory limit on failed logins. Resets on restart; per process."""

    def __init__(self, limit: int, window_seconds: int):
        self.limit, self.window = limit, window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        with self._lock:
            hits = self._hits.get(key)
            if not hits:
                return
            while hits and hits[0] < time.monotonic() - self.window:
                hits.popleft()
            if not hits:
                del self._hits[key]
            elif len(hits) >= self.limit:
                raise HTTPException(429, "Too many attempts. Wait 15 minutes, then try again.")

    def record(self, key: str) -> None:
        with self._lock:
            self._hits[key].append(time.monotonic())

    def clear(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)


login_limiter = AttemptLimiter(limit=8, window_seconds=900)
