"""Follow-up questions in its own words: a small language model that runs on this computer, so it costs nothing and sends nothing anywhere.

It is optional. tools/get_voice_agent.py fetches it. Without it, or when a reply is late or breaks a rule below, the
caller uses the written lines in interviewer.py instead. Model: Qwen2.5-1.5B-Instruct (Apache 2.0), run by llama.cpp (MIT).
"""

import http.client
import json
import logging
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from threading import BoundedSemaphore

from .matching import embed, key_points

HOME = Path(os.getenv("VOICE_AGENT_HOME") or Path.home() / ".cache" / "interview-practice")
MODEL = HOME / "qwen.gguf"
PROGRAM = Path(shutil.which("llama-server") or HOME / "llama" / "llama-server.exe")
REPLY_SECONDS = 4  # A person waits this long without wondering what happened.
MAX_WORDS = 35
GIVES_AWAY = 0.62
SAME_QUESTION = 0.85
TIME_FOR_TWO = 1.5  # Seconds the first try may take if there is to be a second.
# Yes-or-no questions only repeat what the person has just said, and nobody is spoken to as "the candidate".
UNFIT = re.compile(r"^(and |so )?(did|do|does|is|are|was|were|have|has|had|will|would you say)\b|\bcandidate|did you mention|you mentioned\?|\b(did|do) they mention", re.I)
AMOUNTS = re.compile(r"\d+|\b(?:half|two|three|four|five|six|seven|eight|nine|ten|twice|double|dozens?|hundreds?|thousands?)\b", re.I)
# The server must stop when this one does, even if this one is killed. This helper's input closes at that moment.
KEEPER = "import subprocess,sys\np=subprocess.Popen(sys.argv[1:],stdin=subprocess.DEVNULL)\nsys.stdin.read()\np.kill()"
JUDGES = re.compile(
    r"\b(great|excellent|impressive|interesting|fantastic|awesome|amazing|perfect|correct|incorrect|wrong|right|"
    r"good (job|answer|point|question|work)|well done|nice|congratulations|sorry)\b", re.I)

RULES = ("You are a calm job interviewer in a spoken conversation. Use short, everyday English. "
         "Never say whether an answer is right or wrong. Never praise. Never give the answer away. ")
GOALS = {
    "part": "Ask what the candidate did personally, as opposed to the team.",
    "result": "Ask how it turned out or what changed because of it.",
    "detail": "Ask them to explain how or why it works, because the answer was short.",
    "deeper": "Ask about one choice or problem they mentioned.",
}

log = logging.getLogger("uvicorn.error")
KEY = secrets.token_hex(16)  # Other programs and web pages on this computer can't use the model.
_one = BoundedSemaphore(2)
_state = {"port": None, "ready": False}


def available() -> bool:
    return _state["ready"]


def start() -> None:
    """Starts the model in the background and waits until it can answer. Does nothing when it isn't installed."""
    if os.getenv("VOICE_AGENT") == "off" or not (MODEL.exists() and PROGRAM.exists()):
        return
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    threads = str(max(2, min(6, (os.cpu_count() or 4) // 2)))
    command = [str(PROGRAM), "-m", str(MODEL), "--host", "127.0.0.1", "--port", str(port), "-c", "4096", "-np", "2",
               "-t", threads, "-ngl", "0", "--device", "none", "--no-webui", "--api-key", KEY]
    try:
        keeper = subprocess.Popen([sys.executable, "-c", KEEPER, *command], stdin=subprocess.PIPE,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as error:
        log.warning("The voice agent could not start: %s", error)
        return
    _state.update(port=port, keeper=keeper)
    for _ in range(120):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as reply:
                if reply.status == 200:
                    _state["ready"] = True
                    _ask("Say hello.", 4)  # The first reply is slow; get it over with.
                    log.info("The voice agent is ready.")
                    return
        except OSError:
            time.sleep(0.5)
    log.warning("The voice agent did not become ready, so written lines are used.")


def stop() -> None:
    _state["ready"] = False
    if keeper := _state.pop("keeper", None):
        keeper.stdin.close()
        keeper.wait(10)


def _ask(prompt: str, tokens: int = 60, temperature: float = 0.3) -> str | None:
    """One reply, or None when it is unavailable, busy or too slow."""
    if not _state["ready"] or not _one.acquire(blocking=False):
        return None
    try:
        body = json.dumps({"messages": [{"role": "system", "content": RULES}, {"role": "user", "content": prompt}],
                           "max_tokens": tokens, "temperature": temperature}).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{_state['port']}/v1/chat/completions", body,
                                         {"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
        with urllib.request.urlopen(request, timeout=REPLY_SECONDS) as reply:
            return json.load(reply)["choices"][0]["message"]["content"].strip().strip('"')
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, AttributeError):
        return None
    finally:
        _one.release()


def _gives_away(text: str, reference: str, said: str) -> bool:
    """True when it is close to a key point that the person hasn't made themselves."""
    points = key_points(reference)
    if not points:
        return False
    vectors = embed([text, said or "nothing", *points])
    return bool(((vectors[2:] @ vectors[0] > GIVES_AWAY) & (vectors[2:] @ vectors[1] < GIVES_AWAY)).any())


def allowed(text: str | None, reference: str = "", said: str = "") -> str:
    """The reply if it keeps to the rules, otherwise nothing."""
    text = re.sub(r"\s+", " ", re.sub(r"^\s*(interviewer|question)\s*:\s*", "", (text or "").replace("`", ""), flags=re.I)).strip()
    if not text or len(text.split()) > MAX_WORDS or JUDGES.search(text) or re.search(r"[*#\[\]{}<>\n]", text):
        return ""
    if not text.endswith("?") or text.count("?") > 1:
        return ""
    return "" if _gives_away(text, reference, said) else text


def _made_up(text: str, heard: str) -> bool:
    """True when it mentions a number that nobody has said."""
    return bool({a.lower() for a in AMOUNTS.findall(text)} - {a.lower() for a in AMOUNTS.findall(heard)})


def _new(text: str, question: str) -> bool:
    """False when it is just the first question again."""
    vectors = embed([text, question])
    return float(vectors[0] @ vectors[1]) < SAME_QUESTION


def follow_up(question: str, answer: str, goal: str, reference: str = "") -> str:
    """One question about something they really said, or nothing."""
    said = " ".join(answer.split()[-120:])
    prompt = (f"You asked: {question}\nThe candidate said: {said}\n\n{GOALS[goal]} Mention one specific thing they said. "
              "Talk to them directly, as you. Reply with only one spoken question of at most 25 words.")
    started = time.monotonic()
    for temperature in (0.3, 0.7):
        text = allowed(_ask(prompt, temperature=temperature), reference, answer)
        if text and not UNFIT.search(text) and not _made_up(text, f"{question} {answer}") and _new(text, question):
            return text
        if time.monotonic() - started > TIME_FOR_TWO:
            break
    return ""
