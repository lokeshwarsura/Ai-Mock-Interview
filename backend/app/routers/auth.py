import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AuthToken, User
from ..security import (DUMMY_HASH, current_token, current_user, hash_password, issue_token, login_limiter,
                        verify_password)

router = APIRouter(prefix="/auth", tags=["auth"])


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a full email address, like name@example.com.")
        return value


class Registration(Credentials):
    name: str = Field(max_length=80)

    @field_validator("name")
    @classmethod
    def has_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter your name.")
        return value.strip()

    @field_validator("password")
    @classmethod
    def long_enough(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Use at least 8 characters for your password.")
        return value


class PasswordCheck(BaseModel):
    password: str = Field(max_length=128)


def _user(user: User) -> dict:
    return {"name": user.name, "email": user.email}


@router.post("/register", status_code=201)
def register(body: Registration, db: Session = Depends(get_db)):
    user = User(email=body.email, name=body.name, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That email already has an account. Log in instead.")
    return {"token": issue_token(db, user), "user": _user(user)}


@router.post("/login")
def login(body: Credentials, request: Request, db: Session = Depends(get_db)):
    key = f"{request.client.host if request.client else ''}|{body.email}"
    login_limiter.check(key)
    user = db.query(User).filter(User.email == body.email).first()
    db.close()  # Checking a password is slow, so give the connection back first.
    if not verify_password(body.password, user.password_hash if user else DUMMY_HASH) or user is None:
        login_limiter.record(key)
        raise HTTPException(401, "Email or password is wrong.")
    login_limiter.clear(key)
    return {"token": issue_token(db, user), "user": _user(user)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return _user(user)


@router.post("/logout", status_code=204)
def logout(token: AuthToken = Depends(current_token), db: Session = Depends(get_db)):
    db.query(AuthToken).filter(AuthToken.token_hash == token.token_hash).delete()
    db.commit()


@router.post("/delete-account", status_code=204)
def delete_account(body: PasswordCheck, user: User = Depends(current_user), db: Session = Depends(get_db)):
    key = f"delete|{user.id}"
    login_limiter.check(key)
    if not verify_password(body.password, user.password_hash):
        login_limiter.record(key)
        raise HTTPException(403, "Password is wrong. Your account was not deleted.")
    if account := db.get(User, user.id):
        db.delete(account)
        db.commit()
