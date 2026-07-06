"""COLE scoring / effects engine.

THIS IS AN ABSTRACT, DETERMINISTIC, EXPLAINABLE MODEL over synthetic catalog
metadata. It is *not* a real exploit-to-target matcher, and it does not execute,
simulate, or reference any real exploit code, payload, or capability performance
data. It is a similarity/rollup function whose only inputs are metadata records
(nodes, target configurations, capability requirements, vulnerability metadata,
functional weights). Every number it emits is traceable back to those inputs and
tagged with the model version that produced it — that traceability is the point
of the tool.

Model version is bumped whenever the math changes so historical CalculationRuns
remain reproducible and comparable.

Pipeline
--------
1. target_config_similarity(capability, node)   -> 0..1 with per-component breakdown
2. per_attack_effect(similarity, reliability, vuln_applicability) -> 0..1
3. chain_rollup(steps)                            -> course-of-action effect
4. mission_impact(node_effects, functions)        -> Operational Status / Compromise / At Risk
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

MODEL_VERSION = "scoring-1.0.0"

# Relative weights of each target-configuration component in the similarity score.
COMPONENT_WEIGHTS = {
    "hardware": 0.15,
    "software": 0.30,
    "services": 0.20,
    "cpe": 0.20,
    "vuln_presence": 0.15,
}


def _norm(s: str) -> str:
    return str(s).strip().lower()


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


@dataclass
class ComponentScore:
    component: str
    weight: float
    raw: float          # 0..1 unweighted overlap
    contribution: float  # weight * raw
    matched: list[str] = field(default_factory=list)
    required: list[str] = field(default_factory=list)


@dataclass
class SimilarityResult:
    score: float
    components: list[ComponentScore]
    model_version: str = MODEL_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 4),
            "model_version": self.model_version,
            "components": [asdict(c) for c in self.components],
        }


def target_config_similarity(capability_reqs: dict, node_config: dict, node_vuln_ids: list[str]) -> SimilarityResult:
    """Overlap between a capability's target_config_requirements and a node's
    TargetConfiguration (hardware / software / services / CPE + vuln presence).

    Returns a 0..1 score plus a component-by-component breakdown so the UI can
    show exactly why a capability ranked where it did.
    """
    reqs = capability_reqs or {}
    components: list[ComponentScore] = []

    # hardware — token overlap on a single string field.
    req_hw = {_norm(x) for x in _as_list(reqs.get("hardware"))}
    node_hw = {_norm(node_config.get("hardware", ""))} if node_config.get("hardware") else set()
    node_hw = {t for t in node_hw if t}
    hw_raw = _jaccard(req_hw, node_hw) if req_hw else 0.0
    components.append(_component("hardware", hw_raw, sorted(req_hw & node_hw), sorted(req_hw)))

    # software — match on name (and version when specified).
    req_sw = {_norm(x) for x in _as_list(reqs.get("software"))}
    node_sw = set()
    for item in node_config.get("software", []) or []:
        if isinstance(item, dict):
            node_sw.add(_norm(item.get("name", "")))
            if item.get("version"):
                node_sw.add(_norm(f"{item.get('name','')} {item.get('version','')}"))
        else:
            node_sw.add(_norm(item))
    node_sw = {t for t in node_sw if t}
    sw_raw = _coverage(req_sw, node_sw)
    components.append(_component("software", sw_raw, sorted(req_sw & node_sw), sorted(req_sw)))

    # services
    req_sv = {_norm(x) for x in _as_list(reqs.get("services"))}
    node_sv = {_norm(x) for x in (node_config.get("services", []) or [])}
    sv_raw = _coverage(req_sv, node_sv)
    components.append(_component("services", sv_raw, sorted(req_sv & node_sv), sorted(req_sv)))

    # cpe
    req_cpe = {_norm(x) for x in _as_list(reqs.get("cpe"))}
    node_cpe = {_norm(x) for x in (node_config.get("cpe_refs", []) or [])}
    cpe_raw = _coverage(req_cpe, node_cpe)
    components.append(_component("cpe", cpe_raw, sorted(req_cpe & node_cpe), sorted(req_cpe)))

    # vuln presence — does the node carry a vulnerability the capability wants present?
    req_vuln = {_norm(x) for x in _as_list(reqs.get("required_vuln_ids"))}
    node_vulns = {_norm(x) for x in (node_vuln_ids or [])}
    if req_vuln:
        vuln_raw = _coverage(req_vuln, node_vulns)
    else:
        # No specific vuln required: presence of *any* vuln gives partial credit.
        vuln_raw = 0.5 if node_vulns else 0.0
    components.append(_component("vuln_presence", vuln_raw, sorted(req_vuln & node_vulns), sorted(req_vuln)))

    # Only components the capability actually specifies (plus vuln_presence) count
    # toward the normalized denominator, so an unspecified field never penalizes.
    active = [c for c in components if c.required or c.component == "vuln_presence"]
    total_weight = sum(c.weight for c in active) or 1.0
    score = sum(c.contribution for c in active) / total_weight
    return SimilarityResult(score=max(0.0, min(1.0, score)), components=components)


def _component(name: str, raw: float, matched: list[str], required: list[str]) -> ComponentScore:
    w = COMPONENT_WEIGHTS[name]
    return ComponentScore(component=name, weight=w, raw=round(raw, 4),
                          contribution=round(w * raw, 4), matched=matched, required=required)


def _as_list(v) -> list:
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def _coverage(required: set[str], available: set[str]) -> float:
    """Fraction of the capability's *required* items present on the node."""
    if not required:
        return 0.0
    return len(required & available) / len(required)


@dataclass
class AttackEffect:
    target_node_id: int
    capability_id: int
    similarity: float
    reliability: float
    vuln_applicability: float
    effect: float
    breakdown: dict[str, Any]
    model_version: str = MODEL_VERSION


def per_attack_effect(similarity: SimilarityResult, reliability: float,
                      vuln_applicability: float, target_node_id: int,
                      capability_id: int) -> AttackEffect:
    """Per-step effect estimate = similarity x reliability x vuln applicability.

    All three factors are 0..1, so the product is 0..1 and interpretable as a
    modeled probability-of-effect for the step.
    """
    sim = similarity.score
    rel = _clamp(reliability)
    va = _clamp(vuln_applicability)
    effect = sim * rel * va
    return AttackEffect(
        target_node_id=target_node_id,
        capability_id=capability_id,
        similarity=round(sim, 4),
        reliability=round(rel, 4),
        vuln_applicability=round(va, 4),
        effect=round(effect, 4),
        breakdown={
            "formula": "effect = similarity * reliability * vuln_applicability",
            "similarity": similarity.to_dict(),
            "reliability": round(rel, 4),
            "vuln_applicability": round(va, 4),
        },
    )


def chain_rollup(step_effects: list[AttackEffect], sequencing_type: str) -> dict[str, Any]:
    """Aggregate sequenced steps into a course-of-action effect.

    single  : each step is independent; COA effect = 1 - prod(1 - e_i)
              (probability at least one step achieves its effect).
    chained : an exchange-chain where each step depends on the prior succeeding;
              COA effect = prod(e_i) (all links must hold). This is deliberately
              simple and inspectable — the running product is returned per step.
    """
    effects = [s.effect for s in step_effects]
    per_step = []
    if sequencing_type == "chained":
        running = 1.0
        for i, e in enumerate(effects):
            running *= e
            per_step.append({"index": i, "step_effect": round(e, 4), "cumulative": round(running, 4)})
        coa = round(running, 4)
        method = "chained: coa = product(step_effects)"
    else:
        running = 1.0
        for i, e in enumerate(effects):
            running *= (1 - e)
            per_step.append({"index": i, "step_effect": round(e, 4),
                             "cumulative_at_least_one": round(1 - running, 4)})
        coa = round(1 - running, 4)
        method = "single: coa = 1 - product(1 - step_effect)"
    return {
        "sequencing_type": sequencing_type,
        "method": method,
        "coa_effect": coa,
        "per_step": per_step,
        "model_version": MODEL_VERSION,
    }


def mission_impact(node_effects: dict[int, float], functions: list[dict]) -> dict[str, Any]:
    """Propagate per-node effects up the functional model via function weights.

    Each function's degradation is the weighted mean of its supporting nodes'
    effects (recursing into sub-functions). We then roll functions up to three
    top-line mission scores:

      compromise         = weighted mean degradation across top-level functions
      at_risk            = weighted mean of node effects that are non-zero but
                           below the compromise threshold (0.5) — modeled exposure
      operational_status = 1 - compromise  (headroom the mission retains)

    Returns the top-line scores plus a per-function tree with traceability.
    """
    by_id = {f["id"]: f for f in functions}
    children: dict[int | None, list[dict]] = {}
    for f in functions:
        children.setdefault(f.get("parent_id"), []).append(f)

    def eval_function(f: dict) -> dict:
        contribs = []
        # direct supporting nodes
        for nw in f.get("node_weights", []) or []:
            nid = nw.get("node_id")
            w = float(nw.get("weight", 1.0))
            eff = float(node_effects.get(nid, 0.0))
            contribs.append({"kind": "node", "node_id": nid, "weight": w, "effect": eff})
        # sub-functions
        sub_results = []
        for child in children.get(f["id"], []):
            cr = eval_function(child)
            sub_results.append(cr)
            contribs.append({"kind": "function", "function_id": child["id"],
                             "weight": float(child.get("weight", 1.0)), "effect": cr["degradation"]})
        total_w = sum(c["weight"] for c in contribs) or 1.0
        degradation = sum(c["weight"] * c["effect"] for c in contribs) / total_w
        return {
            "id": f["id"],
            "name": f["name"],
            "weight": float(f.get("weight", 1.0)),
            "degradation": round(degradation, 4),
            "contributions": contribs,
            "sub_functions": sub_results,
        }

    top = [eval_function(f) for f in children.get(None, [])]
    tw = sum(t["weight"] for t in top) or 1.0
    compromise = sum(t["weight"] * t["degradation"] for t in top) / tw if top else 0.0

    at_risk_vals = [e for e in node_effects.values() if 0.0 < e < 0.5]
    at_risk = sum(at_risk_vals) / len(at_risk_vals) if at_risk_vals else 0.0

    return {
        "model_version": MODEL_VERSION,
        "operational_status": round(1 - compromise, 4),
        "compromise": round(compromise, 4),
        "at_risk": round(at_risk, 4),
        "functional_tree": top,
        "assumptions": (
            "Abstract weighted-rollup model over synthetic metadata. Node effects "
            "are modeled probabilities-of-effect, not observed outcomes. Compromise "
            "threshold = 0.5. NOT ACCREDITED."
        ),
    }


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, float(v)))
