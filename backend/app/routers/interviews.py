from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .. import feedback, interviewer, words
from ..config import DAILY_INTERVIEW_LIMIT, MAX_ANSWER_CHARS
from ..database import get_db
from ..delivery import combine, combine_camera, measure
from ..interviewer import follow_up
from ..models import CAMERA_STOPS_ALLOWED, Answer, CameraStop, Interview, User, utcnow
from ..questions import LENGTHS, plan, skill_bank, written_hint
from ..security import current_user
from .resumes import latest_resume, skill_scores

router = APIRouter(prefix="/interviews", tags=["interviews"])
MAX_FOLLOW_UPS = {"short": 2, "full": 3, "hr": 3, "skill": 2}
REMEMBERED = 400  # Earlier questions that a new interview steers clear of.

Share = Annotated[float, Field(ge=0, le=1)]
Reading = Annotated[list[Share], Field(min_length=4, max_length=4)]  # calm, upbeat, tense, low

Faces = Annotated[list[Share], Field(min_length=7, max_length=7)]  # the order of feedback.EXPRESSIONS


class StartRequest(BaseModel):
    length: Literal[*LENGTHS] = "short"
    skill: str | None = Field(default=None, max_length=40)


class Moment(BaseModel):
    t: float = Field(ge=0, le=3600)
    voice: Reading | None = None
    face: Reading | None = None
    emotions: Faces | None = None
    assured: Share | None = None
    melody: float | None = Field(default=None, ge=0, le=24)  # How far the pitch of the voice moved, in semitones.
    eyes: Literal["contact", "down", "away"] | None = None


class Body(BaseModel):
    """Shares of the looks, of which `looks` showed the shoulders. `gestures` is None when no hand was ever in view."""
    looks: int = Field(ge=0, le=10_000)
    gestures: Share | None = None
    touching_face: Share
    swaying: Share
    slumped: Share


class Eyes(BaseModel):
    """How many looks were on the screen, down and away."""
    contact: int = Field(ge=0, le=10_000)
    down: int = Field(ge=0, le=10_000)
    away: int = Field(ge=0, le=10_000)


class AnswerRequest(BaseModel):
    transcript: str = Field(default="", max_length=MAX_ANSWER_CHARS)
    # What speech recognition heard; empty when typed.
    spoken_text: str = Field(default="", max_length=MAX_ANSWER_CHARS)
    seconds: float = Field(default=0, ge=0, le=3600)
    pauses: int | None = Field(default=None, ge=0, le=1000)
    longest_pause: float | None = Field(default=None, ge=0, le=3600)
    sounded: int | None = Field(default=None, ge=0, le=20_000)
    ums: int | None = Field(default=None, ge=0, le=5000)
    method: int = Field(default=1, ge=1, le=99)  # How the readings were made. See feedback.METHOD.
    in_frame: Share | None = None
    facing_screen: Share | None = None
    timeline: list[Moment] = Field(default=[], max_length=200)
    expressions: Annotated[list[Annotated[int, Field(ge=0, le=10_000)]], Field(min_length=7, max_length=7)] | None = None
    eyes: Eyes | None = None
    body: Body | None = None


class CameraStopped(BaseModel):
    number: int = Field(ge=1, le=CAMERA_STOPS_ALLOWED)


class HelpRequest(BaseModel):
    want: Literal["explain", "hint"]


def _owned(interview_id: int, user: User, db: Session) -> Interview:
    interview = db.get(Interview, interview_id)
    if interview is None or interview.user_id != user.id:
        raise HTTPException(404, "Interview not found.")
    return interview


_known_totals: dict[tuple, dict] = {}  # A finished interview never changes, so its scores are worked out once.


def _totals(interview: Interview, answers: list[Answer]) -> dict:
    key = (interview.id, interview.finished_at)
    if key not in _known_totals:
        if len(_known_totals) >= 5000:
            _known_totals.clear()
        totals = feedback.totals(answers)
        _known_totals[key] = totals | {"soft": totals["soft"]["score"]}
    return _known_totals[key]


def _summary(interview: Interview, totals: dict | None = None) -> dict:
    finished = interview.finished_at is not None
    totals = totals or (_totals(interview, interview.answers) if finished else {})
    return {
        "id": interview.id, "title": interview.role, "length": interview.level,
        "created_at": interview.created_at.isoformat() + "Z", "finished": finished, "suspended": interview.suspended,
        "questions": sum(not a.is_follow_up for a in interview.answers),
        "overall": totals.get("overall"), "knowledge": totals.get("knowledge"), "content": totals.get("content"),
        "soft": totals.get("soft"),
    }


def _open_question(a: Answer) -> dict:
    return {"id": a.id, "question": a.question, "category": a.category, "kind": a.kind, "follow_up": a.is_follow_up,
            "submitted": a.submitted_at is not None}


@router.post("", status_code=201)
def start(body: StartRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    resume = latest_resume(user, db)
    if resume is None or not resume.confirmed:
        raise HTTPException(409, "Add your resume and check your skills first.")
    if body.skill and body.skill not in skill_bank():
        raise HTTPException(404, "There are no questions for that skill.")
    recent = db.query(Interview).filter(
        Interview.user_id == user.id, Interview.created_at > utcnow() - timedelta(days=1)).count()
    if recent >= DAILY_INTERVIEW_LIMIT:
        raise HTTPException(429, f"You've reached today's limit of {DAILY_INTERVIEW_LIMIT} interviews. "
                                 "Try again tomorrow.")
    asked = [key for (key,) in db.query(Answer.question_key).join(Interview).filter(
        Interview.user_id == user.id, Answer.submitted_at.is_not(None), Answer.question_key.not_like("f:%")
    ).order_by(Answer.id.desc()).limit(REMEMBERED)]
    scores = {name: s["score"] for name, s in skill_scores(user, db).items()}
    questions = plan(resume.found, body.length, asked, scores, body.skill, lines=resume.work)
    skills = list(dict.fromkeys(q.category for q in questions if q.kind == "technical"))
    title = " and ".join(filter(None, [", ".join(skills[:-1]), *skills[-1:]])) or "HR questions"
    if len(title) > 60:
        title = ", ".join(skills[:2]) + f" and {len(skills) - 2} more"
    interview = Interview(user_id=user.id, role=title[:60], level="skill" if body.skill else body.length)
    interview.answers = [
        Answer(position=i, question_key=q.key, question=q.text, category=q.category, kind=q.kind,
               reference_answer=q.reference) for i, q in enumerate(questions)]
    db.add(interview)
    db.commit()
    return {"id": interview.id}


@router.get("")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    light = selectinload(Interview.answers).load_only(Answer.question_key)
    interviews = db.query(Interview).options(light, selectinload(Interview.camera_stops)).filter(
        Interview.user_id == user.id).order_by(Interview.id.desc()).limit(50).all()
    # The readings are most of the data, so they are only fetched for interviews without known scores.
    new = [i for i in interviews if i.finished_at is not None and (i.id, i.finished_at) not in _known_totals]
    answers: dict[int, list[Answer]] = {i.id: [] for i in new}
    if new:
        for a in db.query(Answer).filter(Answer.interview_id.in_(answers)).order_by(Answer.position):
            answers[a.interview_id].append(a)
    totals = {i.id: _totals(i, answers[i.id]) for i in new}
    return [_summary(i, totals.get(i.id)) for i in interviews]


@router.get("/{interview_id}")
def session(interview_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """What the interview room needs. Key points are never sent while the interview is open."""
    interview = _owned(interview_id, user, db)
    return {
        "id": interview.id, "title": interview.role, "finished": interview.finished_at is not None,
        "camera_stops": len(interview.camera_stops), "camera_stops_allowed": CAMERA_STOPS_ALLOWED,
        "answers": [_open_question(a) for a in interview.answers],
    }


def _remaining(interview: Interview) -> dict:
    return {"answers": [_open_question(a) for a in interview.answers]}


def _words(answer: Answer) -> dict:
    """The tone of the words. Only for answers about themselves: facts about a tool have no mood to read."""
    return {"words": words.read(answer.transcript) if answer.kind != "technical" else None}


def _evaluate(answer: Answer, reply: str = "") -> None:
    answer.evaluation = feedback.evaluate(answer.kind, answer.question, answer.reference_answer,
                                          [answer.transcript, reply]) | _words(answer)
    answer.score = answer.evaluation.get("score")
    answer.score_status = "scored"


def _score(answer: Answer) -> None:
    """Scores one answer. A reply to a follow-up counts towards the question it belongs to."""
    if parent := answer.parent:
        _evaluate(parent, answer.transcript)
        answer.evaluation = _words(answer)
        answer.score_status = "scored"
    else:
        _evaluate(answer)


def _score_the_rest(interview: Interview, db: Session) -> None:
    """An answer is saved before it is scored, so it can be left without a score when the server stops in between."""
    left = [a for a in interview.answers if a.submitted_at is not None and a.evaluation is None]
    for answer in left:
        _score(answer)
    if left:
        db.commit()


def _save_words(db: Session) -> None:
    """Saves what was said and lets go of the database connection while it is scored. There are few connections, so
    otherwise everyone else waits for one when many people answer at once."""
    db.expire_on_commit = False  # Reading an expired answer would take a connection again.
    db.commit()
    db.expire_on_commit = True


def _readings(body: AnswerRequest) -> tuple[dict | None, dict | None]:
    delivery = measure(body.spoken_text, body.seconds, body.pauses, body.longest_pause, body.sounded, body.ums)
    timeline = [d for m in body.timeline if len(d := m.model_dump(exclude_none=True)) > 1]
    if not timeline and body.facing_screen is None:
        return delivery, None
    return delivery, {"in_frame": body.in_frame, "facing_screen": body.facing_screen, "timeline": timeline,
                      "expressions": body.expressions, "eyes": body.eyes.model_dump() if body.eyes else None,
                      "body": body.body.model_dump() if body.body else None, "method": body.method}


@router.post("/{interview_id}/answers/{answer_id}")
def submit(interview_id: int, answer_id: int, body: AnswerRequest, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    """Saves and scores the answer, then returns the questions, with a follow-up if one is needed."""
    interview = _owned(interview_id, user, db)
    answer = next((a for a in interview.answers if a.id == answer_id), None)
    if answer is None:
        raise HTTPException(404, "Question not found.")
    if answer.submitted_at is not None:
        return _remaining(interview)  # A retried request after a dropped connection.
    if interview.finished_at is not None:
        raise HTTPException(409, "This interview is already finished.")
    # Claim the row atomically, so two requests at once can't both count.
    claimed = db.query(Answer).filter(Answer.id == answer.id, Answer.submitted_at.is_(None)).update(
        {"submitted_at": utcnow()}, synchronize_session=False)
    if not claimed:
        db.rollback()
        return _remaining(interview)
    db.refresh(answer)
    answer.transcript = body.transcript.strip()
    answer.delivery, answer.camera = _readings(body)
    _save_words(db)

    _score(answer)
    asked = {a.question for a in interview.answers if a.is_follow_up}
    if answer.transcript and not answer.is_follow_up and answer.kind != "introduction" and len(asked) < MAX_FOLLOW_UPS.get(interview.level, 2):
        if text := follow_up(answer.kind, answer.question, answer.reference_answer, answer.transcript, answer.evaluation, asked):
            for later in interview.answers:
                if later.position > answer.position:
                    later.position += 1
            interview.answers.append(Answer(
                position=answer.position + 1, question_key=f"f:{answer.id}", question=text, category=answer.category,
                kind=answer.kind, reference_answer=""))
    db.commit()
    db.refresh(interview)
    return _remaining(interview)


@router.post("/{interview_id}/answers/{answer_id}/more", status_code=204)
def add_more(interview_id: int, answer_id: int, body: AnswerRequest, user: User = Depends(current_user),
             db: Session = Depends(get_db)):
    """Adds to the last answer, for someone who was cut off, and scores it again."""
    interview = _owned(interview_id, user, db)
    sent = [a for a in interview.answers if a.submitted_at is not None]
    if interview.finished_at is not None or not sent or max(sent, key=lambda a: a.position).id != answer_id:
        raise HTTPException(409, "Only your latest answer can be added to.")
    answer = next(a for a in sent if a.id == answer_id)
    more = body.transcript.strip()
    if not more:
        return
    if len(answer.transcript) + len(more) > MAX_ANSWER_CHARS:
        raise HTTPException(422, "That answer is too long.")
    delivery, camera = _readings(body)
    answer.transcript = f"{answer.transcript} {more}".strip()
    answer.delivery, answer.camera = combine(answer.delivery, delivery), combine_camera(answer.camera, camera)
    _save_words(db)
    _score(answer)
    db.commit()


@router.post("/{interview_id}/answers/{answer_id}/help")
def help_out(interview_id: int, answer_id: int, body: HelpRequest, user: User = Depends(current_user),
             db: Session = Depends(get_db)):
    """Explains the question or gives a hint."""
    interview = _owned(interview_id, user, db)
    answer = next((a for a in interview.answers if a.id == answer_id and a.submitted_at is None), None)
    if answer is None:
        raise HTTPException(404, "Question not found.")
    if body.want == "hint":
        return {"text": interviewer.hint(answer.kind, answer.is_follow_up, written_hint(answer.question_key, answer.question))}
    return {"text": interviewer.explain(answer.kind, answer.question, answer.is_follow_up)}


@router.post("/{interview_id}/camera-stopped", status_code=204)
def camera_stopped(interview_id: int, body: CameraStopped, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Counts the times the camera stopped, and suspends the interview at the last one.

    The browser sends which stop this is, so a repeated request is not counted twice and one that got lost is made up for."""
    interview = _owned(interview_id, user, db)
    if interview.finished_at is not None:
        return
    for number in range(len(interview.camera_stops) + 1, body.number + 1):
        interview.camera_stops.append(CameraStop(number=number))
    if interview.suspended:
        interview.finished_at = utcnow()
    try:
        db.commit()
    except IntegrityError:  # The same stop arrived twice at once.
        db.rollback()
        return
    if interview.suspended:
        _score_the_rest(interview, db)


@router.post("/{interview_id}/finish", status_code=204)
def finish(interview_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    interview = _owned(interview_id, user, db)
    if interview.finished_at is None:
        interview.finished_at = utcnow()
        db.commit()
    _score_the_rest(interview, db)


@router.get("/{interview_id}/report")
def report(interview_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    interview = _owned(interview_id, user, db)
    if interview.finished_at is None:
        raise HTTPException(409, "Finish this interview to see its report.")
    answers = interview.answers
    replies = {a.parent.id: a for a in answers if a.is_follow_up and a.parent}

    def item(a: Answer) -> dict:
        evaluation = a.evaluation or {}
        reply = replies.get(a.id)
        return {
            "id": a.id, "question": a.question, "category": a.category, "kind": a.kind,
            "reached": a.submitted_at is not None, "transcript": a.transcript, "score": feedback.knowledge_of(a),
            "points": evaluation.get("points"), "similarity": evaluation.get("similarity"),
            "contradicts": evaluation.get("contradicts", False), "story": evaluation.get("story"),
            "delivery": a.delivery, "fillers": (found := feedback.fillers([a])) and found[0], "missed_words": feedback.missed_words([a]), "track": feedback.track(a), "words": (evaluation.get("words") or {}).get("parts"),
            "came_across": feedback.came_across([a, reply] if reply else [a]),
            "follow_up": {"question": reply.question, "transcript": reply.transcript, "track": feedback.track(reply),
                          "words": ((reply.evaluation or {}).get("words") or {}).get("parts")} if reply and reply.submitted_at else None,
        }

    before = db.query(Interview).filter(
        Interview.user_id == user.id, Interview.id < interview.id, Interview.finished_at.is_not(None)
    ).order_by(Interview.id.desc()).first()
    soft = feedback.soft_skills(answers)
    return _summary(interview) | {
        "changes": feedback.changes(soft, feedback.soft_skills(before.answers)) if before else {},
        "soft_skills": soft, "skills": feedback.by_skill(answers),
        "feelings": feedback.feelings(answers), "confidence": feedback.confidence(answers),
        "expressions": feedback.expressions(answers), "face": feedback.face_note(answers), "words": feedback.wording(answers), "eyes": feedback.eyes(answers),
        "pace": feedback.pace(answers),
        "answers": [item(a) for a in answers if not a.is_follow_up],
    }


@router.delete("/{interview_id}", status_code=204)
def delete(interview_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned(interview_id, user, db))
    db.commit()
