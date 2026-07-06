from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Capability, Node, User
from ..schemas import CapabilityIn, CapabilityOut
from ..services import audit, security
from ..services.calculate import rank_capabilities_for_node
from .deps import current_user

router = APIRouter(prefix="/api/capabilities", tags=["capability"])


@router.get("", response_model=list[CapabilityOut])
def list_caps(q: str = "", technique: str = "", effect_type: str = "",
              user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = list(db.scalars(select(Capability)))
    if q:
        ql = q.lower()
        rows = [c for c in rows if ql in c.name.lower() or ql in c.description.lower()]
    if technique:
        rows = [c for c in rows if any(technique.lower() in t.lower() for t in (c.technique_tags or []))]
    if effect_type:
        rows = [c for c in rows if c.effect_type == effect_type]
    return rows


@router.post("", response_model=CapabilityOut)
def create_cap(body: CapabilityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not security.has_permission(user, "edit"):
        raise HTTPException(403, "Missing permission: edit")
    c = Capability(provenance="manual-entry (synthetic)", **body.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    audit.record(db, action="edit", user=user, entity_type="capability", entity_id=c.id, detail=f"create {c.name}")
    return c


@router.get("/{cap_id}", response_model=CapabilityOut)
def get_cap(cap_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Capability, cap_id)
    if not c:
        raise HTTPException(404, "Not found")
    return c


@router.put("/{cap_id}", response_model=CapabilityOut)
def update_cap(cap_id: int, body: CapabilityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not security.has_permission(user, "edit"):
        raise HTTPException(403, "Missing permission: edit")
    c = db.get(Capability, cap_id)
    if not c:
        raise HTTPException(404, "Not found")
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    audit.record(db, action="edit", user=user, entity_type="capability", entity_id=c.id, detail="edit")
    return c


@router.delete("/{cap_id}")
def delete_cap(cap_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Capability, cap_id)
    if not c:
        raise HTTPException(404, "Not found")
    db.delete(c)
    db.commit()
    return {"ok": True}


@router.get("/rank/for-node/{node_id}")
def rank_for_node(node_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Target-config similarity ranking of candidate capabilities against a node.
    Each entry carries its similarity score + component breakdown for drill-down."""
    node = db.get(Node, node_id)
    if not node:
        raise HTTPException(404, "Node not found")
    return {"node": {"id": node.id, "name": node.name, "type": node.node_type},
            "ranked": rank_capabilities_for_node(db, node)}
