"""What is usual in ordinary talk: the pace, long pauses, fillers and doubtful phrases of everyone in the AMI meetings (CC BY 4.0).
The scales in backend/app/feedback.py come from this. It needs the corpus's manual annotations, version 1.6.2:

uv run --no-project --with numpy python tools/voice/measure/usual.py ami_public_manual_1.6.2.zip
"""
import collections
import re
import sys
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[3]))
from backend.app.delivery import count_fillers, count_hedges, count_words  # noqa: E402

UM = re.compile(r"^(u+h*m+|u+h+|e+r+m?|eh)$", re.I)
SOUND = re.compile(r"^(h*m+|mm.*|uh-?huh|ah|oh)$", re.I)  # "Mm-hmm" to someone else is not talking.
PAUSE, NEW_TURN = 1.5, 4  # seconds
MIN_WORDS, ENOUGH = 25, 150  # in one turn, and for one person


def timed_words(xml: str) -> list[tuple[float, float, str]]:
    words = []
    for tags, word in re.findall(r"<w\b([^>]*)>([^<]*)</w>", xml):
        start, end = (re.search(rf'{key}="([\d.]+)"', tags) for key in ("starttime", "endtime"))
        if start and end and 'punc="true"' not in tags:
            words.append((float(start[1]), float(end[1]), word.replace("&#39;", "'")))
    return sorted(words)


def turns_of(words):
    turn = []
    for word in words:
        if turn and word[0] - turn[-1][1] > NEW_TURN:
            yield turn
            turn = []
        turn.append(word)
    yield turn


def measure(turn, others) -> dict | None:
    said = [w for *_, w in turn if not UM.match(w) and not SOUND.match(w)]
    if len(said) < MIN_WORDS:
        return None
    text, busy = " ".join(said), lambda a, b: any(start < b and end > a for start, end, _ in others)
    gaps = [(a[1], b[0]) for a, b in zip(turn, turn[1:]) if b[0] - a[1] >= PAUSE]
    return {"seconds": turn[-1][1] - turn[0][0] - sum(b - a for a, b in gaps if busy(a, b)),  # Someone else's turn is not a pause.
            "words": count_words(text), "pauses": sum(not busy(a, b) for a, b in gaps),
            "fillers": sum(bool(UM.match(w)) for *_, w in turn) + sum(count_fillers(text).values()), "hedges": count_hedges(text)}


def main(path: str) -> None:
    people = collections.defaultdict(collections.Counter)
    with zipfile.ZipFile(path) as files:
        meetings = files.read(next(n for n in files.namelist() if n.endswith("meetings.xml"))).decode("latin1")
        for name, meeting in re.findall(r'<meeting\b[^>]*observation="(\w+)"(.*?)</meeting>', meetings, re.S):
            speakers = {a[1]: g[1] for s in re.findall(r"<speaker\b[^>]*>", meeting)
                        if (a := re.search(r'nxt_agent="(\w)"', s)) and (g := re.search(r'global_name="(\w+)"', s))}
            words = {a: timed_words(files.read(n).decode("latin1")) for a in speakers if (n := f"words/{name}.{a}.words.xml") in files.namelist()}
            for agent, own in words.items():
                others = [w for other, theirs in words.items() if other != agent for w in theirs]
                for turn in turns_of(own):
                    near = [w for w in others if turn and w[1] > turn[0][0] and w[0] < turn[-1][1]]
                    people[speakers[agent]].update(measure(turn, near) or {})
    found = [p for p in people.values() if p["words"] >= ENOUGH]
    print(f"{len(found)} people. Of 100 people, number 5, 25, 50, 75 and 95:")
    for title, value in {"words a minute": lambda p: 60 * p["words"] / p["seconds"], "long pauses a minute": lambda p: 60 * p["pauses"] / p["seconds"],
                         "fillers in 100 words": lambda p: 100 * p["fillers"] / p["words"], "doubtful phrases in 100 words": lambda p: 100 * p["hedges"] / p["words"]}.items():
        print(f"{title:30s}", *np.round(np.quantile([value(p) for p in found], [0.05, 0.25, 0.5, 0.75, 0.95]), 1))


if __name__ == "__main__":
    main(sys.argv[1])
