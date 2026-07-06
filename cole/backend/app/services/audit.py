"""Audit log service. Edits, imports, calculations, exports, logins and
move-OEM actions are all first-class audit events (MVP security requirement)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import AuditEvent, User


def record(db: Session, *, action: str, user: User | None = None,
           entity_type: str = "", entity_id: int | None = None, detail: str = "") -> AuditEvent:
    ev = AuditEvent(
        action=action,
        user_id=user.id if user else None,
        username=user.username if user else "system",
        entity_type=entity_type,
        entity_id=entity_id,
        detail=detail,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev
