from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import MAX_RESUME_BYTES
from ..database import get_db
from ..feedback import average_by_skill
from ..models import Answer, Interview, ResumeProfile, User
from ..resume_parser import GROUPS, WORK_LINES, ResumeError, analyse, check_length, extract_text, work_lines
from ..security import current_user

router = APIRouter(prefix="/resumes", tags=["resumes"])


class PastedResume(BaseModel):
    text: str = Field(max_length=60_000)


class SkillChoice(BaseModel):
    skills: list[str] = Field(max_length=100)
    work: list[str] | None = Field(default=None, max_length=WORK_LINES)  # The lines to keep. Leave it out to keep them all.


def latest_resume(user: User, db: Session) -> ResumeProfile | None:
    return db.query(ResumeProfile).filter(ResumeProfile.user_id == user.id).order_by(ResumeProfile.id.desc()).first()


def skill_scores(user: User, db: Session) -> dict[str, dict]:
    """The average knowledge score for each skill over every finished interview."""
    score = Answer.evaluation["score"].as_float()  # Read inside the database: the rest of an evaluation is long.
    rows = db.query(Answer.category, score).join(Interview).filter(
        Interview.user_id == user.id, Interview.finished_at.is_not(None), Answer.kind == "technical",
        Answer.submitted_at.is_not(None), Answer.question_key.not_like("f:%"), score.is_not(None))
    return {s["name"]: s for s in average_by_skill(rows)}


def _view(resume: ResumeProfile, user: User, db: Session) -> dict:
    scores = skill_scores(user, db)
    found = {s["name"]: s for s in resume.found}
    return {
        "filename": resume.filename, "confirmed": resume.confirmed, "work": resume.work,
        "groups": [{"name": group, "skills": [
            {"name": n, "found": n in found, "added": found.get(n, {}).get("added", False), "used": found.get(n, {}).get("used"),
             "evidence": found.get(n, {}).get("evidence"), "score": scores.get(n, {}).get("score"),
             "level": scores.get(n, {}).get("level"), "answers": scores.get(n, {}).get("answers", 0)} for n in names]}
            for group, names in GROUPS.items()],
    }


def _save(filename: str, text: str, user: User, db: Session) -> dict:
    db.query(ResumeProfile).filter(ResumeProfile.user_id == user.id).delete()
    resume = ResumeProfile(user_id=user.id, filename=filename[-200:], skills={"skills": analyse(text), "work": work_lines(text)})
    db.add(resume)
    db.commit()
    return _view(resume, user, db)


@router.post("", status_code=201)
def upload(file: UploadFile, user: User = Depends(current_user), db: Session = Depends(get_db)):
    content = file.file.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(413, "That file is over 5 MB. Upload a smaller one.")
    try:
        text = extract_text(file.filename or "", content)
    except ResumeError as exc:
        raise HTTPException(422, str(exc))
    return _save(file.filename or "resume", text, user, db)


@router.post("/text", status_code=201)
def paste(body: PastedResume, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        check_length(body.text)
    except ResumeError as exc:
        raise HTTPException(422, str(exc))
    return _save("Pasted resume", body.text, user, db)


@router.get("/latest")
def latest(user: User = Depends(current_user), db: Session = Depends(get_db)):
    resume = latest_resume(user, db)
    return _view(resume, user, db) if resume else None


@router.put("/skills")
def confirm(body: SkillChoice, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The person's own say on what was read: they can remove what is wrong or unwelcome, and add skills that were missed."""
    resume = latest_resume(user, db)
    if resume is None:
        raise HTTPException(409, "Add your resume first.")
    known = {n for names in GROUPS.values() for n in names}
    chosen = [s for s in dict.fromkeys(body.skills) if s in known]
    if not chosen:
        raise HTTPException(422, "Choose at least one skill, so there is something to ask about.")
    before = {s["name"]: s for s in resume.found}
    resume.skills = {
        "skills": [before.get(n, {"name": n, "used": None, "evidence": None, "added": True}) | {"confirmed": True} for n in chosen],
        "work": [line for line in resume.work if body.work is None or line in body.work],
    }
    db.commit()
    return _view(resume, user, db)


@router.delete("/latest", status_code=204)
def remove(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(ResumeProfile).filter(ResumeProfile.user_id == user.id).delete()
    db.commit()
