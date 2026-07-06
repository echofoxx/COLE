from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Node, OEM, User, Vulnerability
from ..schemas import VulnerabilityIn, VulnerabilityOut
from ..services import audit, ingest, security
from ..services.calculate import matching_vulns_for_node
from .deps import current_user

router = APIRouter(prefix="/api/vulnerabilities", tags=["vulnerability"])


@router.get("", response_model=list[VulnerabilityOut])
def list_vulns(severity_min: float = 0.0, exploitability_min: float = 0.0, q: str = "",
               user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Vulnerability).where(
        Vulnerability.severity >= severity_min,
        Vulnerability.exploitability >= exploitability_min,
    )
    rows = list(db.scalars(stmt))
    if q:
        ql = q.lower()
        rows = [v for v in rows if ql in v.title.lower() or ql in v.affected_software.lower()
                or ql in v.synthetic_id.lower() or ql in v.affected_service.lower()]
    return rows


@router.post("", response_model=VulnerabilityOut)
def create_vuln(body: VulnerabilityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not security.has_permission(user, "edit"):
        raise HTTPException(403, "Missing permission: edit")
    v = Vulnerability(provenance="manual-entry (synthetic)", **body.model_dump())
    db.add(v)
    db.commit()
    db.refresh(v)
    audit.record(db, action="edit", user=user, entity_type="vulnerability", entity_id=v.id, detail=f"create {v.synthetic_id}")
    return v


@router.put("/{vuln_id}", response_model=VulnerabilityOut)
def update_vuln(vuln_id: int, body: VulnerabilityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = db.get(Vulnerability, vuln_id)
    if not v:
        raise HTTPException(404, "Not found")
    for k, val in body.model_dump().items():
        setattr(v, k, val)
    db.commit()
    db.refresh(v)
    audit.record(db, action="edit", user=user, entity_type="vulnerability", entity_id=v.id, detail="edit")
    return v


@router.delete("/{vuln_id}")
def delete_vuln(vuln_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = db.get(Vulnerability, vuln_id)
    if not v:
        raise HTTPException(404, "Not found")
    db.delete(v)
    db.commit()
    return {"ok": True}


@router.post("/import")
async def import_nvd(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not security.has_permission(user, "import"):
        raise HTTPException(403, "Missing permission: import")
    raw = await file.read()
    try:
        payload = json.loads(raw)
    except Exception as e:
        raise HTTPException(400, f"Invalid JSON: {e}")
    records = ingest.parse_nvd_like(payload)
    result = ingest.import_records(db, records)
    audit.record(db, action="import", user=user, entity_type="vulnerability",
                 detail=f"NVD-style import: {result}")
    return result


@router.get("/for-oem/{oem_id}")
def vulns_for_oem(oem_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Which nodes are flagged vulnerable (for canvas overlay)."""
    oem = db.get(OEM, oem_id)
    if not oem:
        raise HTTPException(404, "OEM not found")
    if not security.can_access_oem(db, user, oem):
        raise HTTPException(403, "Not authorized (RBAC)")
    out = {}
    for node in oem.nodes:
        matched = matching_vulns_for_node(db, node)
        if matched:
            out[node.id] = [{"synthetic_id": v.synthetic_id, "title": v.title,
                             "severity": v.severity, "exploitability": v.exploitability} for v in matched]
    return {"vulnerable_nodes": out}
