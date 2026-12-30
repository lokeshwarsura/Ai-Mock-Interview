"""Turns saved measurements into scores and advice.

Nothing is invented: a measure that is missing gives None, is left out of every average, and the report says so.
"""

from .listening import signs, story
from .matching import assess

KNOWLEDGE_SHARE = 0.7
CONTENT_SHARE = 0.5  # Without skill questions, what was said counts for as much as how they came across.
STATES = ("calm", "upbeat", "tense", "low")
STRONG, WEAK = 70, 40  # From here a skill is strong, and below here it needs work.
UNSURE = 0.45  # Below this, the strongest state is too weak to name.
MIN_READINGS = 3
MIN_MEASURES = 2  # One soft skill alone is not a fair picture of all of them.

EXPRESSIONS = ("neutral", "happy", "surprised", "sad", "angry", "disgusted", "afraid")
MIN_LOOKS = 10
STANDS_OUT = 0.2  # How much more of an expression one question needs than the others.

METHOD = 2  # How the browser reads the voice, the eyes, the face and the body. All but the face were often read wrong before this.
OLD_READINGS = {"voice", "assured", "eyes"}

# How much there has to be before it is scored.
MIN_WORDS, MIN_SECONDS = 30, 12
MIN_WORDS_FOR_WORDING = 60
ENOUGH_WORDS = 150  # With fewer, the report says that the scores are rough.
MIN_MOMENTS = 5  # Of three seconds each.
MIN_EYE_LOOKS = 30
CLEAR_CHANGE = 15  # Two interviews of the same person, talking the same way, differ by 4 to 6 points on average,
CLEAR_CHANGES = {"fluency": 20}  # and by 8 to 10 in this one.

# What is usual, from 190 people talking freely in the recorded meetings of the AMI corpus (tools/voice/measure).
# The middle person says 154 words a minute, with 5 fillers and half a doubtful phrase in every 100 words.
USUAL_PACE = (120, 190)  # Words a minute of nine in ten people.
USUAL_FILLERS, USUAL_HEDGES = 5.2, 0.53
# The scales and weights below follow what viewers thought of people who talked to a webcam (tools/ratings). They rated people
# better the faster they spoke, up to 240 words a minute, and the more they smiled. "Um"s, long gaps, a tense voice, a hand at
# the face and eyes cast down went with lower ratings.
BEST_PACE = (160, 220)
USUAL_MELODY = (1.3, 2.1)  # Semitones that the pitch moves around its middle.
HEARD = 0.55  # Below this share of the words that the sound suggests, the browser missed a good part of the answer.

# How often a reading says so when it is not the case, and when it is, for people the models had never heard or seen.
MISREAD = {("voice", "tense"): (0.01, 0.66), ("voice", "upbeat"): (0.02, 0.70), ("voice", "low"): (0.01, 0.72),
           ("voice", "unsure"): (0.02, 0.78), ("face", "tense"): (0.01, 0.67)}
MISREAD_BEFORE = {("face", "tense"): (0.15, 0.84)}  # By the first method, which took many ordinary faces for tense ones.

SOFT = {
    "confidence": ("Confidence", "Say the main point first and stop there. Leave out \"maybe\" and \"I guess\", and end sentences on a falling note."),
    "composure": ("Composure", "Before you answer, breathe out slowly and give yourself two seconds. A short pause sounds thoughtful, not lost."),
    "energy": ("Energy", "Stress the most important word in each sentence, so your voice goes up and down, and let your face react. Practise one answer as if you were telling a friend."),
    "fluency": ("Fluency", "Swap \"um\" for a silent pause, and plan your first sentence before you start talking."),
    "engagement": ("Eye contact", "Keep this window at the top of your screen, just under the camera, so your eyes stay close to the lens while you talk."),
    "body": ("Body language", "Sit back until your hands show, rest them on the table, and let them move when you make a point."),
    "structure": ("Structure", "Tell examples in three steps: the situation, what you did yourself, and what changed because of it."),
}


def _clip(value: float) -> int:
    return round(max(0, min(100, value)))


def _mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def evaluate(kind: str, question: str, reference: str, transcripts: list[str]) -> dict:
    """`transcripts` is the answer and, if there was one, the reply to its follow-up."""
    said = " ".join(t for t in transcripts if t).strip()
    if kind == "technical":
        tries = [assess(question, reference, said)]
        if tries[0]["contradicts"] and len(transcripts) > 1 and transcripts[-1]:
            tries.append(assess(question, reference, transcripts[-1]))  # They may have corrected themselves.
        return max(tries, key=lambda t: t["score"])
    return {"points": signs(reference, said)} if kind == "motivation" else {"story": story(said)}


def name_state(reading: list[float] | None) -> str | None:
    """The clearest state in one reading, 'unsure' when none stands out, or None when nothing was measured."""
    if not reading:
        return None
    best = max(range(len(STATES)), key=lambda i: reading[i])
    return STATES[best] if reading[best] >= UNSURE else "unsure"


def _between(value: float, worst: float, best: float) -> int:
    """0 at `worst`, 100 at `best`, and a straight line from one to the other."""
    return _clip(100 * (value - worst) / (best - worst))


def _timeline(answer) -> list[dict]:
    camera = answer.camera or {}
    moments = camera.get("timeline") or []
    return moments if camera.get("method") == METHOD else [{k: v for k, v in m.items() if k not in OLD_READINGS} for m in moments]


def _dated(answers) -> bool:
    """True for an interview from before the voice, eye and body readings were corrected."""
    old = [a.camera for a in answers if a.camera and a.camera.get("method") != METHOD]
    return any(camera.get("body") or any(OLD_READINGS & m.keys() for m in camera.get("timeline") or ()) for camera in old)


def _readings(answers, source: str) -> list:
    return [p[source] for a in answers for p in _timeline(a) if p.get(source) is not None]


def _share(source: str, state: str, answers, least: int = MIN_MOMENTS) -> float | None:
    """In how much of the interview a state really showed: the share of the readings, corrected for how often they are wrong."""
    if state == "unsure":
        found = [value < 0.5 for value in _readings(answers, "assured")]
    else:
        found = [name_state(r) == state for r in _readings(answers, source)]
    if len(found) < least:
        return None
    before = any(a.camera.get("method") != METHOD for a in answers if a.camera and a.camera.get("timeline"))
    wrong, right = (MISREAD | MISREAD_BEFORE if before else MISREAD)[source, state]
    return max(0.0, min(1.0, (sum(found) / len(found) - wrong) / (right - wrong)))


def _spoken(answers) -> list[dict]:
    return [a.delivery for a in answers if a.delivery]


def _total(rows: list[dict], key: str) -> float:
    return sum(d.get(key) or 0 for d in rows)


def missed_words(answers) -> bool:
    """Whether the browser wrote down only about half of what was said, going by the sound."""
    heard = [d for d in _spoken(answers) if d.get("sounded")]
    return _total(heard, "sounded") >= MIN_WORDS and _total(heard, "words") < HEARD * _total(heard, "sounded")


def _too_little(answers) -> str:
    """Why speech can't be judged, or nothing when it can."""
    spoken = _spoken(answers)
    if not spoken:
        return "Nothing was spoken. You typed your answers or skipped them."
    words, seconds = _total(spoken, "words"), round(_total(spoken, "seconds"))
    if missed_words(answers):
        return (f"The browser wrote down only {words} of about {round(_total(spoken, 'sounded'))} words, so your pace can't be judged. "
                "A headset or a quieter room helps.")
    if words < MIN_WORDS or seconds < MIN_SECONDS:
        return f"Too little speech to judge: {words} words in {seconds} seconds."
    return ""


def pace(answers) -> int | None:
    """Words a minute over everything spoken."""
    spoken = _spoken(answers)
    seconds = _total(spoken, "seconds")
    return round(_total(spoken, "words") / (seconds / 60)) if seconds >= 5 and _total(spoken, "words") >= 8 and not missed_words(answers) else None


def _rate(count: float, words: float, usual: float, trust: int) -> float:
    """How often for every 100 words. The fewer words there are, the closer it stays to what is usual, because one or two can be chance."""
    return 100 * (count + usual * trust / 100) / (words + trust)


def fillers(answers) -> tuple[int, int] | None:
    """How many fillers in how many words. None when nobody could count the "um"s, because browsers leave them out of the text."""
    spoken = _spoken(answers)
    counted = [d for d in spoken if d.get("ums") is not None]
    if not counted:
        written = sum(sum(d["fillers"].values()) for d in spoken)
        return (written, _total(spoken, "words")) if 100 * written > USUAL_FILLERS * _total(spoken, "words") else None
    ums = ("um", "uh", "er", "erm", "hmm")
    number = sum(max(d["ums"], sum(d["fillers"].get(u, 0) for u in ums)) + sum(n for f, n in d["fillers"].items() if f not in ums) for d in counted)
    return number, _total(counted, "words")


def _brisk(words_a_minute: float) -> int:
    """Full marks from 160 to 220 words a minute, and none at 50 or 330, where hardly anyone talks."""
    least, most = BEST_PACE
    return min(_between(words_a_minute, 50, least), _between(words_a_minute, 330, most))


def _flow(answers) -> tuple[int, str] | None:
    """How fluent the speech was, and what held it back most: the pace, long gaps or fillers. None when there is too little of it."""
    if _too_little(answers):
        return None
    speed, filled, spoken = pace(answers), fillers(answers), _spoken(answers)
    brisk = _brisk(speed)
    parts = [("slow" if speed < BEST_PACE[0] else "fast", brisk, 0.45),
             ("pauses", _between(_total(spoken, "pauses") / (_total(spoken, "seconds") / 60), 6, 0), 0.25),
             ("fillers", _between(_rate(*(filled or (0, 0)), USUAL_FILLERS, 50), 15, 1), 0.3)]  # Uncounted, there are as many as is usual.
    worst = max(parts if filled else parts[:2], key=lambda p: (100 - p[1]) * p[2])
    # The pace holds the rest back: nobody is fluent at 50 words a minute, however few "um"s and gaps there are.
    return _clip(min(sum(score * weight for _, score, weight in parts), 30 + brisk)), worst[0]


FLUENCY_TIPS = {
    "fast": "Slow down a little, and stop for a breath at the end of each sentence.",
    "slow": "Pick up the pace a little. Decide on your first sentence before you speak, then keep going until the point is made.",
    "fillers": SOFT["fluency"][1],
    "pauses": "Plan two or three points before you start, so you know what comes next. One short pause between points is enough.",
}


def _number(count: int, thing: str) -> str:
    return f"{count or 'no'} {thing}{'s' * (count != 1)}"


def _fluency(answers):
    if reason := _too_little(answers):
        return None, reason
    speed, filled, pauses = pace(answers), fillers(answers), round(_total(_spoken(answers), "pauses"))
    note = f"{speed} words a minute"
    if not USUAL_PACE[0] <= speed <= USUAL_PACE[1]:
        note += f", where most people say {USUAL_PACE[0]} to {USUAL_PACE[1]}"
    if filled:
        note += f", {_number(pauses, 'long pause')} and " + (f"about {_number(filled[0], 'filler')} such as \"um\"." if filled[0] else "hardly any fillers.")
    else:
        note += f" and {_number(pauses, 'long pause')}."
    score, worst = _flow(answers)
    return score, note, FLUENCY_TIPS[worst]


def _tension(answers, least: int = MIN_MOMENTS) -> float | None:
    return _mean(_share(source, "tense", answers, least) for source in ("voice", "face"))


def _composure(answers):
    tension = _tension(answers)
    if tension is None:
        return None, "Your voice and face were seen or heard for too short a time."
    score, flow = _clip(100 - 120 * tension), _flow(answers)
    note = f"Signs of tension about {round(tension * 100)}% of the time, after allowing for misreadings." if tension >= 0.01 else "No more signs of tension than in anyone's ordinary talk."
    if flow:
        # In an interview, slow and halting speech is the clearest sign of nerves.
        score = _clip(score * (0.5 + flow[0] / 200))
        note += " Slow or halting speech can still come across as nervous." if flow[0] < 60 else ""
    return score, note


def _energy(answers):
    melodies, up, down = _readings(answers, "melody"), _share("voice", "upbeat", answers), _share("voice", "low", answers)
    if len(melodies) < MIN_MOMENTS and up is None:
        return None, "Too little speech to hear how lively your voice is."
    parts, notes = [], []
    if len(melodies) >= MIN_MOMENTS:
        melody, (least, most) = round(_mean(melodies), 1), USUAL_MELODY
        parts.append((_between(melody, 0.7, 2.6), 0.3))
        notes.append(f"your pitch moves about as much as most people's ({melody} semitones)" if least <= melody <= most else
                     f"your pitch moves {'less' if melody < least else 'more'} than most people's ({melody} semitones, where {least} to {most} is usual)")
    if up is not None:
        parts.append((_clip(60 + 100 * up - 100 * down), 0.1))
        if max(up, down) >= 0.2:  # Less than that can be one stray reading.
            notes.append(f"you sounded {'upbeat' if up > down else 'flat or low'} {round(100 * max(up, down))}% of the time")
    if not _too_little(answers):
        parts.append((_between(pace(answers), 60, 200), 0.2))
    if len(faces := _readings(answers, "face")) >= MIN_MOMENTS:
        parts.append((_between(_mean(face[STATES.index("upbeat")] for face in faces), -0.04, 0.18), 0.4))  # The middle person has 0.06.
    if looks := expressions(answers):
        notes.append(f"you smiled {round(100 * looks['happy'])}% of the time")
    note = ", ".join(notes[:-1]) + " and " * (len(notes) > 1) + notes[-1] + "." if notes else ""
    return _clip(sum(s * w for s, w in parts) / sum(w for _, w in parts)), note[:1].upper() + note[1:]


def eyes(answers) -> dict | None:
    """Where the eyes were, as shares of every look that could be read."""
    counts = [e for a in answers if a.camera and a.camera.get("method") == METHOD and (e := a.camera.get("eyes"))]
    total = {place: sum(e[place] for e in counts) for place in ("contact", "down", "away")}
    looks = sum(total.values())
    return {place: round(n / looks, 2) for place, n in total.items()} if looks >= MIN_EYE_LOOKS else None


def _eye_contact(where: dict) -> int:
    """People look aside to think. Eyes cast down look like reading or hiding, and viewers rated that lower."""
    return _clip(100 - 100 * where["away"] - 150 * where["down"])


def _engagement(answers):
    if where := eyes(answers):
        return _eye_contact(where), f"Eyes on the screen {round(where['contact'] * 100)}% of the time, down {round(where['down'] * 100)}% and away {round(where['away'] * 100)}%."
    facing = _mean(a.camera.get("facing_screen") for a in answers if a.camera)
    if facing is None or _dated(answers):
        return None, "Your eyes couldn't be seen for long enough while you spoke."
    # Eyes behind shiny glasses, for example. Facing the screen is only part of looking at it.
    return _clip(80 * facing), f"Facing the screen {round(facing * 100)}% of the time. Your eyes weren't measured."


def _bodies(answers) -> list[dict]:
    return [b for a in answers if a.camera and a.camera.get("method") == METHOD and (b := a.camera.get("body")) and b["looks"]]


def _body(answers):
    bodies = _bodies(answers)
    looks = sum(b["looks"] for b in bodies)
    if looks < MIN_LOOKS:
        return None, "Your shoulders and hands couldn't be seen for long enough."

    def share(key):
        seen = [b for b in bodies if b[key] is not None]
        total = sum(b["looks"] for b in seen)
        return sum(b[key] * b["looks"] for b in seen) / total if total else None

    gestures, touching, swaying, slumped = (share(k) for k in ("gestures", "touching_face", "swaying", "slumped"))
    # Hands that never show can't be seen making a point, so that part stays low. With hands in view, the middle person gestures in
    # 20% of the looks, and one in four in more than 36%.
    parts = [(_clip(100 - 250 * touching), 0.35), (_clip(100 - 150 * swaying), 0.1), (_clip(100 - 120 * slumped), 0.2),
             (30 if gestures is None else _clip(40 + 150 * gestures), 0.35)]
    notes = [f"Hand near your face {round(touching * 100)}% of the time" if touching >= 0.1 else "Steady posture" if max(swaying, slumped) < 0.2 else "Hands kept away from your face"]
    notes.append("your hands were never in view" if gestures is None else f"gestures {round(gestures * 100)}% of the time")
    if swaying >= 0.2:
        notes.append(f"moving about {round(swaying * 100)}%")
    if slumped >= 0.2:
        notes.append(f"leaning over {round(slumped * 100)}%")
    tips = {"touch": (touching, "Rest your hands on the table between points. A hand at your face hides it and reads as doubt."),
            "sway": (swaying * 0.75, "Put both feet flat on the floor and sit back in the chair. That stops the swaying."),
            "slump": (slumped * 0.6, "Bring the camera up to eye level and level your shoulders.")}
    worst, tip = max(tips.values())
    note = notes[0] + "".join(f", {n}" for n in notes[1:]) + "."
    return _clip(sum(s * w for s, w in parts)), note, *([tip] if worst >= 0.1 else [])


def confidence(answers) -> dict | None:
    """How sure they came across: fluent speech, the wording, the sound of the voice and the eyes. Needs at least two of them."""
    if (flow := _flow(answers)) is None:
        return None
    parts, spoken = [("Flow of speech", flow[0], 0.4)], [d for d in _spoken(answers) if "hedges" in d]
    if (words := _total(spoken, "words")) >= MIN_WORDS_FOR_WORDING:
        parts.append(("Wording", _between(_rate(_total(spoken, "hedges"), words, USUAL_HEDGES, 200), 2.1, 0.1), 0.2))
    if (doubt := _share("voice", "unsure", answers)) is not None:
        # The voice can only show that someone sounds unsure. Most people don't, so that alone is no proof of confidence.
        parts.append(("Voice", _clip(85 * (1 - doubt)), 0.2))
    if where := eyes(answers):
        parts.append(("Eye contact", _eye_contact(where), 0.2))
    if len(parts) < MIN_MEASURES:
        return None
    return {"score": _clip(sum(s * w for _, s, w in parts) / sum(w for *_, w in parts)),
            "parts": [{"name": n, "score": s} for n, s, _ in parts], "hedges": sum((a.delivery or {}).get("hedges", 0) for a in answers)}


def _confidence(answers):
    found = confidence(answers)
    if found is None:
        return None, _too_little(answers) or "Too little could be measured."
    weakest = min(found["parts"], key=lambda p: p["score"])
    tips = {"Voice": "Breathe out before you speak and finish each sentence at full volume. A voice that fades sounds unsure.",
            "Eye contact": SOFT["engagement"][1], "Wording": SOFT["confidence"][1],
            "Flow of speech": FLUENCY_TIPS[_flow(answers)[1]]}
    strongest, name = max(found["parts"], key=lambda p: p["score"]), lambda part: part["name"].lower()
    if weakest["score"] < STRONG:
        note = f"Helped most by your {name(strongest)}, held back most by your {name(weakest)}."
    else:
        *first, last = map(name, found["parts"])
        note = f"Your {', '.join(first)} and {last} came across as sure."
    return found["score"], note, tips[weakest["name"]]


def _structure(answers):
    stories = [a.evaluation["story"] for a in answers
               if a.kind in {"experience", "behavioural"} and a.evaluation and "story" in a.evaluation and a.transcript]
    if not stories:
        asked = any(a.kind in {"experience", "behavioural"} for a in answers)
        return None, "You didn't answer the questions that ask for an example." if asked else "No question here asked for an example."
    missing = [part for part in ("situation", "action", "result") if not all(s[part] for s in stories)]
    words = {"situation": "the situation", "action": "what you did yourself", "result": "the result"}
    note = f"Missing in at least one example: {', '.join(words[m] for m in missing)}." if missing else "Your examples had a situation, your own actions and a result."
    return _clip(100 * _mean(sum(s.values()) / len(s) for s in stories)), note


MEASURES = {"confidence": _confidence, "composure": _composure, "energy": _energy, "fluency": _fluency,
            "engagement": _engagement, "body": _body, "structure": _structure}


def _tensest(answers) -> str | None:
    """The question where tension stood out, if one did."""
    found = [(tension, a.category) for a in answers if (tension := _tension([a], MIN_READINGS)) is not None]
    return max(found)[1] if found and max(found)[0] >= 0.35 else None


CORRECTED = "This interview is from before the voice, eye and body readings were corrected, so this can't be scored."


def soft_skills(answers) -> dict:
    dated, skills, spoken = _dated(answers), [], _spoken(answers)
    for key, measure in MEASURES.items():
        score, note, *tip = measure(answers)
        if score is None and dated and key not in {"fluency", "structure"}:
            note = CORRECTED
        skills.append({"key": key, "name": SOFT[key][0], "score": score, "note": note, "tip": tip[0] if tip else SOFT[key][1]})
    ranked = sorted((s for s in skills if s["score"] is not None), key=lambda s: -s["score"])
    mean = _mean(s["score"] for s in ranked) if len(ranked) >= MIN_MEASURES else None
    words = _total(spoken, "words")
    return {
        "score": round(mean) if mean is not None else None, "skills": skills,
        "strengths": [s["key"] for s in ranked[:2] if s["score"] >= STRONG],
        "improve": ranked[-1]["key"] if ranked and ranked[-1]["score"] < 85 else None,
        "tensest": _tensest(answers), "dated": dated,
        "basis": {"words": words, "seconds": round(_total(spoken, "seconds")), "enough": words >= ENOUGH_WORDS} if spoken else None,
    }


def changes(now: dict, before: dict) -> dict[str, int]:
    """How much each soft skill moved since the interview before. Small steps say nothing, nor do scores that rest on little speech or on
    different ways of measuring."""
    alike = {"fluency", "structure"} if now["dated"] != before["dated"] else set(SOFT)
    if not all(s["basis"] and s["basis"]["enough"] for s in (now, before)):
        alike = alike - {"confidence", "composure", "energy", "fluency"}
    old = {s["key"]: s["score"] for s in before["skills"]}
    moved = {s["key"]: s["score"] - old[s["key"]] for s in now["skills"] if s["key"] in alike and None not in (s["score"], old[s["key"]])}
    return {key: step for key, step in moved.items() if abs(step) >= CLEAR_CHANGES.get(key, CLEAR_CHANGE)}


def knowledge_of(answer) -> int | None:
    """None when it isn't a knowledge question, or was never reached or scored."""
    if answer.kind != "technical" or answer.is_follow_up or answer.submitted_at is None:
        return None
    return (answer.evaluation or {}).get("score")


def told(answer) -> float | None:
    """The share of what an interviewer listens for that was in an answer about themselves. None for any other answer."""
    if answer.is_follow_up or answer.submitted_at is None or not answer.evaluation:
        return None
    if answer.kind == "motivation":
        return _mean(p["cover"] == "covered" for p in answer.evaluation.get("points", ()))
    if answer.kind in {"experience", "behavioural"} and (parts := answer.evaluation.get("story")):
        return sum(parts.values()) / len(parts)
    return None


def level(score: float) -> str:
    return "Strong" if score >= STRONG else "Getting there" if score >= WEAK else "Needs work"


def by_skill(answers) -> list[dict]:
    return average_by_skill((a.category, score) for a in answers if (score := knowledge_of(a)) is not None)


def average_by_skill(pairs) -> list[dict]:
    """`pairs` holds the skill and the score of each answer."""
    scores: dict[str, list[float]] = {}
    for skill, score in pairs:
        scores.setdefault(skill, []).append(score)
    found = [{"name": n, "score": round(_mean(v)), "level": level(_mean(v)), "answers": len(v)} for n, v in scores.items()]
    return sorted(found, key=lambda s: -s["score"])


def totals(answers) -> dict:
    """`content` is what was said in answers about themselves. It only counts when there were no skill questions."""
    knowledge, content = _mean(knowledge_of(a) for a in answers), _mean(told(a) for a in answers)
    content = 100 * content if content is not None and knowledge is None else None
    soft = soft_skills(answers)
    main, share = (content, CONTENT_SHARE) if knowledge is None else (knowledge, KNOWLEDGE_SHARE)
    if main is None or soft["score"] is None:
        overall = main if main is not None else soft["score"]
    else:
        overall = share * main + (1 - share) * soft["score"]
    whole = lambda value: round(value) if value is not None else None
    return {"overall": whole(overall), "knowledge": whole(knowledge), "content": whole(content), "soft": soft}


def feelings(answers) -> dict:
    """How much of the interview each state took up, from the voice and the face separately."""
    result = {}
    for source in ("voice", "face"):
        named = [name_state(r) for r in _readings(answers, source)]
        result[source] = ({s: round(named.count(s) / len(named), 2) for s in (*STATES, "unsure")}
                          if len(named) >= MIN_READINGS else None)
    return result


def came_across(answers) -> dict:
    """The clearest readings of one answer, each None when it wasn't measured."""
    sure, where, faces = confidence(answers), eyes(answers), expressions(answers)
    return {"confidence": sure["score"] if sure else None, "contact": where["contact"] if where else None,
            "expression": max(faces, key=faces.get) if faces else None, "pace": pace(answers)}


def expressions(answers) -> dict | None:
    """The share of the seven basic expressions on the face, over the whole interview."""
    counts = [c for a in answers if (c := (a.camera or {}).get("expressions"))]
    total = sum(map(sum, counts))
    if total < MIN_LOOKS:
        return None
    return {name: round(sum(c[i] for c in counts) / total, 3) for i, name in enumerate(EXPRESSIONS)}


def face_note(answers) -> dict | None:
    """The main expression, and the question on which another one stood out most, if any did."""
    questions = {}
    for a in answers:
        found = [p["emotions"] for p in _timeline(a) if p.get("emotions")]
        questions.setdefault(a.parent.id if a.parent else a.id, []).extend(found)
    every = [e for found in questions.values() for e in found]
    if len(every) < MIN_READINGS:
        return None
    mean = lambda readings: [sum(r[i] for r in readings) / len(readings) for i in range(len(EXPRESSIONS))]
    overall = mean(every)
    best = max(range(len(overall)), key=overall.__getitem__)
    change = None
    for key, found in questions.items():
        rest = [e for other, readings in questions.items() if other != key for e in readings]
        if len(found) < 2 or len(rest) < 2:  # One glance is not a change.
            continue
        here, elsewhere = mean(found), mean(rest)
        for i in range(1, len(EXPRESSIONS)):
            more = here[i] - elsewhere[i]
            if more >= STANDS_OUT and (change is None or more > change["here"] - change["elsewhere"]):
                change = {"answer_id": key, "emotion": EXPRESSIONS[i], "here": round(here[i], 2), "elsewhere": round(elsewhere[i], 2)}
    return {"main": EXPRESSIONS[best], "change": change}


def wording(answers) -> dict | None:
    """Sentiment and emotions of the words, over every answer about themselves."""
    found = [w for a in answers if (w := (a.evaluation or {}).get("words"))]
    if not found:
        return None
    parts = [p for w in found for p in w["parts"]]
    return {
        "sentiment": {s: round(parts.count(s) / len(parts), 2) for s in ("positive", "neutral", "negative")},
        "emotions": {name: round(sum(w["emotions"][name] * len(w["parts"]) for w in found) / len(parts), 3)
                     for name in found[0]["emotions"]},
    }


def _assured(value: float | None) -> str | None:
    return None if value is None else "sure" if value >= 0.5 else "hesitant" if value < 0.35 else "between"


def track(answer) -> list[dict]:
    return [{"t": p["t"], "voice": name_state(p.get("voice")), "face": name_state(p.get("face")), "emotions": p.get("emotions"), "eyes": p.get("eyes"),
             "assured": _assured(p.get("assured"))} for p in _timeline(answer)]
