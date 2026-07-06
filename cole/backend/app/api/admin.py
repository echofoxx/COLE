from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AuditEvent, Group, User
from ..schemas import AuditEventOut, GroupIn, GroupOut, UserOut
from ..services import audit, security
from .deps import current_user, require

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/groups", response_model=list[GroupOut])
def list_groups(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Group)))


@router.post("/groups", response_model=GroupOut)
def create_group(body: GroupIn, user: User = Depends(require("manage_groups")), db: Session = Depends(get_db)):
    g = Group(name=body.name, description=body.description)
    db.add(g)
    db.commit()
    db.refresh(g)
    audit.record(db, action="edit", user=user, entity_type="group", entity_id=g.id, detail=f"create group {g.name}")
    return g


@router.get("/users", response_model=list[UserOut])
def list_users(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(User)))


@router.post("/groups/{group_id}/members/{user_id}")
def add_member(group_id: int, user_id: int, user: User = Depends(require("manage_groups")), db: Session = Depends(get_db)):
    g = db.get(Group, group_id)
    u = db.get(User, user_id)
    if not g or not u:
        raise HTTPException(404, "Not found")
    if u not in g.members:
        g.members.append(u)
        db.commit()
    audit.record(db, action="edit", user=user, entity_type="group", entity_id=g.id, detail=f"add user {u.username}")
    return {"ok": True}


@router.delete("/groups/{group_id}/members/{user_id}")
def remove_member(group_id: int, user_id: int, user: User = Depends(require("manage_groups")), db: Session = Depends(get_db)):
    g = db.get(Group, group_id)
    u = db.get(User, user_id)
    if not g or not u:
        raise HTTPException(404, "Not found")
    if u in g.members:
        g.members.remove(u)
        db.commit()
    return {"ok": True}


@router.get("/audit", response_model=list[AuditEventOut])
def list_audit(limit: int = 200, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit)))
