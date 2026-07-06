"""Offline NVD-style importer.

Air-gap friendly: this reads an offline JSON file (or uploaded body) shaped like
a trimmed NVD feed and produces *synthetic* Vulnerability records. It makes no
network calls. Real NVD ingest would reuse this exact schema path.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Vulnerability


def parse_nvd_like(payload: dict[str, Any]) -> list[dict]:
    """Accepts an NVD-like structure: {"CVE_Items": [{cve, cpe, metrics...}]}
    or a simple {"vulnerabilities": [...]} list. Returns normalized dicts."""
    items = payload.get("CVE_Items") or payload.get("vulnerabilities") or []
    out = []
    for it in items:
        cve = it.get("cve", it)
        syn_id = cve.get("id") or cve.get("synthetic_id") or cve.get("CVE_data_id")
        if not syn_id:
            continue
        # Force a synthetic prefix so imported records are never mistaken for real CVEs.
        if not str(syn_id).upper().startswith("SYN-"):
            syn_id = f"SYN-{syn_id}"
        out.append({
            "synthetic_id": syn_id,
            "title": cve.get("title") or _first_desc(cve),
            "description": _first_desc(cve),
            "affected_cpe": cve.get("affected_cpe", "") or _first_cpe(cve),
            "affected_software": cve.get("affected_software", ""),
            "affected_version": cve.get("affected_version", ""),
            "affected_service": cve.get("affected_service", ""),
            "severity": float(cve.get("severity", 5.0)),
            "exploitability": float(cve.get("exploitability", 0.5)),
            "source": "nvd_import",
            "provenance": "offline-nvd-style-import (synthetic)",
        })
    return out


def _first_desc(cve: dict) -> str:
    d = cve.get("description")
    if isinstance(d, str):
        return d
    descs = cve.get("descriptions") or []
    if descs and isinstance(descs, list):
        return descs[0].get("value", "")
    return ""


def _first_cpe(cve: dict) -> str:
    cfg = cve.get("configurations") or {}
    try:
        return cfg["nodes"][0]["cpeMatch"][0]["criteria"]
    except Exception:
        return ""


def import_records(db: Session, records: list[dict]) -> dict[str, int]:
    created = 0
    updated = 0
    for rec in records:
        existing = db.scalar(select(Vulnerability).where(Vulnerability.synthetic_id == rec["synthetic_id"]))
        if existing:
            for k, v in rec.items():
                setattr(existing, k, v)
            updated += 1
        else:
            db.add(Vulnerability(**rec))
            created += 1
    db.commit()
    return {"created": created, "updated": updated, "total": created + updated}
