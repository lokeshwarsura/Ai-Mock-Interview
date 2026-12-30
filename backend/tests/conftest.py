import os
import sys
import tempfile
from pathlib import Path

# Set TEST_DATABASE_URL to try another database. Its tables are dropped before every test.
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{Path(tempfile.mkdtemp()).as_posix()}/test.db"
os.environ["VOICE_AGENT"] = "off"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest
from fastapi.testclient import TestClient

from backend.app.database import Base, engine
from backend.app.main import app
from backend.app.security import login_limiter


@pytest.fixture(autouse=True)
def clean_state():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    login_limiter._hits.clear()


@pytest.fixture
def make_user():
    def _make(email="asha@example.com"):
        client = TestClient(app)
        reply = client.post("/api/auth/register", json={"email": email, "name": "Asha", "password": "long-enough"})
        assert reply.status_code == 201, reply.text
        client.headers["Authorization"] = f"Bearer {reply.json()['token']}"
        return client
    return _make


@pytest.fixture
def client(make_user):
    return make_user()


RESUME = """Asha Rao
Skills
Python, Docker, SQL
Projects
Built a library API in Python with Flask
"""


@pytest.fixture
def ready(client):
    """Someone who has done the first two steps."""
    assert client.post("/api/resumes/text", json={"text": RESUME}).status_code == 201
    assert client.put("/api/resumes/skills", json={"skills": ["Python", "Flask", "Docker", "SQL"]}).status_code == 200
    return client
