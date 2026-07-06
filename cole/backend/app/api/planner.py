from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AttackStep, CalculationRun, MissionPlan, OEM, User
from ..schemas import CalculationRunOut, MissionPlanIn, MissionPlanOut
from ..services import audit, security
from ..services.calculate import run_calculation
from ..services.sensitivity import run_sensitivity
from .deps import current_user

router = APIRouter(prefix="/api/plans", tags=["planner"])


def _guard_oem(db: Session, user: User, oem_id: int) -> OEM:
    oem = db.get(OEM, oem_id)
    if not oem:
        raise HTTPException(404, "OEM not found")
    if not security.can_access_oem(db, user, oem):
        raise HTTPException(403, "Not authorized (RBAC)")
    return oem


@router.get("", response_model=list[MissionPlanOut])
def list_plans(oem_id: int | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ids = security.visible_oem_ids(db, user)
    stmt = select(MissionPlan).where(MissionPlan.oem_id.in_(ids))
    if oem_id is not None:
        stmt = stmt.where(MissionPlan.oem_id == oem_id)
    return list(db.scalars(stmt))


@router.post("", response_model=MissionPlanOut)
def create_plan(body: MissionPlanIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _guard_oem(db, user, body.oem_id)
    plan = MissionPlan(
        oem_id=body.oem_id, name=body.name, description=body.description,
        sequencing_type=body.sequencing_type, effects_model=body.effects_model,
        calc_settings=body.calc_settings, provenance="user-created",
    )
    db.add(plan)
    db.flush()
    for s in body.steps:
        db.add(AttackStep(plan_id=plan.id, **s.model_dump()))
    db.commit()
    db.refresh(plan)
    audit.record(db, action="edit", user=user, entity_type="plan", entity_id=plan.id, detail=f"create plan {plan.name}")
    return plan


@router.get("/{plan_id}", response_model=MissionPlanOut)
def get_plan(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plan = db.get(MissionPlan, plan_id)
    if not plan:
        raise HTTPException(404, "Plan not found")
    _guard_oem(db, user, plan.oem_id)
    return plan


@router.put("/{plan_id}", response_model=MissionPlanOut)
def update_plan(plan_id: int, body: MissionPlanIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plan = db.get(MissionPlan, plan_id)
    if not plan:
        raise HTTPException(404, "Plan not found")
    _guard_oem(db, user, plan.oem_id)
    plan.name = body.name
    plan.description = body.description
    plan.sequencing_type = body.sequencing_type
    plan.effects_model = body.effects_model
    plan.calc_settings = body.calc_settings
    plan.version += 1
    for st in list(plan.steps):
        db.delete(st)
    db.flush()
    for s in body.steps:
        db.add(AttackStep(plan_id=plan.id, **s.model_dump()))
    db.commit()
    db.refresh(plan)
    audit.record(db, action="edit", user=user, entity_type="plan", entity_id=plan.id, detail="edit plan")
    return plan


@router.post("/{plan_id}/duplicate", response_model=MissionPlanOut)
def duplicate_plan(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    src = db.get(MissionPlan, plan_id)
    if not src:
        raise HTTPException(404, "Plan not found")
    _guard_oem(db, user, src.oem_id)
    copy = MissionPlan(oem_id=src.oem_id, name=f"{src.name} (copy)", description=src.description,
                       sequencing_type=src.sequencing_type, effects_model=src.effects_model,
                       calc_settings=src.calc_settings, provenance="duplicated")
    db.add(copy)
    db.flush()
    for s in src.steps:
        db.add(AttackStep(plan_id=copy.id, sequence_index=s.sequence_index,
                          source_node_id=s.source_node_id, target_node_id=s.target_node_id,
                          capability_id=s.capability_id))
    db.commit()
    db.refresh(copy)
    return copy


@router.delete("/{plan_id}")
def delete_plan(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    plan = db.get(MissionPlan, plan_id)
    if not plan:
        raise HTTPException(404, "Plan not found")
    _guard_oem(db, user, plan.oem_id)
    db.delete(plan)
    db.commit()
    return {"ok": True}


@router.post("/{plan_id}/calculate", response_model=CalculationRunOut)
def calculate(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not security.has_permission(user, "calculate"):
        raise HTTPException(403, "Missing permission: calculate")
    plan = db.get(MissionPlan, plan_id)
    if not plan:
        raise HTTPException(404, "Plan not found")
    _guard_oem(db, user, plan.oem_id)
    run = run_calculation(db, plan, user)
    audit.record(db, action="calculate", user=user, entity_type="plan", entity_id=plan.id,
                 detail=f"CalculationRun {run.id} model {run.model_version}")
    return run


@router.get("/{plan_id}/sensitivity")
def sensitivity(plan_id: int, band: float = 0.15, steps: int = 5,
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Confidence bands: sweep reliability + vuln applicability over ±band and
    return low/nominal/high per mission score with the full sweep for audit."""
    if not security.has_permission(user, "calculate"):
        raise HTTPException(403, "Missing permission: calculate")
    plan = db.get(MissionPlan, plan_id)
    if not plan:
        raise HTTPException(404, "Plan not found")
    _guard_oem(db, user, plan.oem_id)
    return run_sensitivity(db, plan, band=band, steps=steps)
