"""The follow-up questions, and the help someone can ask for with a question."""

import re

from . import talk

SHORT_ANSWER_WORDS = 15
GAVE_UP = re.compile(r"\b(not (really |too |so )?sure|(don['’]?t|do not) (really )?(know|remember|have (any|an|one))|can['’]?t (remember|think of)|no idea"
                     r"|nothing comes to mind|(have )?never (used|heard|done|had))\b", re.I)

# What to ask when an answer about motivation or strengths leaves something out. The words are the rules in listening.py.
MISSING = {
    "example": ("Can you give me an example of that?", "When did that last happen?", "Can you tell me about one time when that showed?"),
    "reason": ("What makes that important to you?", "Why is that?"),
    "liking": ("What do you like about that?", "What makes that important to you?"),
    "step": ("What are you doing about that at the moment?", "What is the next step for you?"),
    "result": ("What came of that?", "What difference did that make?"),
}


def _wanted(kind: str, transcript: str, evaluation: dict) -> tuple[str, tuple[str, ...]]:
    """What the answer still needs, and the written ways to ask for it."""
    if kind == "motivation":
        missing = next((p["part"] for p in evaluation["points"] if p["cover"] == "missed"), None)
        return "", MISSING[missing] if missing else ()
    if kind != "technical":
        story = evaluation["story"]
        if not story["action"]:
            return "part", ("What was your own part in that?", "And what did you do yourself?")
        if not story["result"]:
            return "result", ("How did that turn out in the end?", "And what was the result of that?")
        return "deeper", ()  # The story is complete, so only a question about its content is worth asking.
    if evaluation["contradicts"]:
        return "", ("Are you sure about that? Talk me through it once more.", "Let me check I followed. Could you explain that again?")
    if len(transcript.split()) < SHORT_ANSWER_WORDS:
        return "detail", ("Could you go into a bit more detail on that?", "Can you say a little more about how that works?")
    if 15 <= evaluation["score"] < 60:
        return "detail", ("Is there anything else you'd add to that?", "What else matters there, in your view?")
    return "", ()


def follow_up(kind: str, question: str, reference: str, transcript: str, evaluation: dict, asked: set[str]) -> str:
    """One question that fits what they said, or nothing. It never says whether the answer was right."""
    if len(transcript.split()) < SHORT_ANSWER_WORDS and GAVE_UP.search(transcript) and not evaluation.get("contradicts"):
        return ""  # They said they don't know. Pressing them helps nobody.
    goal, lines = _wanted(kind, transcript, evaluation)
    options = [line for line in lines if line not in asked]
    if goal and (options or goal == "deeper") and (own := talk.follow_up(question, transcript, goal, reference)):
        return own
    return options[0] if options else ""


COMPARE = "Say what each one is for, and when you'd choose one over the other."
WANTED = tuple((re.compile(pattern, re.I), line) for pattern, line in (  # By the way a question is put. The first match counts.
    (r"\bdifferences?\b", COMPARE),
    (r"^(what|how) [^?]*, (and|but) (what|when|why|how|where|which)\b|^explain .* and (how|why|when|what)\b", "There are two parts. Take them one at a time, and use everyday words."),
    (r"\bwhen (would|is|are|do) .*, and when\b", "Give one situation for each, and say what makes the difference."),
    (r"\b(differ|different from|related?|versus)\b", COMPARE),
    (r"\bwhy, and\b|\bwhat does (that|this|it) (mean|tell you)\b|\bwhat is happening\b", "First say what causes it. Then say what you'd do about it."),
    (r"\bwhat (happened|is wrong|went wrong|could be wrong|might)\b|\bhow can that be\b", "Say what the most likely cause is, and how you'd check it."),
    (r"\bwhich [^,?]*\bwould you (use|choose|pick)\b|\bwhere (do|would)\b", "Name what you'd choose first. Then give your reasons."),
    (r"\bhow do you (choose|decide)\b", "Say what you'd look at first, and what would make you choose one way or the other."),
    (r"^what (are|do) [^?]*(,| and )[^?]*\?|\beach one\b|^how do [\w, ]+ and \w+ help\b", "Take them one at a time, and say what each one does."),
    (r"\bhow (would|do|could|should) you\b|\bwhat (would|do|can|should) you (?!use\b)|\bwhat steps\b", "Say how you'd go about it, step by step, and give your reasons."),
    (r"\b(how|where) can\b", "Name the ways you know, and say when each one helps."),
    (r"(^|\. )(how|what happens|explain)\b|\bwhat are the steps\b|^what does .* do when\b", "Go through it step by step, from the start to the end."),
    (r"^should\b", "Say yes or no first, then give your reasons."),
    (r"(^|\. )(when|why)\b", "Give the reasons, and a situation where it matters."),
    (r"\bwhich\b", "Name a few, and say what each one is for."),
    (r"\b(add|improve|include|gives? you)\b", "Name the most important things, and say why each one helps."),
))
EXPLAINED = {
    "technical": "Say what it is in everyday words, and what people use it for.",
    "introduction": "Give a short picture of yourself: what you do now, and what you want to do next.",
    "experience": "This is about your own resume. Say what it was, what you did yourself, and how it ended.",
    "motivation": "There is no right or wrong answer here. Give an honest one, with a reason or an example.",
    "behavioural": "Give one real example, from work, college or a project of your own: what happened, what you did, and how it ended.",
}
FOLLOW_UP_EXPLAINED = {
    "technical": "This is about the answer you just gave. Add more detail, or say how and why it works.",
    "motivation": "This is about the answer you just gave. One more sentence with a reason or an example is enough.",
}
FOLLOW_UP_STORY_EXPLAINED = "This is about the example you just gave. It asks for one more part of it, not for a new example."


def explain(kind: str, question: str, is_follow_up: bool = False) -> str:
    """Says what sort of answer is wanted. Written, because the language model's versions gave answers away or asked something else."""
    if is_follow_up:
        return FOLLOW_UP_EXPLAINED.get(kind, FOLLOW_UP_STORY_EXPLAINED)
    wanted = EXPLAINED.get(kind, EXPLAINED["behavioural"])
    if kind == "technical":
        wanted = next((line for pattern, line in WANTED if pattern.search(question)), wanted)
    return wanted


# For questions from before each one had a hint of its own.
HINTS = {
    "technical": "Start with what it is in one sentence. Then say when you'd use it, and what could go wrong.",
    "introduction": "Say what you do now, one thing you're proud of, and what you're looking for next.",
}
STORY_HINT = "Pick one real example. Say what the situation was, what you did yourself, and what changed."
FOLLOW_UP_HINTS = {
    "technical": "Stay with the answer you just gave. Add a reason, a small example, or something that can go wrong.",
    "motivation": "Stay with the answer you just gave. Think of one time it showed, or say why it matters to you.",
}
FOLLOW_UP_STORY_HINT = "Stay with the example you just gave. Say what you did yourself, and what changed because of it."


def hint(kind: str, is_follow_up: bool = False, own: str = "") -> str:
    """`own` is the hint written for this question. In trials the language model's hints gave the answer away."""
    if is_follow_up:
        return FOLLOW_UP_HINTS.get(kind, FOLLOW_UP_STORY_HINT)
    return own or HINTS.get(kind, STORY_HINT)
