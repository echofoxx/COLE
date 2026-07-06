from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CalculationRun, MissionPlan, Node, User
from ..schemas import CalculationRunOut
from ..services import audit, security
from ..services.compare import compare_outputs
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


# Registered before /{run_id} so the literal path wins over the int converter.
@router.get("/compare")
def compare_runs(a: int, b: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Side-by-side diff of two CalculationRuns (COA-A vs COA-B)."""
    run_a = db.get(CalculationRun, a)
    run_b = db.get(CalculationRun, b)
    if not run_a or not run_b:
        raise HTTPException(404, "One or both runs not found")
    _guard_run(db, user, run_a)
    _guard_run(db, user, run_b)
    node_ids = set()
    for out in (run_a.outputs, run_b.outputs):
        node_ids.update(int(k) for k in (out.get("node_effects", {}) or {}).keys())
        node_ids.update(ar["target_node"]["id"] for ar in out.get("attack_results", []))
    names = {n.id: n.name for n in db.scalars(select(Node).where(Node.id.in_(node_ids)))} if node_ids else {}
    diff = compare_outputs(run_a.outputs, run_b.outputs, names)
    return {
        "a": {"run_id": run_a.id, "plan_id": run_a.plan_id, "oem_id": run_a.oem_id,
              "model_version": run_a.model_version},
        "b": {"run_id": run_b.id, "plan_id": run_b.plan_id, "oem_id": run_b.oem_id,
              "model_version": run_b.model_version},
        **diff,
    }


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
