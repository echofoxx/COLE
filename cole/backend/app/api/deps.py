"""Shared API dependencies: DB session + current user resolution."""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..services import security


def current_user(
    authorization: str | None = Header(default=None),
    x_cole_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    token = x_cole_token
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1]
    user = security.user_from_token(db, token)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


def require(perm: str):
    def _dep(user: User = Depends(current_user)) -> User:
        if not security.has_permission(user, perm):
            raise HTTPException(status_code=403, detail=f"Missing permission: {perm}")
        return user

    return _dep
