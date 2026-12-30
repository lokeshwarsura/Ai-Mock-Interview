from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app.database import SessionLocal, engine
from backend.app.main import app
from backend.app.models import Answer, AuthToken, Interview, ResumeProfile, User, utcnow
from backend.app.questions import people_bank, skill_bank
from backend.app.routers import interviews as interview_routes

from conftest import RESUME

STORY = "Last year at my college I built the API myself with Flask, and as a result checkout was twice as fast."
CALM, TENSE, UPBEAT = [0.8, 0.1, 0.05, 0.05], [0.1, 0.05, 0.8, 0.05], [0.1, 0.8, 0.05, 0.05]


def begin(client, **body):
    reply = client.post("/api/interviews", json=body)
    assert reply.status_code == 201, reply.text
    return client.get(f"/api/interviews/{reply.json()['id']}").json()


def send(client, interview, item, transcript, **more):
    reply = client.post(f"/api/interviews/{interview['id']}/answers/{item['id']}", json={"transcript": transcript} | more)
    assert reply.status_code == 200, reply.text
    return reply.json()


def good(item):
    if item["kind"] != "technical":
        return STORY
    return next(q.reference for q in skill_bank()[item["category"]] if q.text == item["question"])


def ask(monkeypatch, *texts):
    """Makes the next interviews ask exactly these skill questions."""
    questions = {q.text: q for found in skill_bank().values() for q in found}
    monkeypatch.setattr(interview_routes, "plan", lambda *_, **__: [questions[text] for text in texts])


def complete(client, interview, say=good, **more):
    """Answers whatever comes next until nothing is left, then opens the report."""
    answers, asked = interview["answers"], []
    while item := next((a for a in answers if not a["submitted"]), None):
        asked.append(item)
        answers = send(client, interview, item, say(item), **more)["answers"]
    assert client.post(f"/api/interviews/{interview['id']}/finish").status_code == 204
    return client.get(f"/api/interviews/{interview['id']}/report").json(), asked


def test_steps_must_be_done_in_order(client):
    assert client.get("/api/resumes/latest").json() is None
    assert client.put("/api/resumes/skills", json={"skills": ["Python"]}).status_code == 409
    assert client.post("/api/interviews", json={}).status_code == 409
    resume = client.post("/api/resumes/text", json={"text": RESUME}).json()
    assert resume["confirmed"] is False
    assert client.post("/api/interviews", json={}).status_code == 409
    assert client.put("/api/resumes/skills", json={"skills": ["Python"]}).json()["confirmed"] is True
    assert client.post("/api/interviews", json={}).status_code == 201


def test_a_new_resume_has_to_be_checked_again(ready):
    ready.post("/api/resumes", files={"file": ("new.txt", RESUME.encode())})
    assert ready.get("/api/resumes/latest").json()["confirmed"] is False
    assert ready.post("/api/interviews", json={}).status_code == 409


def test_the_person_has_the_last_word_on_their_skills(client):
    client.post("/api/resumes/text", json={"text": RESUME})
    reply = client.put("/api/resumes/skills", json={"skills": ["Python", "Linux", "Cobol"]}).json()
    found = {s["name"]: s for g in reply["groups"] for s in g["skills"] if s["found"]}
    assert set(found) == {"Python", "Linux"}
    assert found["Python"]["evidence"] == "Built a library API in Python with Flask." and not found["Python"]["added"]
    assert found["Linux"]["added"] and found["Linux"]["evidence"] is None
    assert client.put("/api/resumes/skills", json={"skills": ["Cobol"]}).status_code == 422


def test_the_person_has_the_last_word_on_the_lines_about_their_work(client):
    resume = client.post("/api/resumes/text", json={"text": RESUME + "- Organised the tech fest for 500 students\n"}).json()
    built, organised = resume["work"]
    assert built == "Built a library API in Python with Flask." and organised == "Organised the tech fest for 500 students."
    choose = lambda **body: client.put("/api/resumes/skills", json={"skills": ["Python", "Flask"]} | body).json()["work"]
    assert choose() == [built, organised] and choose(work=[organised, "I invented the internet."]) == [organised]
    assert "tech fest" in begin(client)["answers"][1]["question"]
    assert choose(work=[]) == [] and "Your resume lists" in begin(client)["answers"][1]["question"]


def test_an_hr_interview_from_start_to_report(ready):
    interview = begin(ready, length="hr")
    assert interview["title"] == "HR questions" and [a["kind"] for a in interview["answers"]].count("motivation") == 3
    item = interview["answers"][1]
    url = f"/api/interviews/{interview['id']}/answers/{item['id']}/help"
    own = next(q for q in people_bank()["motivation"] if q.text == item["question"])
    assert ready.post(url, json={"want": "hint"}).json()["text"] == own.hint and "honest" in ready.post(url, json={"want": "explain"}).json()["text"]
    report, asked = complete(ready, interview, say=lambda item: "i am a good person" if item["kind"] == "motivation" and not item["follow_up"] else STORY)
    assert sum(a["follow_up"] for a in asked) == 3 and all(a["kind"] == "motivation" for a in asked if a["follow_up"])
    assert report["knowledge"] is None and report["skills"] == [] and 50 <= report["content"] <= 100 and report["overall"] == report["content"]
    answer = report["answers"][1]
    assert answer["score"] is None and {p["cover"] for p in answer["points"]} <= {"covered", "missed"} and answer["story"] is None and answer["words"] is not None
    again = begin(ready, length="hr")
    assert not {a["question"] for a in again["answers"]} & {a["question"] for a in interview["answers"]}
    assert ready.get("/api/interviews").json()[1]["overall"] == report["overall"]


def test_bad_resumes_are_refused(client):
    send_file = lambda name, content: client.post("/api/resumes", files={"file": (name, content)}).status_code
    assert send_file("cv.docx", b"x") == 422
    assert send_file("cv.txt", b"x" * (5 * 1024 * 1024 + 1)) == 413
    assert client.post("/api/resumes/text", json={"text": "hi"}).status_code == 422
    reply = client.post("/api/resumes/text", json={"text": "I enjoy gardening very much, every weekend."})
    assert reply.status_code == 201 and not any(s["found"] for g in reply.json()["groups"] for s in g["skills"])


@pytest.mark.parametrize("length,kinds", [
    ("short", ["introduction", "experience"] + ["technical"] * 3),
    ("full", ["introduction", "experience", "experience"] + ["technical"] * 5 + ["behavioural"])])
def test_interview_starts_with_their_work_and_uses_only_their_skills(ready, length, kinds):
    interview = begin(ready, length=length)
    assert [a["kind"] for a in interview["answers"]] == kinds
    assert "Built a library API in Python with Flask" in interview["answers"][1]["question"]
    assert {a["category"] for a in interview["answers"] if a["kind"] == "technical"} <= {"Python", "Flask", "Docker", "SQL"}


def test_practising_one_skill(ready):
    interview = begin(ready, skill="Docker")
    assert [a["category"] for a in interview["answers"]] == ["Docker"] * 3 and interview["title"] == "Docker"
    assert ready.post("/api/interviews", json={"skill": "Cobol"}).status_code == 404


def test_good_answers_get_a_full_report(ready):
    timeline = [{"t": t, "voice": CALM, "face": UPBEAT, "assured": 0.7, "melody": 2.2, "eyes": "contact"} for t in range(0, 12, 3)]
    body = {"looks": 20, "gestures": 0.3, "touching_face": 0, "swaying": 0, "slumped": 0}
    report, _ = complete(ready, begin(ready), spoken_text=STORY, seconds=9, pauses=0, longest_pause=0, sounded=22, ums=0, in_frame=1, method=2,
                         facing_screen=0.9, timeline=timeline, expressions=[4, 6, 0, 0, 0, 0, 0], body=body, eyes={"contact": 30, "down": 0, "away": 0})
    assert report["knowledge"] > 85 and report["soft"] > 70
    assert report["overall"] == round(0.7 * report["knowledge"] + 0.3 * report["soft"], 0) or abs(
        report["overall"] - (0.7 * report["knowledge"] + 0.3 * report["soft"])) <= 1
    assert report["feelings"] == {"voice": {"calm": 1, "upbeat": 0, "tense": 0, "low": 0, "unsure": 0},
                                  "face": {"calm": 0, "upbeat": 1, "tense": 0, "low": 0, "unsure": 0}}
    assert report["answers"][0]["track"][0] == {"t": 0, "voice": "calm", "face": "upbeat", "assured": "sure", "emotions": None, "eyes": "contact"}
    assert report["confidence"]["score"] > 80 and len(report["confidence"]["parts"]) == 4
    assert report["expressions"]["happy"] == 0.6 and report["eyes"]["contact"] == 1 and report["pace"]
    assert report["answers"][0]["words"] and report["answers"][2]["words"] is None  # Only answers about themselves.
    assert all(s["score"] is not None for s in report["soft_skills"]["skills"])
    assert len(report["soft_skills"]["strengths"]) == 2
    skills = {s["name"]: s for g in ready.get("/api/resumes/latest").json()["groups"] for s in g["skills"]}
    assert all(skills[s["name"]]["score"] == s["score"] for s in report["skills"])
    listed = ready.get("/api/interviews").json()[0]
    assert (listed["overall"], listed["knowledge"], listed["soft"]) == (report["overall"], report["knowledge"], report["soft"])


def test_typed_answers_leave_out_what_was_not_measured(ready):
    report, _ = complete(ready, begin(ready))
    soft = {s["key"]: s["score"] for s in report["soft_skills"]["skills"]}
    assert soft == {"confidence": None, "composure": None, "energy": None, "fluency": None, "engagement": None, "body": None, "structure": 100}
    assert (report["confidence"], report["expressions"], report["eyes"], report["pace"]) == (None,) * 4 and report["words"]
    assert report["feelings"] == {"voice": None, "face": None}
    assert report["soft"] is None and report["overall"] == report["knowledge"]
    assert all(a["delivery"] is None and a["track"] == [] for a in report["answers"])


def test_skipping_everything_scores_zero_and_invents_nothing(ready):
    report, asked = complete(ready, begin(ready), say=lambda item: "  ")
    assert len(asked) == 5 and (report["overall"], report["knowledge"], report["soft"]) == (0, 0, None)


def test_leaving_early_scores_only_what_was_reached(ready):
    interview = begin(ready, skill="Python")
    send(ready, interview, interview["answers"][0], good(interview["answers"][0]))
    ready.post(f"/api/interviews/{interview['id']}/finish")
    report = ready.get(f"/api/interviews/{interview['id']}/report").json()
    assert report["knowledge"] > 85 and [a["reached"] for a in report["answers"]] == [True, False, False]


def test_key_points_stay_hidden_until_the_end(ready):
    interview = begin(ready, skill="Python")
    keys = {"id", "question", "category", "kind", "follow_up", "submitted"}
    assert set(interview["answers"][0]) == keys
    result = send(ready, interview, interview["answers"][0], "It is a language")
    assert set(result) == {"answers"} and all(set(a) == keys for a in result["answers"])
    assert ready.get(f"/api/interviews/{interview['id']}/report").status_code == 409


def test_follow_up_comes_next_is_capped_and_counts_with_the_answer(ready, monkeypatch):
    ask(monkeypatch, "What is Python, and what kinds of work is it well suited to?", "How do generators work in Python, and what problem do they solve?",
        "What is Docker, and what problem does it solve?")
    report, asked = complete(ready, begin(ready, skill="Python"),
                             say=lambda item: "it is a language" if not item["follow_up"] else "people use it for data analysis")
    assert [a["follow_up"] for a in asked] == [False, True, False, True, False]
    assert len(report["answers"]) == 3
    first = report["answers"][0]
    assert first["follow_up"]["transcript"] == "people use it for data analysis"
    assert first["transcript"] == "it is a language" and any(p["cover"] != "missed" for p in first["points"])


def test_a_corrected_mistake_is_forgiven(ready, monkeypatch):
    ask(monkeypatch, "What is Python, and what kinds of work is it well suited to?",
        "What is the difference between a list and a tuple in Python, and when would you use each?")
    interview = begin(ready, skill="Python")
    items = interview["answers"]
    items = send(ready, interview, items[0], good(items[0]))["answers"]
    wrong = "Tuples can be changed after you make them but lists can never be changed at all"
    items = send(ready, interview, items[1], wrong)["answers"]
    assert items[2]["follow_up"]
    send(ready, interview, items[2], "Sorry, lists can be changed and tuples can't, so tuples suit fixed records and dictionary keys")
    ready.post(f"/api/interviews/{interview['id']}/finish")
    answer = ready.get(f"/api/interviews/{interview['id']}/report").json()["answers"][1]
    assert answer["contradicts"] is False and answer["score"] > 40


def test_resubmitting_keeps_the_first_answer(ready):
    interview = begin(ready)
    send(ready, interview, interview["answers"][0], "first")
    send(ready, interview, interview["answers"][0], "second")
    ready.post(f"/api/interviews/{interview['id']}/finish")
    assert ready.get(f"/api/interviews/{interview['id']}/report").json()["answers"][0]["transcript"] == "first"


def test_finished_interviews_are_closed(ready):
    interview = begin(ready)
    ready.post(f"/api/interviews/{interview['id']}/finish")
    url = f"/api/interviews/{interview['id']}/answers/{interview['answers'][0]['id']}"
    assert ready.post(url, json={"transcript": "late"}).status_code == 409


@pytest.mark.parametrize("body", [
    {"timeline": [{"t": 0, "voice": [1, 0]}]}, {"timeline": [{"t": 0, "face": [2, 0, 0, 0]}]}, {"facing_screen": 1.5}, {"expressions": [1, 2]}, {"body": {"looks": 3}},
    {"timeline": [{"t": 0, "eyes": "up"}]}, {"timeline": [{"t": 0, "melody": -1}]}, {"eyes": {"contact": 5}}, {"ums": -1}, {"method": 0},
    {"timeline": [{"t": 0, "voice": CALM}] * 201}, {"transcript": "x" * 12001}])
def test_impossible_measurements_are_refused(ready, body):
    interview = begin(ready)
    url = f"/api/interviews/{interview['id']}/answers/{interview['answers'][0]['id']}"
    assert ready.post(url, json=body).status_code == 422


def test_users_cannot_touch_each_others_interviews(ready, make_user):
    interview = begin(ready)
    other = make_user("other@example.com")
    url = f"/api/interviews/{interview['id']}"
    replies = [other.get(url), other.get(f"{url}/report"), other.post(f"{url}/finish"), other.delete(url),
               other.post(f"{url}/answers/{interview['answers'][0]['id']}", json={})]
    assert [r.status_code for r in replies] == [404] * 5
    assert other.get("/api/interviews").json() == [] and other.get("/api/resumes/latest").json() is None


def test_daily_limit(ready, monkeypatch):
    monkeypatch.setattr(interview_routes, "DAILY_INTERVIEW_LIMIT", 1)
    begin(ready)
    assert ready.post("/api/interviews", json={}).status_code == 429


def test_bad_choices_are_rejected(ready):
    assert ready.post("/api/interviews", json={"length": "endless"}).status_code == 422


def test_deleting(ready):
    interview = begin(ready)
    assert ready.delete(f"/api/interviews/{interview['id']}").status_code == 204
    assert ready.get("/api/interviews").json() == []
    assert ready.delete("/api/resumes/latest").status_code == 204
    assert ready.get("/api/resumes/latest").json() is None


def test_deleting_an_account_removes_everything(ready):
    complete(ready, begin(ready, skill="Python"))
    assert ready.post("/api/auth/delete-account", json={"password": "wrong"}).status_code == 403
    assert ready.post("/api/auth/delete-account", json={"password": "long-enough"}).status_code == 204
    with SessionLocal() as db:
        assert [db.query(m).count() for m in (User, AuthToken, ResumeProfile, Interview, Answer)] == [0] * 5


def test_data_from_earlier_versions_still_opens(client):
    old = {"accuracy": {"score": 4, "reason": "r", "quote": ""}, "better_answer": "b", "next_step": "n"}
    with SessionLocal() as db:
        db.add(ResumeProfile(user_id=1, filename="old.pdf", skills=[{"name": "Python", "used": True, "evidence": "Built a site in Python."}, "Docker"]))
        interview = Interview(user_id=1, role="Backend developer", level="Mid-level", finished_at=utcnow())
        interview.answers = [
            Answer(position=0, question_key="intro", question="Q", category="Introduction", kind="introduction",
                   reference_answer="", transcript="hello", submitted_at=utcnow(), camera={"in_frame": 1, "facing_screen": 1}),
            Answer(position=1, question_key="t1", question="Q", category="Back-end", kind="technical", reference_answer="r",
                   transcript="text", submitted_at=utcnow(), evaluation=old),
            Answer(position=2, question_key="closing", question="Q", category="Closing", kind="closing", reference_answer="")]
        db.add(interview)
        db.commit()
    resume = client.get("/api/resumes/latest").json()
    assert resume["confirmed"] is False and resume["work"] == ["Built a site in Python."]
    assert client.put("/api/resumes/skills", json={"skills": ["Python"]}).json()["work"] == ["Built a site in Python."]
    listed = client.get("/api/interviews").json()[0]
    report = client.get(f"/api/interviews/{listed['id']}/report")
    assert report.status_code == 200 and report.json()["knowledge"] is None


@pytest.mark.parametrize("path", ["/api/interviews", "/api/interviews/1", "/api/resumes/latest", "/api/auth/me"])
def test_login_is_required(path):
    assert TestClient(app).get(path).status_code == 401


def test_login_logout_and_expiry(client):
    anonymous = TestClient(app)
    login = {"email": " ASHA@example.com ", "password": "long-enough"}
    token = anonymous.post("/api/auth/login", json=login).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert anonymous.get("/api/auth/me", headers=headers).json()["name"] == "Asha"
    assert anonymous.post("/api/auth/logout", headers=headers).status_code == 204
    assert anonymous.get("/api/auth/me", headers=headers).status_code == 401
    with SessionLocal() as db:
        db.query(AuthToken).update({"expires_at": utcnow() - timedelta(seconds=1)})
        db.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_repeated_wrong_passwords_are_blocked(client):
    anonymous = TestClient(app)
    bad = {"email": "asha@example.com", "password": "wrong-password"}
    codes = [anonymous.post("/api/auth/login", json=bad).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


def test_registration_errors_are_readable_and_never_echo_the_password(client):
    body = {"email": "asha@example.com", "name": "A", "password": "long-enough"}
    assert client.post("/api/auth/register", json=body).status_code == 409
    reply = client.post("/api/auth/register", json=body | {"email": "new@example.com", "password": "hunter2"})
    assert reply.json() == {"detail": "Use at least 8 characters for your password."}


def test_auth_gives_its_connection_back_before_the_route_runs(client):
    """Holding one while waiting for a thread froze the site at about 30 people."""
    from fastapi.security import HTTPAuthorizationCredentials
    from backend.app.security import current_token, current_user
    raw = client.headers["Authorization"].removeprefix("Bearer ")
    token = current_token(HTTPAuthorizationCredentials(scheme="Bearer", credentials=raw))
    user = current_user(token)
    assert engine.pool.checkedout() == 0 and user.name == "Asha"


def test_login_holds_no_connection_while_checking_the_password(client, monkeypatch):
    from backend.app.routers import auth
    held, check = [], auth.verify_password
    monkeypatch.setattr(auth, "verify_password",
                        lambda *a: held.append(engine.pool.checkedout()) or check(*a))
    body = {"email": "asha@example.com", "password": "long-enough"}
    assert client.post("/api/auth/login", json=body).status_code == 200
    assert client.post("/api/auth/delete-account", json=body).status_code == 204
    assert held == [0, 0]
    assert client.get("/api/auth/me").status_code == 401


def test_no_connection_is_held_while_an_answer_is_scored(ready, monkeypatch):
    # There are 15 connections. Holding one for each answer that was being scored kept everyone else waiting for seconds.
    held = []
    for name in ("_score", "follow_up"):
        real = getattr(interview_routes, name)
        monkeypatch.setattr(interview_routes, name, lambda *a, real=real: (real(*a), held.append(engine.pool.checkedout()))[0])
    interview = begin(ready, length="short")
    for item in interview["answers"][:3]:
        answers = send(ready, interview, item, "It was fine, we all did it together at college.")["answers"]
    assert ready.post(f"/api/interviews/{interview['id']}/answers/{item['id']}/more", json={"transcript": "And I tested it."}).status_code == 204
    assert len(held) >= 5 and set(held) == {0}
    asked = [a["follow_up"] for a in answers]
    assert asked[:4] == [False, False, True, False]  # A follow-up still comes right after its question.


def test_logging_out_ends_only_that_session(client):
    body = {"email": "asha@example.com", "password": "long-enough"}
    other = client.post("/api/auth/login", json=body).json()["token"]
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {other}"}).status_code == 200


def test_help_comes_without_giving_the_answer(ready, make_user):
    interview = begin(ready)
    item = interview["answers"][2]
    url = f"/api/interviews/{interview['id']}/answers/{item['id']}/help"
    assert ready.post(url, json={"want": "explain"}).json()["text"]
    question = next(q for q in skill_bank()[item["category"]] if q.text == item["question"])
    assert ready.post(url, json={"want": "hint"}).json()["text"] == question.hint
    assert ready.post(url, json={"want": "answer"}).status_code == 422
    assert make_user("other@example.com").post(url, json={"want": "hint"}).status_code == 404
    ready.post(url.removesuffix("/help"), json={"transcript": "done"})
    assert ready.post(url, json={"want": "hint"}).status_code == 404


def test_an_answer_that_was_cut_off_can_be_finished(ready):
    interview = begin(ready)
    first, second = interview["answers"][:2]
    url = f"/api/interviews/{interview['id']}/answers/"
    talk = lambda text: {"transcript": text, "spoken_text": text, "seconds": 6, "pauses": 1, "longest_pause": 2, "facing_screen": 1, "in_frame": 1,
                         "sounded": 11, "ums": 2, "eyes": {"contact": 18, "down": 2, "away": 0}, "method": 2,
                         "timeline": [{"t": 0, "voice": CALM}, {"t": 3, "voice": CALM}], "expressions": [5, 0, 0, 0, 0, 0, 0]}
    assert ready.post(url + f"{first['id']}/more", json=talk("too early")).status_code == 409
    ready.post(url + str(first["id"]), json=talk("i am a student and um last year i worked on"))
    assert ready.post(url + f"{first['id']}/more", json=talk("a library site that i built myself")).status_code == 204
    assert ready.post(url + f"{second['id']}/more", json=talk("not yet")).status_code == 409
    ready.post(f"/api/interviews/{interview['id']}/finish")
    answer = ready.get(f"/api/interviews/{interview['id']}/report").json()["answers"][0]
    assert answer["transcript"].endswith("worked on a library site that i built myself")
    assert answer["delivery"] | {"words_per_minute": 0} == {"seconds": 12, "words": 18, "words_per_minute": 0, "pauses": 2, "longest_pause": 2,
                                                             "fillers": {"um": 1}, "hedges": 0, "sounded": 22, "ums": 4}
    assert [m["t"] for m in answer["track"]] == [0, 3, 6, 9] and answer["came_across"]["expression"] == "neutral"
    assert answer["came_across"]["contact"] == 0.9
    assert ready.post(url + f"{first['id']}/more", json=talk("too late")).status_code == 409


def test_the_report_compares_with_the_interview_before(ready):
    slow, quick = ({"spoken_text": f"{STORY} {STORY}", "seconds": seconds, "pauses": 0, "longest_pause": 0, "method": 2} for seconds in (48, 18))
    assert complete(ready, begin(ready), **slow)[0]["changes"] == {}
    assert complete(ready, begin(ready), **quick)[0]["changes"]["fluency"] > 30
    assert complete(ready, begin(ready), **quick)[0]["changes"] == {}  # Nothing changed.


def test_a_typed_answer_keeps_the_emotions_of_the_face(ready):
    interview = begin(ready)
    happy = [0, 1, 0, 0, 0, 0, 0]
    moments = [{"t": t, "face": UPBEAT, "emotions": happy} for t in range(0, 12, 3)]
    send(ready, interview, interview["answers"][0], "typed", timeline=moments, expressions=[0, 12, 0, 0, 0, 0, 0])
    url = f"/api/interviews/{interview['id']}"
    ready.post(url + "/finish")
    report = ready.get(url + "/report").json()
    assert report["answers"][0]["track"][0]["emotions"] == happy and report["face"]["main"] == "happy" and report["eyes"] is None
    other = begin(ready)
    bad = ready.post(f"/api/interviews/{other['id']}/answers/{other['answers'][0]['id']}", json={"timeline": [{"t": 0, "emotions": [1, 0]}]})
    assert bad.status_code == 422


def test_the_third_camera_stop_suspends_the_interview(ready, make_user):
    interview = begin(ready)
    url = f"/api/interviews/{interview['id']}"
    assert (interview["camera_stops"], interview["camera_stops_allowed"]) == (0, 3)
    send(ready, interview, interview["answers"][0], STORY)
    stop = lambda number, who=ready: who.post(url + "/camera-stopped", json={"number": number}).status_code
    assert [stop(1), stop(1)] == [204, 204]  # A repeated request counts once.
    assert ready.get(url).json()["camera_stops"] == 1 and not ready.get(url).json()["finished"]
    assert stop(2) == 204 and not ready.get(url).json()["finished"]
    assert make_user("other@example.com").post(url + "/camera-stopped", json={"number": 3}).status_code == 404
    assert stop(3) == 204 and ready.get(url).json()["finished"]
    assert [stop(4), stop(0)] == [422, 422]
    report = ready.get(url + "/report").json()
    assert report["suspended"] and [a["reached"] for a in report["answers"]][:2] == [True, False]
    later = ready.post(f"{url}/answers/{interview['answers'][1]['id']}", json={"transcript": "more"})
    assert later.status_code == 409
    assert ready.get("/api/interviews").json()[0]["suspended"]
    assert ready.delete(url).status_code == 204


def test_a_lost_camera_message_is_made_up_for(ready):
    interview = begin(ready)
    url = f"/api/interviews/{interview['id']}"
    ready.post(url + "/camera-stopped", json={"number": 2})
    assert ready.get(url).json()["camera_stops"] == 2
    ready.post(url + "/finish")
    assert ready.post(url + "/camera-stopped", json={"number": 3}).status_code == 204  # Too late to change it.
    assert not ready.get(url + "/report").json()["suspended"]


def test_help_with_a_follow_up_is_about_the_answer_they_gave(ready):
    interview = begin(ready)
    ready_url = f"/api/interviews/{interview['id']}/answers/"
    send(ready, interview, interview["answers"][0], "I am a student")
    after = send(ready, interview, interview["answers"][1], "We made a site together at college")
    reply = next(a for a in after["answers"] if a["follow_up"])
    said = [ready.post(f"{ready_url}{reply['id']}/help", json={"want": want}).json()["text"] for want in ("hint", "explain")]
    assert said[0] != said[1] and all("just gave" in s for s in said)


def test_an_answer_saved_just_before_the_server_stopped_is_scored_at_the_end(ready, monkeypatch):
    interview = begin(ready)
    item = next(a for a in interview["answers"] if a["kind"] == "technical")

    def stopped(*_):
        raise KeyboardInterrupt
    with monkeypatch.context() as patch:
        patch.setattr(interview_routes.feedback, "evaluate", stopped)
        with pytest.raises(BaseException):
            send(ready, interview, item, good(item))
    ready.post(f"/api/interviews/{interview['id']}/finish")
    report = ready.get(f"/api/interviews/{interview['id']}/report").json()
    assert next(a for a in report["answers"] if a["id"] == item["id"])["score"] >= 60
