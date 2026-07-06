"""Authentication, sessions, and RBAC helpers (prototype-grade).

RBAC scopes OEMs / capabilities / vulns / plans / results by group membership.
Permissions are a coarse comma-set on the user: view, edit, calculate, export,
import, manage_groups.
"""
from __future__ import annotations

import datetime as dt
import secrets

from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from ..config import settings
from ..models import OEM, Session, User, utcnow

# pbkdf2_sha256 is pure-Python (no native bcrypt dependency) — friendlier for
# air-gapped / offline installs and avoids passlib<->bcrypt version drift.
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def hash_password(pw: str) -> str:
    return pwd_context.hash(pw)


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(pw, hashed)
    except Exception:
        return False


def create_session(db: OrmSession, user: User, name: str = "") -> Session:
    token = secrets.token_hex(24)
    sess = Session(
        token=token,
        user_id=user.id,
        name=name or f"{user.username}-session",
        expires_at=utcnow() + dt.timedelta(seconds=settings.session_ttl_seconds),
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return sess


def user_from_token(db: OrmSession, token: str | None) -> User | None:
    if not token:
        return None
    sess = db.get(Session, token)
    if not sess:
        return None
    exp = sess.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=dt.timezone.utc)
    if exp < utcnow():
        return None
    return db.get(User, sess.user_id)


def has_permission(user: User, perm: str) -> bool:
    perms = {p.strip() for p in (user.permissions or "").split(",")}
    return perm in perms or "manage_groups" in perms


def user_group_ids(user: User) -> set[int]:
    return {g.id for g in user.groups}


def can_access_oem(db: OrmSession, user: User, oem: OEM) -> bool:
    if oem.owner_group_id is None:
        return True
    return oem.owner_group_id in user_group_ids(user)


def visible_oem_ids(db: OrmSession, user: User) -> list[int]:
    gids = user_group_ids(user)
    stmt = select(OEM.id).where((OEM.owner_group_id.in_(gids)) | (OEM.owner_group_id.is_(None)))
    return list(db.scalars(stmt))
