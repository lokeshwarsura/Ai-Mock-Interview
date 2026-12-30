"""Delivery measurements. Everything here comes from the real recording."""

import re

FILLERS = (
    "um", "uh", "er", "erm", "hmm", "you know", "i mean", "sort of", "kind of", "basically", "actually", "literally",
)
HEDGES = re.compile(
    r"\b(maybe|perhaps|probably|i guess|i suppose|i might be wrong|if i remember|something like that|i don't really know|"
    r"(?:not|don't feel) (?:really |very |quite |so |too |totally |entirely )?(?:sure|certain))\b", re.I)
MIN_SECONDS_FOR_PACE = 5


def count_words(text: str) -> int:
    return len(re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", text))


def count_fillers(text: str) -> dict[str, int]:
    lowered = text.lower()
    counts = {f: len(re.findall(rf"\b{re.escape(f)}\b", lowered)) for f in FILLERS}
    return {f: n for f, n in counts.items() if n}


def count_hedges(text: str) -> int:
    """Words that take back what was just said, such as "maybe" or "I'm not really sure"."""
    return len(HEDGES.findall(text))


def combine(first: dict | None, more: dict | None) -> dict | None:
    """The measurements of an answer that was given in two goes."""
    if not first or not more:
        return first or more
    seconds, words = first["seconds"] + more["seconds"], first["words"] + more["words"]
    pauses = [d["pauses"] for d in (first, more) if d["pauses"] is not None]
    longest = [d["longest_pause"] for d in (first, more) if d["longest_pause"] is not None]
    fillers = {f: first["fillers"].get(f, 0) + more["fillers"].get(f, 0) for f in FILLERS}
    return {"seconds": round(seconds, 1), "words": words,
            "words_per_minute": round(words / (seconds / 60)) if seconds >= MIN_SECONDS_FOR_PACE else None,
            "pauses": sum(pauses) if pauses else None, "longest_pause": max(longest, default=None),
            "fillers": {f: n for f, n in fillers.items() if n}, "hedges": first.get("hedges", 0) + more.get("hedges", 0),
            "sounded": _added(first, more, "sounded"), "ums": _added(first, more, "ums")}


def _added(first: dict, more: dict, key: str) -> int | None:
    known = [d[key] for d in (first, more) if d.get(key) is not None]
    return sum(known) if known else None


def combine_camera(first: dict | None, more: dict | None) -> dict | None:
    """The readings of an answer that was given in two goes, the second after the first."""
    if not first or not more:
        return first or more
    start = first["timeline"][-1]["t"] + 3 if first["timeline"] else 0
    shifted = [m | {"t": m["t"] + start} for m in more["timeline"]]
    counts = [c for c in (first.get("expressions"), more.get("expressions")) if c]
    # Body language is summed up per answer, so the go with more looks stands for both.
    bodies = [b for b in (first.get("body"), more.get("body")) if b]
    looks = [e for e in (first.get("eyes"), more.get("eyes")) if e]
    return first | {"timeline": (first["timeline"] + shifted)[:200], "expressions": [sum(c) for c in zip(*counts)] or None,
                    "eyes": {place: sum(e[place] for e in looks) for place in looks[0]} if looks else None,
                    "body": max(bodies, key=lambda b: b["looks"], default=None)}


def measure(spoken_text: str, seconds: float, pauses: int | None, longest_pause: float | None,
            sounded: int | None = None, ums: int | None = None) -> dict | None:
    """Return None when nothing was spoken, so the report can say 'not measured'.

    `sounded` is about how many words were spoken and `ums` how often "um" or "uh" was said, both going by the sound:
    browsers sometimes miss words, and they leave out every "um"."""
    words = count_words(spoken_text)
    if words == 0 or seconds <= 0:
        return None
    return {
        "seconds": round(seconds, 1),
        "words": words,
        "words_per_minute": round(words / (seconds / 60)) if seconds >= MIN_SECONDS_FOR_PACE else None,
        "pauses": pauses,
        "longest_pause": round(longest_pause, 1) if longest_pause is not None else None,
        "fillers": count_fillers(spoken_text),
        "hedges": count_hedges(spoken_text),
        "sounded": sounded,
        "ums": ums,
    }
