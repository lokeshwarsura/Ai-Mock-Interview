"""The settings a hosted copy depends on. Each runs in its own process, because they are read at import."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def out(code: str, cwd: Path = ROOT, **env) -> str:
    clean = {k: v for k, v in os.environ.items() if k not in ("RENDER", "PORT", "ALLOWED_ORIGINS")}
    done = subprocess.run([sys.executable, "-B", "-c", code], cwd=cwd, env={**clean, **env}, capture_output=True,
                          text=True, timeout=90)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_the_published_site_may_call_the_backend():
    assert "https://ai-interview-gamma-fawn.vercel.app" in out("from backend.app import config; print(config.ALLOWED_ORIGINS)")


def test_run_backend_listens_where_the_host_says():
    code = ("import runpy, uvicorn; uvicorn.run = lambda *a, **k: print(k['host'], k['port']); "
            "runpy.run_path('run_backend.py', run_name='__main__')")
    assert out(code) == "127.0.0.1 8001"
    assert out(code, PORT="10000") == "0.0.0.0 10000"


def test_starts_from_the_backend_folder_too(tmp_path):
    db = "sqlite:///" + (tmp_path / "a.db").as_posix()
    assert out("from app.main import app; print(app.title)", cwd=ROOT / "backend", DATABASE_URL=db) == "Interview practice API"


def test_small_hosts_get_the_lean_model_setting():
    code = "from backend.app import matching; print(matching._match().session.get_session_options().enable_cpu_mem_arena)"
    assert out(code) == "True"
    assert out(code, RENDER="true") == "False"


def test_two_requests_at_once_load_a_model_only_once():
    code = """
import threading, time
from backend.app import matching
loads = []
class Slow:
    def __init__(self, *a):
        loads.append(a); time.sleep(0.3)
matching._Model = Slow
threads = [threading.Thread(target=f) for f in [matching._check, matching._check, matching._match, matching._match]]
[t.start() for t in threads]; [t.join() for t in threads]
print(len(loads))
"""
    assert out(code) == "2"
