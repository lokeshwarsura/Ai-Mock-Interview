from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

CAMERA_STOPS_ALLOWED = 3  # Two warnings; the third stop suspends the interview.


def utcnow() -> datetime:
    """Naive UTC, so SQLite and Postgres compare the same way."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    tokens: Mapped[list["AuthToken"]] = relationship(cascade="all, delete-orphan")
    resumes: Mapped[list["ResumeProfile"]] = relationship(cascade="all, delete-orphan")
    interviews: Mapped[list["Interview"]] = relationship(cascade="all, delete-orphan")


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class ResumeProfile(Base):
    """Only the file name, the skills and a few lines about their work are kept, never the whole resume."""

    __tablename__ = "resume_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(200))
    # {"skills": [{"name", "used", "evidence", "confirmed"}], "work": [lines]}. Older rows hold only the list, or plain names.
    skills: Mapped[dict | list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    @property
    def found(self) -> list[dict]:
        skills = self.skills["skills"] if isinstance(self.skills, dict) else self.skills
        return [s if isinstance(s, dict) else {"name": s, "used": None} for s in skills]

    @property
    def work(self) -> list[str]:
        """The lines that questions about their own work come from."""
        if isinstance(self.skills, dict):
            return self.skills["work"]
        return list(dict.fromkeys(s["evidence"] for s in self.found if s.get("evidence")))

    @property
    def confirmed(self) -> bool:
        """True once the person has checked the list."""
        return bool(self.found) and all(s.get("confirmed") for s in self.found)


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(60))
    level: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)

    answers: Mapped[list["Answer"]] = relationship(
        back_populates="interview", cascade="all, delete-orphan", order_by="Answer.position"
    )
    camera_stops: Mapped[list["CameraStop"]] = relationship(cascade="all, delete-orphan")

    @property
    def suspended(self) -> bool:
        return len(self.camera_stops) >= CAMERA_STOPS_ALLOWED


class CameraStop(Base):
    """One time the camera stopped during an interview. `number` counts from 1."""

    __tablename__ = "camera_stops"

    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    stopped_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Answer(Base):
    """One question and, once submitted, the reply to it."""

    __tablename__ = "answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    question_key: Mapped[str] = mapped_column(String(40))  # follow-ups: "f:<parent answer id>"
    question: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(60))
    kind: Mapped[str] = mapped_column(String(20))  # introduction | experience | technical | motivation | behavioural
    reference_answer: Mapped[str] = mapped_column(Text)

    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    transcript: Mapped[str] = mapped_column(Text, default="")
    delivery: Mapped[dict | None] = mapped_column(JSON)
    camera: Mapped[dict | None] = mapped_column(JSON)  # also the voice and face readings over time

    # open | scored. Older rows can hold other values.
    score_status: Mapped[str] = mapped_column(String(20), default="open")
    scoring_started_at: Mapped[datetime | None] = mapped_column(DateTime)
    score: Mapped[float | None] = mapped_column(Float)  # 0-100
    evaluation: Mapped[dict | None] = mapped_column(JSON)

    interview: Mapped[Interview] = relationship(back_populates="answers")

    @property
    def is_follow_up(self) -> bool:
        return self.question_key.startswith("f:")

    @property
    def parent(self) -> "Answer | None":
        if not self.is_follow_up:
            return None
        parent_id = int(self.question_key[2:])
        return next((a for a in self.interview.answers if a.id == parent_id), None)
