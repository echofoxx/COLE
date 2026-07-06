"""Bridges the abstract scoring engine to persisted OEM/plan data and produces
an immutable, fully-traceable CalculationRun.

Every leaf in the result tree names the source/target/capability/vuln/sequence
and the effects-model version that produced it.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    Capability,
    CalculationRun,
    MissionFunction,
    MissionPlan,
    Node,
    User,
    Vulnerability,
)
from . import scoring


def node_target_config(node: Node) -> dict:
    return {
        "hardware": node.hardware,
        "software": node.software or [],
        "services": node.services or [],
        "cpe_refs": node.cpe_refs or [],
    }


def matching_vulns_for_node(db: Session, node: Node) -> list[Vulnerability]:
    """Synthetic vuln applicability: a vuln applies to a node when its affected
    software/service/CPE metadata overlaps the node's config."""
    vulns = list(db.scalars(select(Vulnerability)))
    node_sw = {(s.get("name", "") if isinstance(s, dict) else str(s)).lower()
               for s in (node.software or [])}
    node_sv = {str(s).lower() for s in (node.services or [])}
    node_cpe = {str(c).lower() for c in (node.cpe_refs or [])}
    out = []
    for v in vulns:
        if v.affected_software and v.affected_software.lower() in node_sw:
            out.append(v)
        elif v.affected_service and v.affected_service.lower() in node_sv:
            out.append(v)
        elif v.affected_cpe and v.affected_cpe.lower() in node_cpe:
            out.append(v)
    return out


def rank_capabilities_for_node(db: Session, node: Node) -> list[dict]:
    """Target-config similarity ranking of all capabilities against one node."""
    caps = list(db.scalars(select(Capability)))
    vuln_ids = [v.synthetic_id for v in matching_vulns_for_node(db, node)]
    cfg = node_target_config(node)
    ranked = []
    for cap in caps:
        sim = scoring.target_config_similarity(cap.target_config_requirements, cfg, vuln_ids)
        ranked.append({
            "capability_id": cap.id,
            "name": cap.name,
            "effect_type": cap.effect_type,
            "technique_tags": cap.technique_tags,
            "reliability": cap.reliability,
            "accreditation_status": cap.accreditation_status,
            "expected_effect": cap.expected_effect,
            "prerequisites": cap.prerequisites,
            "similarity": sim.to_dict(),
        })
    ranked.sort(key=lambda r: r["similarity"]["score"], reverse=True)
    return ranked


def _vuln_applicability(db: Session, node: Node, cap: Capability) -> tuple[float, list[str]]:
    matched = matching_vulns_for_node(db, node)
    if not matched:
        # No known vuln: model gives a low baseline so an attack is not impossible
        # but is clearly discounted. Traceable to "no matching vuln".
        return 0.35, []
    # Applicability scales with the strongest matching vuln's exploitability.
    best = max(matched, key=lambda v: v.exploitability)
    return round(0.5 + 0.5 * best.exploitability, 4), [v.synthetic_id for v in matched]


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def compute_outputs(db: Session, plan: MissionPlan,
                    reliability_offset: float = 0.0,
                    applicability_offset: float = 0.0) -> dict[str, Any]:
    """Compute the full result tree for a plan without persisting it.

    ``reliability_offset`` / ``applicability_offset`` shift the two uncertain
    factors (capability reliability and vuln applicability) before clamping to
    0..1. With both offsets at 0 this reproduces the nominal calculation; the
    sensitivity sweep calls it with non-zero offsets to bracket the scores.
    """
    steps = plan.steps
    node_map = {n.id: n for n in plan.oem.nodes}
    cap_map = {c.id: c for c in db.scalars(select(Capability))}

    step_effects: list[scoring.AttackEffect] = []
    step_trace: list[dict[str, Any]] = []
    node_effects: dict[int, float] = {}

    for step in steps:
        target = node_map.get(step.target_node_id)
        source = node_map.get(step.source_node_id) if step.source_node_id else None
        cap = cap_map.get(step.capability_id)
        if target is None or cap is None:
            continue
        cfg = node_target_config(target)
        vuln_ids = [v.synthetic_id for v in matching_vulns_for_node(db, target)]
        sim = scoring.target_config_similarity(cap.target_config_requirements, cfg, vuln_ids)
        va, applied_vulns = _vuln_applicability(db, target, cap)
        rel = _clamp(cap.reliability + reliability_offset)
        va_adj = _clamp(va + applicability_offset)
        eff = scoring.per_attack_effect(sim, rel, va_adj, target.id, cap.id)
        step_effects.append(eff)
        node_effects[target.id] = max(node_effects.get(target.id, 0.0), eff.effect)

        step_trace.append({
            "sequence_index": step.sequence_index,
            "source_node": {"id": source.id, "name": source.name} if source else None,
            "target_node": {"id": target.id, "name": target.name, "type": target.node_type},
            "capability": {
                "id": cap.id, "name": cap.name, "effect_type": cap.effect_type,
                "technique_tags": cap.technique_tags,
                "accreditation_status": cap.accreditation_status,
                "reliability": cap.reliability,
            },
            "applied_vulnerabilities": applied_vulns,
            "effect": eff.effect,
            "traceability": eff.breakdown,
        })

    rollup = scoring.chain_rollup(step_effects, plan.sequencing_type)

    functions = [
        {
            "id": f.id, "parent_id": f.parent_id, "name": f.name,
            "weight": f.weight, "node_weights": f.node_weights or [],
        }
        for f in db.scalars(select(MissionFunction).where(MissionFunction.oem_id == plan.oem_id))
    ]
    impact = scoring.mission_impact(node_effects, functions)

    return {
        "model_version": scoring.MODEL_VERSION,
        "scores": {
            "operational_status": impact["operational_status"],
            "compromise": impact["compromise"],
            "at_risk": impact["at_risk"],
            "coa_effect": rollup["coa_effect"],
        },
        "attack_results": step_trace,
        "chain_rollup": rollup,
        "functional_analysis": impact["functional_tree"],
        "node_effects": node_effects,
        "effects_model": plan.effects_model,
        "assumptions": impact["assumptions"],
    }


def run_calculation(db: Session, plan: MissionPlan, user: User | None) -> CalculationRun:
    outputs = compute_outputs(db, plan)

    snapshot = {
        "oem": {"id": plan.oem.id, "name": plan.oem.name, "version": plan.oem.version},
        "plan": {"id": plan.id, "name": plan.name, "sequencing_type": plan.sequencing_type,
                 "steps": [{"seq": s.sequence_index, "source": s.source_node_id,
                            "target": s.target_node_id, "capability": s.capability_id} for s in plan.steps]},
    }

    run = CalculationRun(
        plan_id=plan.id,
        oem_id=plan.oem_id,
        model_version=scoring.MODEL_VERSION,
        assumptions=outputs["assumptions"],
        input_snapshot=snapshot,
        outputs=outputs,
        user_id=user.id if user else None,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run
