from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CalculationRun, MissionPlan, User
from ..schemas import CalculationRunOut
from ..services import audit, security
from .deps import current_user

router = APIRouter(prefix="/api/results", tags=["results"])


def _guard_run(db: Session, user: User, run: CalculationRun):
    plan = db.get(MissionPlan, run.plan_id)
    if plan and not security.can_access_oem(db, user, plan.oem):
        raise HTTPException(403, "Not authorized (RBAC)")


@router.get("", response_model=list[CalculationRunOut])
def list_runs(plan_id: int | None = None, oem_id: int | None = None,
              user: User = Depends(current_user), db: Session = Depends(get_db)):
    ids = security.visible_oem_ids(db, user)
    stmt = select(CalculationRun).where(CalculationRun.oem_id.in_(ids)).order_by(CalculationRun.id.desc())
    if plan_id is not None:
        stmt = stmt.where(CalculationRun.plan_id == plan_id)
    if oem_id is not None:
        stmt = stmt.where(CalculationRun.oem_id == oem_id)
    return list(db.scalars(stmt))


@router.get("/{run_id}", response_model=CalculationRunOut)
def get_run(run_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    run = db.get(CalculationRun, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    _guard_run(db, user, run)
    return run


@router.get("/{run_id}/export")
def export_run(run_id: int, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not security.has_permission(user, "export"):
        raise HTTPException(403, "Missing permission: export")
    run = db.get(CalculationRun, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    _guard_run(db, user, run)
    audit.record(db, action="export", user=user, entity_type="calculation_run", entity_id=run.id,
                 detail=f"export run {run.id}")
    return {
        "classification": "UNCLASSIFIED // FOR TRAINING USE ONLY",
        "data_notice": "SYNTHETIC / TRAINING DATA — NOT ACCREDITED",
        "run_id": run.id,
        "model_version": run.model_version,
        "assumptions": run.assumptions,
        "input_snapshot": run.input_snapshot,
        "outputs": run.outputs,
    }
