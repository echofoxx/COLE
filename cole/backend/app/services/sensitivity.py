"""Sensitivity analysis / confidence bands.

The nominal calculation reports a single point estimate per mission score. The
two most uncertain inputs are capability **reliability** and modeled **vuln
applicability**. This module sweeps a symmetric offset applied to both across a
band (default ±0.15) and recomputes the full pipeline at each grid point, turning
each point estimate into a low–nominal–high range.

Deterministic and inspectable: it is a fixed grid sweep (not random Monte-Carlo),
so the same plan + band always yields the same bands, and every point in the
sweep is returned so the range is auditable rather than a black box.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..models import MissionPlan
from . import scoring
from .calculate import compute_outputs

SCORE_KEYS = ["operational_status", "compromise", "at_risk", "coa_effect"]


def run_sensitivity(db: Session, plan: MissionPlan, band: float = 0.15, steps: int = 5) -> dict[str, Any]:
    band = max(0.0, min(1.0, float(band)))
    steps = max(3, min(11, int(steps)))

    offsets = _linspace(-band, band, steps)
    points = []
    for off in offsets:
        out = compute_outputs(db, plan, reliability_offset=off, applicability_offset=off)
        points.append({"offset": round(off, 4), "scores": out["scores"]})

    summary = {}
    for k in SCORE_KEYS:
        vals = [p["scores"][k] for p in points]
        nominal = next(p["scores"][k] for p in points if abs(p["offset"]) < 1e-9)
        summary[k] = {
            "low": round(min(vals), 4),
            "nominal": round(nominal, 4),
            "high": round(max(vals), 4),
            "spread": round(max(vals) - min(vals), 4),
        }

    return {
        "model_version": scoring.MODEL_VERSION,
        "band": band,
        "steps": steps,
        "swept_factors": ["capability.reliability", "vuln_applicability"],
        "summary": summary,
        "points": points,
        "assumptions": (
            f"Deterministic ±{band} grid sweep ({steps} points) over capability "
            "reliability and modeled vuln applicability. Bands are modeled ranges "
            "over synthetic metadata, not statistical confidence intervals. NOT ACCREDITED."
        ),
    }


def _linspace(lo: float, hi: float, n: int) -> list[float]:
    if n <= 1:
        return [0.0]
    step = (hi - lo) / (n - 1)
    vals = [lo + step * i for i in range(n)]
    # Guarantee an exact 0.0 midpoint so "nominal" is always present.
    mid = n // 2
    if n % 2 == 1:
        vals[mid] = 0.0
    return vals
