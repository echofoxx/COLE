"""Course-of-action comparison: diff two immutable CalculationRuns.

Answers the commander's question — "did COA-A or COA-B degrade the mission
more?" — by diffing the top-line mission scores, per-target attack effects, and
per-function degradation between two runs. Pure/deterministic: it reads only the
stored output trees (plus node names for display), so a comparison of the same
two runs always yields the same result. Comparisons carry both model versions so
a mismatch is visible rather than silently averaged.
"""
from __future__ import annotations

from typing import Any

SCORE_KEYS = ["operational_status", "compromise", "at_risk", "coa_effect"]

# For operational_status, higher = better (less mission impact); for the others,
# higher = more effect. "winner" below is framed as *more mission degradation*.
HIGHER_IS_MORE_EFFECT = {
    "operational_status": False,
    "compromise": True,
    "at_risk": True,
    "coa_effect": True,
}


def _round(x: float) -> float:
    return round(float(x), 4)


def _flatten_functions(tree: list[dict]) -> dict[Any, dict]:
    """Flatten a functional_analysis tree to {key: {name, degradation}} keyed by
    function id (falls back to name when ids are absent)."""
    out: dict[Any, dict] = {}

    def walk(nodes: list[dict]):
        for n in nodes or []:
            key = n.get("id", n.get("name"))
            out[key] = {"name": n.get("name"), "degradation": n.get("degradation", 0.0)}
            walk(n.get("sub_functions", []))

    walk(tree)
    return out


def compare_outputs(a_out: dict, b_out: dict, node_names: dict[int, str]) -> dict:
    a_scores = a_out.get("scores", {})
    b_scores = b_out.get("scores", {})

    score_deltas = []
    for k in SCORE_KEYS:
        av, bv = float(a_scores.get(k, 0.0)), float(b_scores.get(k, 0.0))
        delta = _round(bv - av)
        if abs(delta) < 1e-9:
            winner = "tie"
        else:
            b_more = (bv > av) if HIGHER_IS_MORE_EFFECT[k] else (bv < av)
            winner = "b" if b_more else "a"
        score_deltas.append({"metric": k, "a": _round(av), "b": _round(bv),
                             "delta": delta, "more_degradation": winner})

    # Per-target attack effects (max effect on each target within a run).
    def target_effects(out: dict) -> dict[int, dict]:
        m: dict[int, dict] = {}
        for ar in out.get("attack_results", []):
            tid = ar["target_node"]["id"]
            cur = m.get(tid)
            if cur is None or ar["effect"] > cur["effect"]:
                m[tid] = {"effect": ar["effect"], "capability": ar["capability"]["name"],
                          "name": ar["target_node"]["name"]}
        return m

    a_te, b_te = target_effects(a_out), target_effects(b_out)
    attack_deltas = []
    for tid in sorted(set(a_te) | set(b_te)):
        ae, be = a_te.get(tid), b_te.get(tid)
        name = (ae or be)["name"] if (ae or be) else node_names.get(tid, f"#{tid}")
        aeff = ae["effect"] if ae else None
        beff = be["effect"] if be else None
        status = "both" if ae and be else ("only_a" if ae else "only_b")
        delta = _round((beff or 0.0) - (aeff or 0.0)) if status == "both" else None
        attack_deltas.append({
            "target_node_id": tid, "target_node_name": name, "status": status,
            "a_effect": aeff, "b_effect": beff, "delta": delta,
            "a_capability": ae["capability"] if ae else None,
            "b_capability": be["capability"] if be else None,
        })

    # Per-node modeled effect deltas.
    a_ne = {int(k): float(v) for k, v in (a_out.get("node_effects", {}) or {}).items()}
    b_ne = {int(k): float(v) for k, v in (b_out.get("node_effects", {}) or {}).items()}
    node_effect_deltas = []
    for nid in sorted(set(a_ne) | set(b_ne)):
        av, bv = a_ne.get(nid, 0.0), b_ne.get(nid, 0.0)
        node_effect_deltas.append({"node_id": nid, "name": node_names.get(nid, f"#{nid}"),
                                   "a": _round(av), "b": _round(bv), "delta": _round(bv - av)})

    # Per-function degradation deltas.
    a_fn = _flatten_functions(a_out.get("functional_analysis", []))
    b_fn = _flatten_functions(b_out.get("functional_analysis", []))
    function_deltas = []
    for key in list(a_fn) + [k for k in b_fn if k not in a_fn]:
        af, bf = a_fn.get(key), b_fn.get(key)
        name = (af or bf)["name"]
        av = af["degradation"] if af else 0.0
        bv = bf["degradation"] if bf else 0.0
        function_deltas.append({"name": name, "a": _round(av), "b": _round(bv),
                               "delta": _round(bv - av)})

    # Overall headline: which COA degrades the mission more (by compromise).
    comp = next(s for s in score_deltas if s["metric"] == "compromise")
    if comp["more_degradation"] == "tie":
        headline = "COAs are equivalent on mission compromise"
    else:
        headline = (
            f"COA-{comp['more_degradation'].upper()} degrades the mission more "
            f"(compromise {comp['a']} vs {comp['b']})"
        )

    return {
        "model_versions": {"a": a_out.get("model_version"), "b": b_out.get("model_version")},
        "model_version_match": a_out.get("model_version") == b_out.get("model_version"),
        "headline": headline,
        "score_deltas": score_deltas,
        "attack_deltas": attack_deltas,
        "node_effect_deltas": node_effect_deltas,
        "function_deltas": function_deltas,
        "assumptions": "Diff of two immutable CalculationRuns over synthetic metadata. NOT ACCREDITED.",
    }
