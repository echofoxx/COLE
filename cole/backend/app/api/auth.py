from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import User
from ..schemas import LoginRequest, SessionInfo
from ..services import audit, security
from .deps import current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/meta")
def meta():
    return {"classification": settings.classification, "data_notice": settings.data_notice}


@router.post("/login", response_model=SessionInfo)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username))
    if not user or not security.verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    sess = security.create_session(db, user, body.session_name)
    audit.record(db, action="login", user=user, entity_type="session", detail=sess.name)
    return SessionInfo(
        token=sess.token,
        username=user.username,
        display_name=user.display_name,
        permissions=[p.strip() for p in user.permissions.split(",") if p.strip()],
        groups=[g.name for g in user.groups],
        session_name=sess.name,
    )


@router.get("/me", response_model=SessionInfo)
def me(user: User = Depends(current_user)):
    return SessionInfo(
        token="",
        username=user.username,
        display_name=user.display_name,
        permissions=[p.strip() for p in user.permissions.split(",") if p.strip()],
        groups=[g.name for g in user.groups],
        session_name="",
    )
