"""How well the soft skills agree with what viewers thought of the same people. First, on the folder that clips.py made:

1. open tools/face/measure/people.html, which writes people.json there
2. node tools/voice/measure/talk.mjs <folder>/sound <folder>/sound.json
3. uv run --no-project --with numpy,scipy python tools/ratings/compare.py <folder>

1 would be perfect agreement and 0 is none. Single viewers don't agree much either, so 0.2 to 0.4 is as good as simple measurements get.
"""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).parents[2]))
from backend.app.delivery import measure  # noqa: E402
from backend.app.feedback import SOFT, soft_skills  # noqa: E402

UM = re.compile(r"\b(u+h*m+|u+h+|e+r+m?)\b", re.I)  # Browsers leave these out of what they write down.


def answer(words: str, sound: dict, camera: dict) -> SimpleNamespace:
    """One answer, just as the server keeps it."""
    said = UM.sub("", re.sub(r"[\[(].*?[\])]", "", words))
    moments = {m["t"]: dict(m) for m in sound["timeline"]}
    for moment in camera.get("timeline", []):
        moments.setdefault(moment["t"], {}).update(moment)
    delivery = measure(said, sound["seconds"], sound["pauses"], sound["longest"], sound["sounded"], sound["ums"])
    return SimpleNamespace(kind="technical", category="", transcript=said, is_follow_up=False, submitted_at=1, evaluation=None, delivery=delivery,
                           camera=camera | {"timeline": [moments[t] for t in sorted(moments)]})


def main(folder: str) -> None:
    rated, sound, camera = (json.loads((Path(folder) / f"{name}.json").read_text("utf-8")) for name in ("ratings", "sound", "people"))
    names = [n for n in rated if n in sound and n in camera]
    scored = {n: soft_skills([answer(rated[n]["words"], sound[n], camera[n])]) for n in names}
    asked = list(rated[names[0]]["ratings"])
    print(f"{len(names)} people. Number 5, 25, 50, 75 and 95 of 100, and the agreement with how viewers rated them:")
    for key in [*SOFT, "all together"]:
        scores = {n: s["score"] if key == "all together" else next(k["score"] for k in s["skills"] if k["key"] == key) for n, s in scored.items()}
        known = [n for n in names if scores[n] is not None]
        if len(known) < 20:
            continue
        values = [scores[n] for n in known]
        spread = " ".join(f"{v:3.0f}" for v in np.quantile(values, [0.05, 0.25, 0.5, 0.75, 0.95]))
        print(f"{key:13s} {spread} ", ", ".join(f"{a} {spearmanr(values, [rated[n]['ratings'][a] for n in known])[0]:.2f}" for a in asked), f"({len(known)})")


if __name__ == "__main__":
    main(sys.argv[1])
