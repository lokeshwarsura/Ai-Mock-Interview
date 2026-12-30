"""Compares a spoken answer with the key points of a good one. Runs on this server; nothing is sent anywhere.

Cosine similarity says how close two texts are in meaning, but "a tuple can change" and "a tuple can't change" are close.
So a second model checks whether the answer contradicts the reference. Models: all-MiniLM-L6-v2 and
nli-deberta-v3-xsmall, both Apache 2.0.
"""

import ctypes
import os
import re
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore, Lock

import numpy as np
import onnxruntime as ort
from tokenizers import Padding, Tokenizer, Truncation

MODELS = Path(__file__).resolve().parent.parent / "models"
MIN_WORDS = 3
REPEATS_QUESTION = 0.85
MAY_CONTRADICT, CONTRADICTS, SURELY_CONTRADICTS = 0.4, 0.6, 0.95
SUPPORTS = 0.7
MIXED_UP, MAYBE_MIXED_UP, RIGHT_WAY_ROUND = -0.07, -0.03, 0.1
COVERED = (0.44, 0.65)
# Render's free plan has 512 MB, and Linux needs far more for these models than Windows does. There they are loaded and fed
# sparingly, which is slower: one large batch alone took hundreds of MB.
SMALL_HOST = bool(os.getenv("RENDER"))
if SMALL_HOST and hasattr(ctypes, "CDLL") and os.name == "posix":
    libc = ctypes.CDLL(None)
    if hasattr(libc, "mallopt"):  # glibc: a few shared pools, and big blocks go back to the system as soon as they are freed.
        libc.mallopt(-8, 2)  # M_ARENA_MAX
        libc.mallopt(-3, 131_072)  # M_MMAP_THRESHOLD
_busy = BoundedSemaphore(1 if SMALL_HOST else 4)  # Models running at once. More only makes everyone wait longer.
_scoring = BoundedSemaphore(1 if SMALL_HOST else 4)  # Answers being scored at once. The rest wait, so other requests get a turn.


class _Model:
    def __init__(self, folder: str, max_length: int):
        tokenizer = Tokenizer.from_file(str(MODELS / folder / "tokenizer.json"))
        tokenizer.truncation = Truncation(max_length=max_length)
        tokenizer.padding = Padding()
        self.tokenizer = tokenizer.compile()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.rows = None  # Texts given to the model in one go. None: all of them.
        if SMALL_HOST:
            options.intra_op_num_threads = 1  # A part of one core is all there is; a second thread only competes for it.
            options.enable_cpu_mem_arena = False  # Memory is handed back after each run.
            self.rows = 1 if folder == "check" else 8
            if folder == "check":  # The optimised copy of this model takes 400 MB on Linux; as saved it takes 135.
                options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
        self.session = ort.InferenceSession(str(MODELS / folder / "model.onnx"), options)
        self.inputs = {i.name for i in self.session.get_inputs()}

    def run(self, texts: list) -> tuple[np.ndarray, np.ndarray]:
        return self._run(self.tokenizer.encode_batch(texts))

    def run_by_length(self, texts: list[str]) -> list[tuple[list[int], np.ndarray, np.ndarray]]:
        """Long and short texts apart: together, every short one costs as much as the longest."""
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        groups = [[order[0]]] if order else []
        for i in order[1:]:
            if len(texts[i]) > 2 * max(len(texts[groups[-1][0]]), 40):
                groups.append([])
            groups[-1].append(i)
        return [(group, *self.run([texts[i] for i in group])) for group in groups]

    def _run(self, encoded: list) -> tuple[np.ndarray, np.ndarray]:
        ids = np.array([e.ids for e in encoded], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        feed = {k: v for k, v in feed.items() if k in self.inputs}
        step = self.rows or len(ids)
        with _busy:
            found = [self.session.run(None, {k: v[i:i + step] for k, v in feed.items()})[0] for i in range(0, len(ids), step)]
        return np.concatenate(found), mask


@lru_cache
def _load(folder: str, max_length: int) -> _Model:
    return _Model(folder, max_length)


_loading = Lock()  # Two requests at once would otherwise each load their own copy.


def _match() -> _Model:
    with _loading:
        return _load("match", 256)


def _check() -> _Model:
    with _loading:
        return _load("check", 384)


def embed(texts: list[str]) -> np.ndarray:
    vectors = np.empty((len(texts), 384), np.float32)
    for places, hidden, mask in _match().run_by_length(texts):
        vectors[places] = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def judge(pairs: list[tuple[str, str]]) -> np.ndarray:
    """For each (text, statement): how likely the text contradicts, supports, or says nothing about it."""
    logits, _ = _check().run(pairs)
    weights = np.exp(logits - logits.max(1, keepdims=True))
    return weights / weights.sum(1, keepdims=True)


def key_points(reference: str) -> list[str]:
    return [p for p in re.split(r"(?<=[.!?])\s+", reference.strip()) if p]


def windows(text: str, size: int = 18, step: int = 8) -> list[str]:
    """Overlapping pieces of `size` words. The mood of the words is read from these too, so their size decides what it shows."""
    words = text.split()
    return [" ".join(words[i:i + size]) for i in range(0, max(1, len(words) - size + step), step)]


def _pieces(text: str) -> list[str]:
    """Long pieces for whole ideas, short ones for short remarks, and the text itself."""
    return list(dict.fromkeys([*windows(text), *windows(text, 8, 4), " ".join(text.split())]))


def _scale(value: float, low: float, high: float) -> float:
    return float(min(1.0, max(0.0, (value - low) / (high - low))))


_JOINING = re.compile(r"(?:\b(?:and|but|while|whereas|so|with|in|on|for|a|an|the)\s+)+$", re.I)


_COMPARES = re.compile(r"\bdiffer|\brelated?\b|\binstead of\b|\beach one\b|^what (?:are|do) .+ and |^when would you .+, and when ", re.I)
_COMMON = set("a an the of to in on is are it its you your and or with for from up when what how why which not no one two be do does "
              "can could would should must will this that these those there they make prefer data".split())


def _compared(question: str, points: list[str]) -> list[str]:
    """The names in a question that key points start with, such as TCP and UDP. Fewer than two means nothing is compared."""
    if not _COMPARES.search(question):
        return []
    asked = set(re.findall(r"[\w#+-]+", question.lower()))
    heads = [{w if w in asked else w.removesuffix("s") for w in re.findall(r"[\w#+-]+", p.lower())[:3]} & asked for p in points]
    names = []
    for head in heads:
        rare = sorted((sum(w in h for h in heads), w) for w in head if w not in _COMMON)
        if rare and rare[0][0] < len(points):
            names.append(rare[0][1])
    return list(dict.fromkeys(names))


def _about(text: str, names: list[str]) -> list[tuple[str, str]]:
    """What a text says about each name, with the names themselves taken out."""
    name = re.compile(rf"(?<![\w-])({'|'.join(map(re.escape, names))})(?:e?s)?(?![\w-])", re.I)
    found: list[list[str]] = []
    for sentence in re.split(r"[.!?;]\s+|$", text):
        current = None
        for clause in sentence.split(", "):
            start = 0
            for m in name.finditer(clause):
                if m[1].lower() != current:
                    cut = m.start() - len(joined[0]) if (joined := _JOINING.search(clause[:m.start()])) else m.start()
                    if current:
                        found[-1][1] += " " + clause[start:cut]
                    else:
                        cut = 0
                    current, start = m[1].lower(), cut
                    found.append([current, ""])
            if current:
                found[-1][1] += " " + clause[start:]
    return [(n, " ".join(name.sub("it", said).split())) for n, said in found if len(said.split()) >= 4]


def right_way_round(question: str, points: list[str], answer: str) -> float | None:
    """Above 0 when what is said about each name fits that name, below 0 when it fits another one, None when unclear.

    The checking model misses most mixed-up answers, because "TCP is fast and UDP is reliable" has all the right words.
    """
    names = _compared(question, points)
    if len(names) < 2:
        return None
    wanted, said = _about(" ".join(points), names), _about(answer, names)
    if len({n for n, _ in wanted}) < 2 or not said:
        return None
    vectors = embed([text for _, text in wanted + said])
    near = vectors[len(wanted):] @ vectors[:len(wanted)].T
    total = weight = 0.0
    for (name, text), row in zip(said, near):
        own = [s for (n, _), s in zip(wanted, row) if n == name]
        others = [s for (n, _), s in zip(wanted, row) if n != name]
        if own and others:
            total += len(text.split()) * float(max(own) - max(others))
            weight += len(text.split())
    return total / weight if weight else None


@lru_cache(maxsize=1000)
def _prepared(question: str, reference: str) -> tuple:
    """Everything about a question that is the same for every answer to it."""
    points = key_points(reference)
    asked, wanted = embed(_pieces(question)), embed([*points, reference])
    told = np.maximum(0, (asked @ wanted[:-1].T).max(0) - 0.4)
    return points, asked, wanted, told


def assess(question: str, reference: str, answer: str) -> dict:
    """Knowledge shown in one answer: 0-100, with the key points it did and didn't cover.

    A point counts by how close the answer comes to it, more if the checking model says that the answer supports it, and
    less if the question gave it away. The weights were set on 64 spoken answers with every key point marked by hand.
    """
    with _scoring:
        return _assess(question, reference, answer)


def _assess(question: str, reference: str, answer: str) -> dict:
    points, asked, wanted, told = _prepared(question, reference)
    said = embed(_pieces(answer))
    # Repeating the question is close in meaning to the answer, but shows nothing.
    fresh = [i for i, v in enumerate(said) if (asked @ v).max() < REPEATS_QUESTION]
    if len(answer.split()) < MIN_WORDS or not fresh:
        return {"score": 0, "similarity": 0.0, "contradicts": False,
                "points": [{"text": p, "cover": "missed"} for p in points]}
    near = said[fresh] @ wanted.T
    similarity = float(near[:, -1].max())
    close = near[:, :-1].max(0) - 0.5 * told
    support = np.zeros(len(points))

    def check(places, *more) -> np.ndarray:
        # "It is for managing containers" only says something next to its question.
        judged = judge([*((f"{question} {answer}", points[i]) for i in places), *more])
        support[places] = judged[:len(places), 1]
        return judged[len(places):]

    unsure = [i for i, c in enumerate(close) if COVERED[0] - 0.3 < c < COVERED[1]]
    way = right_way_round(question, points, answer) or 0
    limit = SURELY_CONTRADICTS if way >= RIGHT_WAY_ROUND else CONTRADICTS if way >= MAYBE_MIXED_UP else MAY_CONTRADICT
    against = check(unsure, (reference, answer))[0, 0] > limit
    if against and support.max() < SUPPORTS and (rest := [i for i in range(len(points)) if i not in unsure]):
        check(rest)
    credit = [_scale(c, *COVERED) for c in close + 0.3 * support]
    score = 100 * sum(credit) / len(credit)
    # An answer that clearly supports one key point gets the benefit of the doubt: the check alone accuses good answers.
    doubtful = support.max() < SUPPORTS or way < MAYBE_MIXED_UP
    contradicts = bool(way < MIXED_UP or against and similarity > 0.4 and doubtful)
    if contradicts:
        score = min(score * 0.4, 35)
    return {
        "score": round(score), "similarity": round(similarity, 2), "contradicts": contradicts,
        "points": [{"text": p, "cover": "covered" if c >= 0.55 else "partly" if c >= 0.2 else "missed"}
                   for p, c in zip(points, credit)],
    }


def warm_up() -> None:
    _check()  # The big one first: loading needs extra memory for a moment, least when nothing else is loaded yet.
    assess("What is it?", "It is a test.", "this is only a short test")
