"""The questions, and how an interview is put together from someone's own resume."""

import math
import random
import zlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .feedback import STRONG, WEAK
from .resume_parser import GROUPS, find_skills

DATA = Path(__file__).resolve().parent.parent / "data"
DIFFICULTIES = ("Easy", "Medium", "Hard")
# The skill questions in each kind of interview. How hard they really get also depends on earlier scores.
LENGTHS = {"short": ("Easy", "Medium", "Hard"), "full": ("Easy", "Easy", "Medium", "Medium", "Hard"), "hr": ()}
ONE_SKILL = ("Easy", "Medium", "Hard")
RESUME_QUESTIONS = {"short": 1, "full": 2}

# What is asked about a line of the resume, and the hint that goes with it.
ABOUT_WORK = {
    "part": ("What was your own part in that, and how did it turn out?",
             "Say what it was for, what you did yourself, and what changed because of it."),
    "hard": ("What was the hardest problem there, and how did you solve it?",
             "Pick one problem. Say why it was hard, what you tried, and what worked in the end."),
    "choice": ("Tell me about one choice you made there. What else did you consider, and how did it work out?",
               "Name the options you had and what made you choose. Then say whether you'd choose the same again."),
    "wrong": ("What went wrong along the way, and what did you do about it?",
              "Be honest about what went wrong. Spend most of the time on what you did about it, and what you learned."),
}
# The hints for a skill that no line of the resume shows in use. _skill_question() has the questions.
ABOUT_SKILL = {
    "did": "One small, real example is enough, from work, college or your own time. Say what you made or did, and what came of it.",
    "hardest": "Pick one moment when you were stuck. Say what the problem was, what you tried, and how it ended.",
}


@dataclass(frozen=True)
class Question:
    key: str
    text: str
    category: str
    kind: str  # introduction | experience | technical | motivation | behavioural
    reference: str = ""  # the key points, or what to listen for in a motivation question
    difficulty: str = ""
    hint: str = ""


def _rows(name: str) -> list[list[str]]:
    lines = (DATA / name).read_text(encoding="utf-8").splitlines()
    return [[part.strip() for part in line.split("|")] for line in lines if line and not line.startswith("#")]


@lru_cache
def skill_bank() -> dict[str, tuple[Question, ...]]:
    bank: dict[str, list[Question]] = {}
    for skill, difficulty, text, hint, points in _rows("skill_questions.txt"):
        found = bank.setdefault(skill, [])
        number = 1 + sum(q.difficulty == difficulty for q in found)
        key = f"s:{skill}:{difficulty}" + (f":{number}" if number > 1 else "")
        found.append(Question(key, text, skill, "technical", points, difficulty, hint))
    return {skill: tuple(found) for skill, found in bank.items()}


@lru_cache
def people_bank() -> dict[str, tuple[Question, ...]]:
    """The questions about the person themselves, by kind."""
    bank: dict[str, list[Question]] = {}
    for key, kind, category, text, hint, listen_for in _rows("people_questions.txt"):
        bank.setdefault(kind, []).append(Question(key, text, category, kind, listen_for, hint=hint))
    return {kind: tuple(found) for kind, found in bank.items()}


@lru_cache
def _by_key() -> dict[str, Question]:
    return {q.key: q for bank in (skill_bank(), people_bank()) for found in bank.values() for q in found}


def written_hint(key: str, text: str) -> str:
    """The hint that was written for one question, or nothing when the question has changed since it was asked."""
    if key.startswith("r:"):
        angle = key.rsplit(":", 1)[-1]
        return ABOUT_SKILL.get(angle) or ABOUT_WORK.get(angle, ("", ""))[1]
    question = _by_key().get(key)
    return question.hint if question and question.text == text else ""


def _skill_question(skill: dict, angle: str) -> str:
    name = skill["name"]
    it = "them" if name == "REST APIs" else "it"
    if angle == "hardest":
        return f"What was the hardest thing you did with {name}, and how did you manage it?"
    listed = f"You added {name} to your skills" if skill.get("added") else f"Your resume lists {name}"
    if name in (*GROUPS["Computer science"], "DBMS"):  # Subjects, not tools.
        return f"{listed}. Tell me about something you built or solved where that knowledge helped you."
    if skill.get("used") is False:
        return f"{listed}, but not where you used {it}. Tell me about something you did with {it}."
    return f"{listed}. Tell me about something you did with {it}, and how it turned out."


class _Asked:
    """What someone has been asked before, so that every interview brings something new."""

    def __init__(self, keys: list[str], rng: random.Random):
        self.ago: dict[str, int] = {}
        for ago, key in enumerate(keys):  # The newest comes first.
            self.ago.setdefault(key, ago)
        self.rng = rng

    def waited(self, key: str) -> float:
        return self.ago.get(key, math.inf)

    def angle_waited(self, angle: str) -> float:
        return min((ago for key, ago in self.ago.items() if key.startswith("r:") and key.endswith(f":{angle}")), default=math.inf)

    def times(self, start: str) -> int:
        return sum(key.startswith(start) for key in self.ago)

    def now(self, question: Question) -> Question:
        self.ago[question.key] = -1
        return question

    def freshest(self, questions) -> Question:
        """One that was never asked, otherwise the one from longest ago."""
        return max(questions, key=lambda q: (self.waited(q.key), self.rng.random()))


def _about_work(lines: list[str], names: list[str], asked: _Asked) -> Question | None:
    """About the line of their resume that came up least, from another angle than last time."""
    options = []
    for line in lines:
        known = find_skills(line)
        mine = [s for s in known if s in names]
        if known and not mine:
            continue  # They took these skills off their list.
        start = f"r:{zlib.crc32(line.encode()):08x}"
        options.append((asked.times(start), not mine, asked.rng.random(), start, line, mine[0] if mine else "Experience"))
    if not options:
        return None
    *_, start, line, category = min(options)
    angle = max(ABOUT_WORK, key=lambda a: (asked.waited(f"{start}:{a}"), asked.angle_waited(a)))
    ask, hint = ABOUT_WORK[angle]
    return asked.now(Question(f"{start}:{angle}", f"Your resume says: \"{line}\" {ask}", category, "experience", hint=hint))


def _about_skill(skills: list[dict], asked: _Asked) -> Question:
    """Asks for an example of a skill, first of those that are listed and never shown in use."""
    skill = min(skills, key=lambda s: (asked.times(f"r:{s['name']}:"), s.get("used") is not False, asked.rng.random()))
    angle = max(ABOUT_SKILL, key=lambda a: asked.waited(f"r:{skill['name']}:{a}"))
    return asked.now(Question(f"r:{skill['name']}:{angle}", _skill_question(skill, angle), skill["name"], "experience", hint=ABOUT_SKILL[angle]))


def _resume_questions(count: int, skills: list[dict], lines: list[str], asked: _Asked) -> list[Question]:
    """Their own work first, then a skill without an example, when there are both."""
    names, left = [s["name"] for s in skills], list(lines)
    listed = [s for s in skills if not s.get("evidence")]
    found: list[Question] = []
    for turn in range(count):
        question = _about_skill(listed, asked) if turn % 2 and listed else _about_work(left, names, asked) or _about_skill(listed or skills, asked)
        if all(question.key.rsplit(":", 1)[0] != q.key.rsplit(":", 1)[0] for q in found):
            found.append(question)
            left = [line for line in left if f'"{line}"' not in question.text]
    return found


def _skill_questions(names: list[str], difficulties: tuple[str, ...], scores: dict[str, float], asked: _Asked) -> list[Question]:
    """One for each difficulty, taking the skills in turn. One step harder where they did well, one easier where they struggled."""
    def step(skill: str) -> int:
        score = scores.get(skill)
        return 0 if score is None else (score >= STRONG) - (score < WEAK)

    chosen: list[Question] = []
    for i, difficulty in enumerate(difficulties):
        def fit(option):
            turn, q = option
            wanted = min(2, max(0, DIFFICULTIES.index(difficulty) + step(q.category)))
            waited = asked.waited(q.key)
            return abs(DIFFICULTIES.index(q.difficulty) - wanted), waited < math.inf, turn, -waited, asked.rng.random()

        start = i % len(names)
        options = [(turn, q) for turn, name in enumerate(names[start:] + names[:start]) for q in skill_bank()[name] if q not in chosen]
        if options:
            chosen.append(min(options, key=fit)[1])
    return sorted(chosen, key=lambda q: DIFFICULTIES.index(q.difficulty))


def plan(skills: list[dict], length: str, asked: list[str], scores: dict[str, float], only: str | None = None,
         rng: random.Random | None = None, lines: list[str] = ()) -> list[Question]:
    """The questions for one interview: an introduction, their own work, then their skills from easy to hard.

    `skills` are the confirmed resume skills, `asked` the keys of earlier questions with the newest first, `scores` the
    average so far for each skill, and `lines` what the resume says about their work. New skills come first, then the
    weakest, and skills used in real work come before ones that are only listed.
    """
    rng = rng or random.Random()
    memory = _Asked(list(asked), rng)
    if only:
        return _skill_questions([only], ONE_SKILL, scores, memory)

    people = people_bank()
    questions = [max(people["introduction"], key=lambda q: memory.waited(q.key))]
    if length == "hr":
        about = lambda category: memory.freshest([q for q in people["motivation"] if q.category == category])
        examples: list[Question] = []
        for q in sorted(people["behavioural"], key=lambda q: (-memory.waited(q.key), rng.random())):
            if len(examples) < 3 and q.category not in {e.category for e in examples}:
                examples.append(q)
        return [*questions, about("Motivation"), about("Strengths"), *examples, about("Closing")]

    questions += _resume_questions(RESUME_QUESTIONS[length], skills, lines, memory)
    order = sorted(skills, key=lambda s: (scores.get(s["name"], -1), not s.get("used"), rng.random()))
    questions += _skill_questions([s["name"] for s in order], LENGTHS[length], scores, memory)
    if length == "full":
        questions.append(memory.freshest(people["behavioural"]))
    return questions
