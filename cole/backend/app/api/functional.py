from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import MissionFunction, OEM, User
from ..schemas import MissionFunctionIn, MissionFunctionOut
from ..services import audit, security
from .deps import current_user

router = APIRouter(prefix="/api/oems/{oem_id}/functions", tags=["functional"])


def _guard(db: Session, user: User, oem_id: int) -> OEM:
    oem = db.get(OEM, oem_id)
    if not oem:
        raise HTTPException(404, "OEM not found")
    if not security.can_access_oem(db, user, oem):
        raise HTTPException(403, "Not authorized (RBAC)")
    return oem


@router.get("", response_model=list[MissionFunctionOut])
def list_functions(oem_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _guard(db, user, oem_id)
    return list(db.scalars(select(MissionFunction).where(MissionFunction.oem_id == oem_id)))


@router.post("", response_model=MissionFunctionOut)
def create_function(oem_id: int, body: MissionFunctionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _guard(db, user, oem_id)
    f = MissionFunction(oem_id=oem_id, **body.model_dump())
    db.add(f)
    db.commit()
    db.refresh(f)
    audit.record(db, action="edit", user=user, entity_type="function", entity_id=f.id, detail=f"create function {f.name}")
    return f


@router.put("/{func_id}", response_model=MissionFunctionOut)
def update_function(oem_id: int, func_id: int, body: MissionFunctionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _guard(db, user, oem_id)
    f = db.get(MissionFunction, func_id)
    if not f or f.oem_id != oem_id:
        raise HTTPException(404, "Function not found")
    for k, v in body.model_dump().items():
        setattr(f, k, v)
    db.commit()
    db.refresh(f)
    audit.record(db, action="edit", user=user, entity_type="function", entity_id=f.id, detail="edit function")
    return f


@router.delete("/{func_id}")
def delete_function(oem_id: int, func_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _guard(db, user, oem_id)
    f = db.get(MissionFunction, func_id)
    if not f or f.oem_id != oem_id:
        raise HTTPException(404, "Function not found")
    db.delete(f)
    db.commit()
    return {"ok": True}
