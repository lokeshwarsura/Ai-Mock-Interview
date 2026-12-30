import io
import random
import re
from itertools import zip_longest
from pathlib import Path
from types import SimpleNamespace

import pytest
from pypdf import PdfWriter

from backend.app import interviewer, talk, words
from backend.app.delivery import count_hedges, count_words, measure
from backend.app.feedback import (changes, confidence, evaluate, expressions, eyes, face_note, feelings, name_state, pace, soft_skills, totals,
                                  track, wording)
from backend.app.interviewer import follow_up
from backend.app.listening import SIGNS, signs, story
from backend.app.matching import assess, key_points
from backend.app.questions import ABOUT_WORK, DIFFICULTIES, LENGTHS, people_bank, plan, skill_bank, written_hint
from backend.app.resume_parser import GROUPS, SKILLS, WORK_LINES, ResumeError, analyse, extract_text, find_skills, work_lines


def test_pace_comes_from_words_and_time():
    result = measure("one two three four five six seven eight nine ten", 30, 2, 1.94)
    assert result["words_per_minute"] == 20
    assert (result["pauses"], result["longest_pause"]) == (2, 1.9)


def test_nothing_spoken_is_not_measured():
    assert measure("", 30, 0, 0) is None
    assert measure("hello", 0, 0, 0) is None


def test_very_short_answer_has_no_pace():
    assert measure("yes I do", 2, 0, 0)["words_per_minute"] is None


def test_fillers_count_only_clear_fillers():
    assert measure("Um, I like maps, so um you know it works", 10, 0, 0)["fillers"] == {"um": 2, "you know": 1}


def test_words_in_other_scripts_count():
    assert count_words("नमस्ते it's state-of-the-art") >= 3


def test_resume_without_skills_is_reported_as_none():
    assert find_skills("I enjoy gardening. I go outside and react to the weather.") == []


def test_skills_are_exact():
    assert find_skills("Skills: C++, C#, React.js, Go, PostgreSQL") == ["C++", "C#", "React", "Go", "PostgreSQL"]
    assert "Java" not in find_skills("JavaScript only")


def test_unreadable_resumes_explain_themselves():
    blank = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.write(blank)
    with pytest.raises(ResumeError, match="no readable text"):
        extract_text("scan.pdf", blank.getvalue())
    with pytest.raises(ResumeError, match="can't be opened"):
        extract_text("bad.pdf", b"not a pdf")
    with pytest.raises(ResumeError, match="PDF or .txt"):
        extract_text("cv.docx", b"x" * 50)


RESUME = """Asha Rao
Summary
Developer who enjoys Rust
Technical Skills
Languages: Python, Java
Tools: Docker, Git
Projects
Library system
- Built a REST API in Python with Flask
Technologies: Python, MySQL
Education
B.Tech, coursework in Machine Learning
"""


def test_resume_analysis_tells_used_skills_from_listed_ones():
    found = {s["name"]: s for s in analyse(RESUME)}
    assert {n: s["used"] for n, s in found.items()} == {
        "Python": True, "Java": False, "Flask": True, "Docker": False, "Git": False, "MySQL": True, "REST APIs": True,
        "Machine Learning": False, "Rust": False}
    assert found["Flask"]["evidence"] == "Built a REST API in Python with Flask." and found["Docker"]["evidence"] is None


def test_resume_without_sections_does_not_guess():
    assert [(s["name"], s["used"]) for s in analyse("Python and Docker for years")] == [("Python", None), ("Docker", None)]


@pytest.mark.parametrize("text, skill, found", [
    ("Languages: C, C++, Java", "C", True), ("Known languages: C and Python", "C", True), ("C programming", "C", True), ("C/C++", "C", True),
    ("Vitamin C supplements", "C", False), ("C++ and C#", "C", False), ("Objective-C", "C", False), ("Grade C in maths", "C", False),
    ("Tools: MS Excel, Word", "Excel", True), ("I excel at teamwork", "Excel", False), ("Excel in every task", "Excel", False),
    ("Core subjects: DBMS, OOPs, DSA", "Data Structures", True), ("Core subjects: DBMS, OOPs, DSA", "OOP", True),
    ("Operating Systems: Windows, Linux", "Operating Systems", False), ("DBMS, Operating Systems", "Operating Systems", True),
])
def test_the_newer_skills_are_found_only_where_they_are_meant(text, skill, found):
    assert (skill in find_skills(text)) == found


PDF_LIKE = """Asha Rao
asha@example.com, 98765 43210
Projects
Food ordering
\u2022 Developed a web application for ordering food from the college canteen with
React and Node.js, and an admin page for the
canteen staff
\u2022 Tested it with 60 students and \ufb01xed the problems they reported
Technologies: React, Node.js, Express, MySQL
Internship & Training
Web Development Intern, ABC Technologies, Hyderabad May 2024 - July 2024
Led a team of three that moved the site to a new server. Cut the time a release takes from two hours to ten minutes.
Mail me at asha@example.com for the full report of this project
Achievements
Organised the annual tech fest for 500 students
Declaration
I declared that all of the above is true
"""


def test_the_lines_about_their_work_are_whole_and_worth_asking_about():
    text = extract_text("cv.txt", PDF_LIKE.encode())
    assert work_lines(text) == [
        "Developed a web application for ordering food from the college canteen with React and Node.js, and an admin page for the canteen staff.",
        "Tested it with 60 students and fixed the problems they reported.",
        "Led a team of three that moved the site to a new server.",
        "Cut the time a release takes from two hours to ten minutes.",
        "Organised the annual tech fest for 500 students."]
    assert {s["name"]: s["used"] for s in analyse(text)}["MySQL"] is True
    assert work_lines("I like Python and Docker very much indeed") == []
    many = "Projects\n" + "\n".join(f"- Built the page number {i} of the site" for i in range(40))
    assert len(work_lines(many)) == WORK_LINES


QUESTIONS = [q for found in skill_bank().values() for q in found]


def test_every_skill_has_a_group_and_six_questions():
    grouped = [s for names in GROUPS.values() for s in names]
    assert sorted(grouped) == sorted(SKILLS) and set(skill_bank()) == set(SKILLS)
    assert len({q.text for q in QUESTIONS}) == len({q.key for q in QUESTIONS}) == 420
    assert all([q.difficulty for q in found] == [d for d in DIFFICULTIES for _ in range(2)] for found in skill_bank().values())
    for q in QUESTIONS:
        points = key_points(q.reference)
        assert len(q.key) <= 40 and 2 <= len(points) <= 5 and q.text[-1] in "?." and all(p[-1] == "." for p in points), q.key
        assert 4 <= len(q.hint.split()) <= 30 and q.hint[-1] in ".?" and written_hint(q.key, q.text) == q.hint, q.key


def test_questions_about_the_person_are_complete():
    bank = people_bank()
    everyone = [q for found in bank.values() for q in found]
    assert {kind: len(found) for kind, found in bank.items()} == {"introduction": 3, "behavioural": 26, "motivation": 11}
    assert len({q.key for q in everyone}) == len({q.text for q in everyone}) == 40 and all(len(q.hint.split()) >= 10 for q in everyone)
    assert all(len(signs(q.reference, "nothing")) == 2 for q in bank["motivation"]) and not any(q.reference for q in bank["behavioural"])
    assert written_hint("b0", "A question that was rewritten since") == "" and written_hint("r:Python", "An old one") == ""


@pytest.mark.parametrize("q", QUESTIONS[::9], ids=lambda q: q.key)
def test_a_hint_or_the_question_itself_is_no_answer(q):
    assert assess(q.text, q.reference, q.text)["score"] == 0 and assess(q.text, q.reference, q.hint)["score"] < 60
    best = assess(q.text, q.reference, q.reference)
    assert best["score"] >= 80 and not best["contradicts"]


SKILL = lambda name, used=None, evidence=None: {"name": name, "used": used, "evidence": evidence}
MINE = [SKILL("Tableau", False), SKILL("Docker", True, "Ran it in Docker"), SKILL("Redis", False), SKILL("SQL", True)]
LINES = ["Built a library site with Docker.", "Organised the tech fest for 500 students.", "Moved the blog to WordPress and PHP."]


@pytest.mark.parametrize("skills", [MINE, MINE[:1], MINE[:2]])
@pytest.mark.parametrize("length", LENGTHS)
def test_interviews_get_harder_and_never_repeat(skills, length):
    for seed in range(20):
        chosen = plan(skills, length, [], {}, rng=random.Random(seed), lines=LINES)
        levels = [DIFFICULTIES.index(q.difficulty) for q in chosen if q.kind == "technical"]
        assert len({q.key for q in chosen}) == len(chosen) and len(levels) == len(LENGTHS[length])
        assert levels == sorted(levels) and all(q.hint and len(q.key) <= 40 for q in chosen)
        assert {q.category for q in chosen if q.kind == "technical"} <= {s["name"] for s in skills}


def technical(chosen):
    return [(q.category, q.difficulty) for q in chosen if q.kind == "technical"]


def test_untested_then_weakest_skills_come_first():
    names = lambda scores: [skill for skill, _ in technical(plan(MINE, "short", [], scores))]
    assert names({"Tableau": 90, "Docker": 80})[:2] == ["SQL", "Redis"]
    assert names({"Tableau": 90, "Docker": 80, "Redis": 10, "SQL": 40}) == ["Redis", "SQL", "Docker"]


def test_questions_are_harder_where_they_did_well_and_easier_where_they_struggled():
    levels = lambda score: [level for _, level in technical(plan(MINE, "short", [], {"SQL": score}, "SQL"))]
    assert levels(90) == ["Medium", "Hard", "Hard"] and levels(55) == ["Easy", "Medium", "Hard"] and levels(20) == ["Easy", "Easy", "Medium"]
    both = technical(plan([SKILL("SQL"), SKILL("Docker")], "short", [], {"SQL": 95, "Docker": 96}))
    assert [level for _, level in both] == ["Medium", "Hard", "Hard"]


def test_every_question_comes_up_before_any_comes_back():
    asked = []
    for _ in range(2):
        chosen = [q.key for q in plan(MINE, "full", asked, {}, "Redis")]
        assert not set(chosen) & set(asked)
        asked = chosen[::-1] + asked
    assert len(set(asked)) == 6  # All there are for one skill.
    third = [q.key for q in plan(MINE, "full", asked, {}, "Redis")]
    assert set(third) == set(asked[3:])  # Then those from longest ago.


def test_resume_questions_change_with_every_interview():
    asked, seen = [], []
    for _ in range(4):
        chosen = plan(MINE, "short", asked, {}, lines=LINES)
        seen.append(next(q for q in chosen if q.kind == "experience"))
        asked = [q.key for q in chosen[::-1]] + asked
    assert len({q.text for q in seen}) == 4 and {q.key.split(":")[-1] for q in seen} == set(ABOUT_WORK)
    said = " ".join(q.text for q in seen)
    assert "library site" in said and "tech fest" in said and "WordPress" not in said  # PHP is not on their list.
    assert {q.category for q in seen} == {"Docker", "Experience"}


def test_a_full_interview_also_asks_about_a_skill_without_an_example():
    about = [q.text for q in plan(MINE, "full", [], {}, lines=LINES) if q.kind == "experience"]
    assert len(about) == 2 and about[0].startswith("Your resume says:") and "but not where you used it" in about[1]
    nothing = [q for q in plan([SKILL("Docker", True, "Ran it in Docker")], "short", [], {}) if q.kind == "experience"]
    assert [q.text for q in nothing] == ["Your resume lists Docker. Tell me about something you did with it, and how it turned out."]
    subject = plan([SKILL("Operating Systems", False)], "short", [], {})[1].text
    assert subject.endswith("Tell me about something you built or solved where that knowledge helped you.")


def test_an_hr_interview_has_no_skill_questions_and_varies():
    first = plan(MINE, "hr", [], {})
    assert [q.kind for q in first] == ["introduction", "motivation", "motivation"] + ["behavioural"] * 3 + ["motivation"]
    assert [q.category for q in first if q.kind == "motivation"] == ["Motivation", "Strengths", "Closing"]
    assert len({q.category for q in first if q.kind == "behavioural"}) == 3
    second = plan(MINE, "hr", [q.key for q in first[::-1]], {})
    assert not {q.key for q in first} & {q.key for q in second}


def of(skill, difficulty):
    return next(q for q in skill_bank()[skill] if q.difficulty == difficulty)


# Each answer is in ordinary spoken words, not the words of the key points.
CASES = [
    ("Python", "Medium", "you can add and remove things in a list but once a tuple is made it stays the same, so i'd use "
     "a tuple for a fixed record or as a dictionary key and a list for something that grows", 65, 100),
    ("Python", "Medium", "tuples can be changed after you make them but lists can never be changed", 0, 35),
    ("Python", "Medium", "i like working with people and i am a fast learner who enjoys football", 0, 15),
    ("Python", "Medium", "what is the difference between a list and a tuple in python and when would you use each", 0, 0),
    ("JavaScript", "Easy", "let and const only live inside the block and var is for the whole function. const cannot be "
     "reassigned but let can, and var gets hoisted", 65, 100),
    ("JavaScript", "Easy", "", 0, 0), ("JavaScript", "Easy", "no idea", 0, 0),
]


@pytest.mark.parametrize("skill,difficulty,said,low,high", CASES)
def test_answers_are_judged_by_meaning(skill, difficulty, said, low, high):
    q = of(skill, difficulty)
    result = assess(q.text, q.reference, said)
    assert low <= result["score"] <= high, result
    assert len(result["points"]) == len(key_points(q.reference))


@pytest.mark.parametrize("question, right, mixed_up", [
    ("What is the difference between TCP and UDP?",
     "tcp makes a connection and guarantees that everything arrives in order, that is why web pages use it. udp just fires packets without checking and is good for live video",
     "udp makes a connection and guarantees that everything arrives in order, that is why web pages use it. tcp just fires packets without checking and is good for live video"),
    ("What is the difference between props and state in React?",
     "props come from the parent and the component can't change them, state belongs to the component itself and when it changes the component renders again",
     "state comes from the parent and the component can't change it, props belong to the component itself and when they change the component renders again"),
    ("What is the difference between a stack and a queue? Give an example of each.",
     "in a stack the last thing you put in comes out first like undo, in a queue the first one in comes out first like a printer",
     "in a queue the last thing you put in comes out first like undo, in a stack the first one in comes out first like a printer"),
])
def test_two_things_mixed_up_are_noticed(question, right, mixed_up):
    q = next(q for q in QUESTIONS if q.text == question)
    assert assess(q.text, q.reference, right)["score"] >= 60 and not assess(q.text, q.reference, right)["contradicts"]
    wrong = assess(q.text, q.reference, mixed_up)
    assert wrong["contradicts"] and wrong["score"] <= 35


def test_a_general_remark_earns_little():
    for text in ("What is Docker, and what problem does it solve?", "What is a REST API?", "What is dynamic programming, and when would you use it?"):
        q = next(q for q in QUESTIONS if q.text == text)
        said = "it is a very important concept in software and it is used in many companies because it makes the work easier and faster"
        assert assess(q.text, q.reference, said)["score"] <= 35, text


def test_a_reversed_answer_is_called_out():
    q = of("Python", "Medium")
    assert assess(q.text, q.reference, "tuples can be changed after you make them but lists can never be changed")["contradicts"]
    for fair in ("lists can be changed and tuples cannot",
                 "you can add and remove things in a list but once a tuple is made it stays the same, so i'd use a tuple for "
                 "a fixed record or as a dictionary key and a list for something that grows"):
        assert not assess(q.text, q.reference, fair)["contradicts"]


CASES_FILE = (Path(__file__).parent / "listening_cases.txt").read_text(encoding="utf-8")


def right_share(kind, wanted, found):
    pairs = [(letter in labels, heard) for labels, heard, letter in found]
    good = sum(a == b for a, b in pairs) / len(pairs)
    assert good >= wanted, f"{kind}: {good:.0%}"


def test_the_parts_of_spoken_stories_are_found():
    stories = CASES_FILE.split("# stories\n")[1].split("# motivation\n")[0].splitlines()
    rows = [(labels, story(text)) for labels, text in (line.split("|", 1) for line in stories)]
    assert len(rows) == 54
    for part in ("situation", "action", "result"):
        right_share(part, 0.92, [(labels, parts[part], part[0].upper()) for labels, parts in rows])


def test_reasons_examples_steps_and_outcomes_are_found():
    wanted = {q.key: q.reference for q in people_bank()["motivation"]}
    letters = {"reason": "R", "liking": "R", "example": "E", "step": "S", "result": "O"}
    found = {}
    for line in CASES_FILE.split("# motivation\n")[1].splitlines():
        key, labels, text = (part.strip() for part in line.split("|", 2))
        for part in signs(wanted[key], text):
            found.setdefault(letters[part["part"]], []).append((labels, part["cover"] == "covered", letters[part["part"]]))
    assert set(found) == set("RESO") and set(letters) == {*SIGNS, "result"}
    for kind, rows in found.items():
        right_share(kind, 0.92, rows)


def test_an_interview_without_skill_questions_is_scored_on_what_was_said():
    wanted = people_bank()["motivation"][0].reference
    full = evaluate("motivation", "Why?", wanted, ["because i like solving problems, and last year i built a site for our library", ""])
    thin = evaluate("motivation", "Why?", wanted, ["it is a good field", "because i enjoy it"])
    assert [p["cover"] for p in full["points"]] == ["covered", "covered"] and [p["cover"] for p in thin["points"]] == ["covered", "missed"]
    answers = [person("motivation", evaluation=full), person("behavioural", evaluation={"story": story("last year i built a site and we won")}),
               person("motivation", evaluation=thin)]
    found = totals(answers)
    assert (found["knowledge"], found["content"], found["overall"]) == (None, 83, 83)
    with_skill = totals([*answers, person("technical", evaluation={"score": 40})])
    assert (with_skill["knowledge"], with_skill["content"], with_skill["overall"]) == (40, None, 40)


def test_story_parts():
    assert story("Last year I built the API and in the end it was twice as fast") == {
        "situation": True, "action": True, "result": True}
    assert story("I like computers") == {"situation": False, "action": False, "result": False}
    assert story("I would really like to work here")["action"] is False


def person(kind="experience", transcript="I did it", voice=(), face=(), method=2, **more):
    timeline = [{"t": i * 3} | ({"voice": v} if v else {}) | ({"face": f} if f else {})
                for i, (v, f) in enumerate(zip_longest(voice, face))]
    values = dict(kind=kind, category="Python", transcript=transcript, is_follow_up=False, submitted_at=1, delivery=None,
                  evaluation=None, camera={"in_frame": None, "facing_screen": None, "timeline": timeline, "method": method} if timeline else None)
    return SimpleNamespace(**values | more)


CALM, TENSE, FLAT, LOW = [0.8, 0.1, 0.05, 0.05], [0.05, 0.05, 0.85, 0.05], [0.25, 0.25, 0.25, 0.25], [0.05, 0, 0.05, 0.9]
RESTING = [0.5, 0.05, 0.3, 0.15]  # What a face at rest is given: mostly neutral, and never quite free of the rest.


def skill(answers, key):
    return next(s for s in soft_skills(answers)["skills"] if s["key"] == key)


def test_tension_lowers_composure():
    score = lambda answers: skill(answers, "composure")["score"]
    assert score([person(voice=[CALM] * 6)]) > 90 and score([person(voice=[TENSE] * 6, face=[TENSE] * 6)]) < 25
    assert 30 < score([person(voice=[CALM] * 6, face=[TENSE] * 6)]) < 70
    assert score([person(voice=[TENSE] * 2)]) is None  # Too little to say anything.


def test_a_resting_face_and_a_few_misread_moments_are_not_tension():
    assert skill([person(voice=[CALM] * 10, face=[RESTING] * 10)], "composure")["score"] == 100
    assert skill([person(voice=[CALM] * 100, face=[RESTING] * 99 + [TENSE])], "composure")["score"] == 100
    # Faces used to be called tense far more often than they were, so one moment in ten said nothing then. Now it does.
    seldom = lambda method: skill([person(voice=[CALM] * 10 if method == 2 else (), face=[RESTING] * 9 + [TENSE], method=method)], "composure")["score"]
    assert seldom(1) == 100 and 85 < seldom(2) < 100
    assert "No more" in skill([person(voice=[CALM] * 10, face=[RESTING] * 10)], "composure")["note"]


def test_unclear_moments_are_called_unclear():
    assert name_state(FLAT) == "unsure" and name_state(TENSE) == "tense" and name_state(None) is None
    assert feelings([person(voice=[FLAT, FLAT, CALM, CALM])])["voice"]["unsure"] == 0.5


def test_the_most_tense_question_is_named_only_when_tension_stood_out():
    calm = person(voice=[CALM] * 6)
    tense = person(voice=[TENSE] * 6, category="SQL")
    assert soft_skills([calm, tense])["tensest"] == "SQL" and soft_skills([calm])["tensest"] is None


def spoken(words=130, seconds=60, hedges=0, **more):
    return {"words": words, "seconds": seconds, "fillers": {}, "pauses": 0, "hedges": hedges, "ums": 3, "sounded": words} | more


@pytest.mark.parametrize("given,tip", [
    (spoken(300), "Slow down"), (spoken(60), "Pick up the pace"), (spoken(ums=20), "silent pause"), (spoken(pauses=6), "Plan two or three points")])
def test_the_fluency_tip_fits_the_problem(given, tip):
    fluency = skill([person(delivery=given)], "fluency")
    assert fluency["score"] < 80 and tip in fluency["tip"]


def test_an_ordinary_speaker_gets_a_good_score_and_a_halting_one_does_not():
    ordinary = skill([person(delivery=spoken(154, ums=6, pauses=1, fillers={"you know": 1}))], "fluency")
    assert 80 <= ordinary["score"] <= 95 and "154 words a minute" in ordinary["note"]
    given = [(16, 19.9, 2), (2, 12.1, 0), (11, 9.9, 0), (6, 10.1, 1), (17, 15.0, 0)]  # Words, seconds and pauses of a real interview.
    halting = [person(delivery=spoken(w, s, pauses=p, ums=None, sounded=None)) for w, s, p in given]
    assert skill(halting, "fluency")["score"] < 40
    assert soft_skills(halting)["basis"] == {"words": 52, "seconds": 67, "enough": False}


def test_a_quick_pace_is_no_fault_and_a_slow_one_is():
    """Viewers of 2,000 talks to a webcam rated people better the faster they spoke, up to 240 words a minute."""
    fluency = lambda pace: skill([person(delivery=spoken(pace, ums=0))], "fluency")
    assert min(fluency(160)["score"], fluency(220)["score"]) >= 97 > fluency(140)["score"] > fluency(120)["score"] + 5 > 75
    assert "most people" not in fluency(190)["note"] and "most people say 120 to 190" in fluency(230)["note"]
    assert "Slow down" in fluency(290)["tip"] and "Pick up the pace" in fluency(120)["tip"]


def test_slow_or_halting_speech_also_lowers_composure():
    composure = lambda state, **more: skill([person(voice=[state] * 10, face=[state] * 10, delivery=spoken(**more))], "composure")
    assert composure(CALM, words=160)["score"] > 93 and "nervous" not in composure(CALM, words=160)["note"]
    assert composure(CALM, words=60, pauses=4)["score"] < 70 and "nervous" in composure(CALM, words=60, pauses=4)["note"]
    assert composure(TENSE, words=160)["score"] < 25  # Fluent speech doesn't hide a tense voice and face.


def test_ums_the_browser_left_out_are_counted_from_the_sound():
    few, many = (skill([person(delivery=spoken(ums=n))], "fluency") for n in (1, 14))
    assert many["score"] < few["score"] - 10 and "about 14" in many["note"]
    unknown = skill([person(delivery=spoken(ums=None))], "fluency")
    assert "0" not in unknown["note"].split("minute")[1] and "um" not in unknown["note"]  # Never "0 filler words" when nobody counted.


def test_what_was_not_counted_earns_no_full_marks():
    unknown, none = (skill([person(delivery=spoken(165, ums=n))], "fluency") for n in (None, 0))
    assert 88 <= unknown["score"] <= 95 < none["score"] and "silent pause" not in unknown["tip"]
    facing = skill([person(camera=seen(eyes=None))], "engagement")
    assert facing["score"] == 80 and "weren't measured" in facing["note"]
    assert "voice" not in skill([person(delivery=spoken(250, 110))], "confidence")["note"]  # Only what was measured is named.


def test_the_pace_is_not_judged_when_the_browser_missed_half_the_words():
    missed = [person(delivery=spoken(40, sounded=120))]
    assert pace(missed) is None and skill(missed, "fluency")["score"] is None and "wrote down" in skill(missed, "fluency")["note"]
    assert pace([person(delivery=spoken(100, sounded=120))]) == 100


def test_too_little_speech_is_said_to_be_too_little():
    short = skill([person(delivery=spoken(12, 8))], "fluency")
    assert short["score"] is None and "12 words" in short["note"]
    assert "typed" in skill([person()], "fluency")["note"]


def moments(assured=None, melody=None, voice=None, n=6):
    extra = {k: v for k, v in (("assured", assured), ("melody", melody), ("voice", voice)) if v is not None}
    return [{"t": i * 3} | extra for i in range(n)]


STILL = {"looks": 40, "gestures": 0.3, "touching_face": 0.0, "swaying": 0.05, "slumped": 0.0}


def seen(timeline=(), contact=90, down=5, away=5, **more):
    return {"in_frame": 1, "facing_screen": 1, "timeline": list(timeline), "method": 2, "eyes": {"contact": contact, "down": down, "away": away}} | more


def test_confidence_comes_from_the_pace_the_wording_the_voice_and_the_eyes():
    sure = confidence([person(camera=seen(moments(0.9)), delivery=spoken(290, 110, 0))])
    unsure = confidence([person(camera=seen(moments(0.2), 10, 80, 10), delivery=spoken(60, 60, 6, pauses=5))])
    assert sure["score"] > 85 and [p["name"] for p in sure["parts"]] == ["Flow of speech", "Wording", "Voice", "Eye contact"]
    assert unsure["score"] < 20 and unsure["hedges"] == 6
    assert "maybe" in skill([person(camera=seen(moments(0.9)), delivery=spoken(hedges=9))], "confidence")["tip"]
    assert confidence([person()]) is None and confidence([person(camera=seen())]) is None  # Too little.


def test_a_voice_without_doubt_is_not_proof_of_confidence():
    parts = lambda **more: {p["name"]: p["score"] for p in confidence([person(camera=seen(moments(0.97)), delivery=spoken(**more))])["parts"]}
    assert parts()["Voice"] < 90  # Most ordinary voices show no doubt.
    assert "Wording" not in parts(words=50, seconds=24)  # No doubtful phrase in 50 words says nothing.
    assert 70 < parts(words=80, seconds=36)["Wording"] < 95 < parts(words=900, seconds=400)["Wording"]


def test_hedges():
    assert count_hedges("maybe it is a list i guess but i'm not really sure") == 3 and count_hedges("i am sure it is a list") == 0


def test_energy_is_how_much_the_voice_moves_and_the_face_smiles():
    def energy(melody, voice, smiles, words=150):
        looks = [m | {"face": [0.7 - smiles, smiles, 0.2, 0.1]} for m in moments(0.9, melody, voice)]
        return skill([person(camera=seen(looks, expressions=[100 - round(100 * smiles), round(100 * smiles), 0, 0, 0, 0, 0]), delivery=spoken(words))], "energy")
    flat, usual, lively = energy(1.0, LOW, 0, 90), energy(1.7, CALM, 0.08), energy(2.5, [0.1, 0.8, 0.05, 0.05], 0.3, 200)
    assert flat["score"] < 35 < 50 <= usual["score"] <= 75 < 90 < lively["score"]
    assert energy(1.7, CALM, 0.08, 90)["score"] < usual["score"] < energy(1.7, CALM, 0.08, 200)["score"]
    assert "as much as most people's" in usual["note"] and "smiled 8% of the time" in usual["note"]
    assert "less than most people's" in flat["note"] and "more than most people's" in lively["note"]
    assert skill([person(face=[CALM] * 6)], "energy")["score"] is None  # The face alone is not enough.


def test_looking_down_counts_more_than_looking_away():
    """Viewers minded eyes cast down, and hardly minded a look aside."""
    score = lambda contact, down, away: skill([person(camera=seen(contact=contact, down=down, away=away))], "engagement")["score"]
    assert score(97, 1, 2) > 93 and score(70, 0, 30) == 70 > score(70, 30, 0) + 10


def test_eye_contact_counts_every_look():
    assert eyes([person(camera=seen(contact=45, down=0, away=45))]) == {"contact": 0.5, "down": 0, "away": 0.5}
    assert "away 50%" in skill([person(camera=seen(contact=45, down=0, away=45))], "engagement")["note"]
    assert eyes([person(camera=seen(contact=5, down=0, away=5))]) is None  # A few looks say nothing.


def test_an_interview_from_before_the_readings_were_corrected():
    """The voice, eye and body readings of older interviews were often wrong, so they are not used."""
    old = seen([{"t": 3 * i, "voice": TENSE, "assured": 0.1, "eyes": "down", "face": CALM} for i in range(8)], method=None, eyes=None, body=STILL)
    answers = [person(camera=old, delivery=spoken(ums=None, sounded=None))]
    assert eyes(answers) is None and feelings(answers)["voice"] is None
    assert skill(answers, "engagement")["score"] is None and "corrected" in skill(answers, "engagement")["note"]
    assert track(answers[0])[0] | {"t": 0} == {"t": 0, "voice": None, "face": "calm", "emotions": None, "eyes": None, "assured": None}
    assert "corrected" in skill(answers, "energy")["note"]
    assert skill(answers, "body")["score"] is None and "corrected" in skill(answers, "body")["note"]
    assert soft_skills([person(camera=seen(method=None, eyes=None, body=STILL))])["dated"]


def test_body_language():
    body = lambda **more: skill([person(camera=seen(body=STILL | more))], "body")
    assert body()["score"] > 90 and body(touching_face=0.5)["score"] < 75 and "face" in body(touching_face=0.5)["tip"]
    assert "never in view" in body(gestures=None)["note"] and body(gestures=None)["score"] < 80 and "hands" in body(gestures=None)["tip"]
    assert "camera" in body(slumped=0.6)["tip"]
    assert body(looks=4)["score"] is None and skill([person()], "body")["score"] is None


def test_only_a_clear_change_since_last_time_is_shown():
    restless = STILL | {"touching_face": 0.6, "swaying": 0.6}
    before = soft_skills([person(delivery=spoken(160, 160, pauses=13), camera=seen(body=restless))])
    now = soft_skills([person(delivery=spoken(160, 64), camera=seen(contact=85, body=STILL))])
    found = changes(now, before)
    assert found["fluency"] > 30 and found["body"] > 30 and "engagement" not in found and "structure" not in found
    # What was measured in another way can't be compared.
    assert changes(now, soft_skills([person(delivery=spoken(160, 160, pauses=13), camera=seen(moments(voice=CALM), method=None, body=restless))])).keys() == {"fluency"}
    assert changes(now, soft_skills([person(delivery=spoken(60, 60, pauses=5), camera=seen())])) == {}  # Too few words to compare with.


def test_expressions_and_words_are_added_up():
    faces = [person(camera=seen(expressions=[10, 10, 0, 0, 0, 0, 0])), person(camera=seen(expressions=[0, 20, 0, 0, 0, 0, 0]))]
    assert expressions(faces)["happy"] == 0.75 and expressions([person()]) is None
    told = [person(evaluation={"words": words.read(t)}) for t in (
        "i was really proud of how the project turned out and we won the hackathon", "it kept crashing and i was so frustrated and angry")]
    found = wording(told)
    assert found["sentiment"]["positive"] > 0 and found["sentiment"]["negative"] > 0 and wording([person()]) is None


@pytest.mark.parametrize("said,emotion,sentiment", [
    ("i was very nervous before the presentation", "nervous", "negative"),
    ("i am really proud of what we built together", "proud", "positive"),
    ("unfortunately the project failed and i was sad about it", "disappointed", "negative"),
    ("the app has three tables and runs on a small server", "neutral", "neutral")])
def test_the_mood_of_words(said, emotion, sentiment):
    found = words.read(said)
    assert max(found["emotions"], key=found["emotions"].get) == emotion and found["parts"] == [sentiment]
    assert words.read("too short") is None


INDEX = "An index lets the database find rows without scanning the whole table. Every write must also update the index, so writes get slower."


@pytest.mark.parametrize("text,ok", [
    ("How did you find out that the search was slow?", True),
    ("Great answer! How did you do that?", False),  # Never judges.
    ("Why did you use it? What went wrong?", False),  # One question at a time.
    ("Tell me more about the index.", False),
    ("Does every write also have to update the index, so writes get slower?", False),  # Gives the answer away.
    ("", False), (None, False)])
def test_what_the_language_model_may_say(text, ok):
    assert bool(talk.allowed(text, INDEX, "the search was slow so i added an index")) == ok


def test_follow_ups_use_their_own_words_when_the_language_model_is_there(monkeypatch):
    short = {"contradicts": False, "score": 90}
    ask = lambda evaluation=short, asked=frozenset(): follow_up("technical", "What is a list?", "", "it is a list", evaluation, asked)
    monkeypatch.setattr(talk, "_ask", lambda *_, **__: "What would you keep in a list?")
    assert ask() == "What would you keep in a list?"
    assert "Q" not in ask(short | {"contradicts": True}) and "keep in a list" not in ask(short | {"contradicts": True})
    full = {"story": {"situation": True, "action": True, "result": True}}
    assert follow_up("experience", "Tell me about it.", "", "last year i built it and it won", full, set())
    monkeypatch.setattr(talk, "_ask", lambda *_, **__: None)
    assert "detail" in ask() and follow_up("experience", "Tell me about it.", "", "last year i built it and it won", full, set()) == ""


def test_follow_ups_come_only_when_needed():
    knows = {"contradicts": False, "score": 90}
    long = "it reads rows " * 10
    assert follow_up("technical", "Q?", "", long, knows, set()) == ""
    assert "detail" in follow_up("technical", "Q?", "", "it is a list", knows, set())
    assert "sure" in follow_up("technical", "Q?", "", long, knows | {"contradicts": True}, set())
    assert "own part" in follow_up("experience", "Q?", "", long, {"story": story("we did a thing")}, set())
    first = follow_up("technical", "Q?", "", "it is a list", knows, set())
    second = follow_up("technical", "Q?", "", "it is a list", knows, {first})
    assert second and second != first and follow_up("technical", "Q?", "", "it is a list", knows, {first, second}) == ""


@pytest.mark.parametrize("kind, question, part", [
    ("technical", "What is the difference between let, const and var?", "when you'd choose one over the other"),
    ("technical", "What is a REST API?", "everyday words, and what people use it for"),
    ("technical", "What is Terraform state, and why does it matter?", "two parts"),
    ("technical", "A SQL query has become slow. How would you find out why and fix it?", "how you'd go about it"),
    ("technical", "Your website has to store pictures. Which AWS service would you use, and why?", "choose first"),
    ("technical", "Two goroutines update the same map, and the program crashes. Why, and how would you fix it?", "what causes it"),
    ("motivation", "What are your strengths?", "no right or wrong"),
    ("experience", "Your resume says: \"Built it.\" What was your own part in that?", "your own resume"),
    ("technical", "How does garbage collection work in Java?", "step by step"),
    ("behavioural", "Tell me about a time you failed.", "one real example"),
    ("introduction", "Tell me about yourself.", "picture of you"),
])
def test_explaining_a_question_says_what_sort_of_answer_is_wanted(kind, question, part):
    assert part in interviewer.explain(kind, question)


def test_nobody_is_pressed_after_saying_they_do_not_know():
    weak = {"contradicts": False, "score": 0}
    for said in ("i'm not sure about that", "I don’t really know", "um i have never used it"):
        assert follow_up("technical", "What is Flask?", "Flask is a web framework.", said, weak, set()) == ""
        assert follow_up("behavioural", "Tell me about a time.", "", said, {"story": story(said)}, set()) == ""
    assert follow_up("technical", "What is Flask?", "Flask is a web framework.", "it is for websites", weak, set())


def test_a_follow_up_asks_for_the_part_that_is_missing():
    wanted = "example = One time; result = What came of it"
    ask = lambda said, asked=frozenset(): follow_up("motivation", "What are your strengths?", wanted, said, evaluate("motivation", "", wanted, [said]), asked)
    assert ask("i am hard working and honest") == "Can you give me an example of that?"
    assert "What came of that?" == ask("i explain things well, in our lab i used to help the first years with their work")
    assert ask("last year i ran our college fest and we finished under budget") == ""
    assert ask("i am hard working and honest", {"Can you give me an example of that?"}) == "When did that last happen?"


def test_a_follow_up_that_only_repeats_the_answer_is_tried_once_more(monkeypatch):
    replies = iter(["Did you write the endpoints?", "Why did you choose Flask for the endpoints?", "Is it fast?", "Was it hard?"])
    monkeypatch.setattr(talk, "_ask", lambda *a, **k: next(replies))
    assert talk.follow_up("Tell me about it.", "i wrote the endpoints in flask", "deeper") == "Why did you choose Flask for the endpoints?"
    assert talk.follow_up("Tell me about it.", "i wrote the endpoints in flask", "deeper") == ""


@pytest.mark.parametrize("reply, kept", [
    ("How did you get it done in one week?", True), ("How did you cut `two` features?", True),
    ("How did you cut them in half a week?", False), ("How did the candidate decide?", False),
    ("What problem did they mention?", False), ("Can you tell me about a deadline?", False), ("Could you tell me about a deadline you had?", False),
])
def test_what_the_language_model_may_say(monkeypatch, reply, kept):
    monkeypatch.setattr(talk, "_ask", lambda *_, **__: reply)
    said = talk.follow_up("Tell me about a deadline.", "we had one week so i cut two features", "deeper")
    assert said == (reply.replace("`", "") if kept else "")


def test_the_face_note_names_the_question_where_the_expression_changed():
    neutral, sad = [0.9, 0.1, 0, 0, 0, 0, 0], [0.3, 0, 0, 0.7, 0, 0, 0]
    seen = lambda id, *faces, parent=None: SimpleNamespace(id=id, parent=parent, camera={"timeline": [{"t": 3 * i, "emotions": f} for i, f in enumerate(faces)]})
    second = seen(2, sad)
    answers = [seen(1, neutral, neutral, neutral), second, seen(3, sad, parent=second), seen(4, neutral, neutral)]
    assert face_note(answers) == {"main": "neutral", "change": {"answer_id": 2, "emotion": "sad", "here": 0.7, "elsewhere": 0.0}}
    assert face_note([seen(1, neutral, neutral), seen(2, neutral, neutral)])["change"] is None
    assert face_note([seen(1, neutral, neutral), seen(2, sad)])["change"] is None  # One glance only.
    assert face_note([SimpleNamespace(id=1, parent=None, camera=None)]) is None


def test_a_reply_that_breaks_off_is_no_reply(monkeypatch):
    from http.client import IncompleteRead

    def cut(*_args, **_kwargs):
        raise IncompleteRead(b"")
    monkeypatch.setitem(talk._state, "ready", True)
    monkeypatch.setattr(talk.urllib.request, "urlopen", cut)
    assert talk._ask("hello") is None


def test_the_database_is_the_same_one_from_any_folder():
    import os
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"} | {"PYTHONPATH": str(root)}
    where = {subprocess.run([sys.executable, "-c", "from backend.app.config import DATABASE_URL as d; print(d)"], cwd=folder, env=env,
                            capture_output=True, text=True, encoding="utf-8").stdout.strip() for folder in (root, root / "docs")}
    assert len(where) == 1 and next(iter(where)).endswith("/interview_practice.db") and "./" not in next(iter(where))
