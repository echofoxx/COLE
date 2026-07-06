"""Unit tests for the deterministic run-comparison diff."""
from app.services.compare import compare_outputs


A = {
    "model_version": "scoring-1.0.0",
    "scores": {"operational_status": 0.65, "compromise": 0.35, "at_risk": 0.0, "coa_effect": 0.19},
    "attack_results": [
        {"target_node": {"id": 1, "name": "EWS"}, "capability": {"name": "Kit"}, "effect": 0.6},
        {"target_node": {"id": 2, "name": "HMI"}, "capability": {"name": "HMI Cap"}, "effect": 0.5},
    ],
    "node_effects": {"1": 0.6, "2": 0.5},
    "functional_analysis": [
        {"id": 10, "name": "Generate", "degradation": 0.4,
         "sub_functions": [{"id": 11, "name": "Boiler", "degradation": 0.5, "sub_functions": []}]}
    ],
}
B = {
    "model_version": "scoring-1.0.0",
    "scores": {"operational_status": 0.99, "compromise": 0.01, "at_risk": 0.07, "coa_effect": 0.07},
    "attack_results": [
        {"target_node": {"id": 2, "name": "HMI"}, "capability": {"name": "Collect"}, "effect": 0.07},
    ],
    "node_effects": {"2": 0.07},
    "functional_analysis": [
        {"id": 10, "name": "Generate", "degradation": 0.05,
         "sub_functions": [{"id": 11, "name": "Boiler", "degradation": 0.06, "sub_functions": []}]}
    ],
}


def test_score_deltas_and_headline():
    d = compare_outputs(A, B, {1: "EWS", 2: "HMI"})
    comp = next(s for s in d["score_deltas"] if s["metric"] == "compromise")
    assert comp["a"] == 0.35 and comp["b"] == 0.01
    assert comp["delta"] == -0.34
    # A has more compromise, so A degrades the mission more.
    assert comp["more_degradation"] == "a"
    assert "COA-A" in d["headline"]


def test_operational_status_direction_is_inverted():
    # Higher operational_status = less degradation; A is lower => A more degradation.
    d = compare_outputs(A, B, {})
    op = next(s for s in d["score_deltas"] if s["metric"] == "operational_status")
    assert op["more_degradation"] == "a"


def test_attack_status_only_a_only_b_both():
    d = compare_outputs(A, B, {1: "EWS", 2: "HMI"})
    by_target = {r["target_node_id"]: r for r in d["attack_deltas"]}
    assert by_target[1]["status"] == "only_a"      # EWS attacked only in A
    assert by_target[2]["status"] == "both"        # HMI in both
    assert by_target[2]["delta"] == round(0.07 - 0.5, 4)


def test_function_deltas_flatten_tree():
    d = compare_outputs(A, B, {})
    names = {f["name"]: f for f in d["function_deltas"]}
    assert "Generate" in names and "Boiler" in names
    assert names["Boiler"]["delta"] == round(0.06 - 0.5, 4)


def test_model_version_mismatch_flagged():
    b2 = dict(B, model_version="scoring-9.9.9")
    d = compare_outputs(A, b2, {})
    assert d["model_version_match"] is False
