"""Deterministic unit tests for the abstract scoring engine."""
from app.services import scoring


def test_similarity_full_match():
    reqs = {"software": ["scadaview"], "services": ["http", "vnc"], "required_vuln_ids": ["syn-1"]}
    cfg = {"hardware": "", "software": [{"name": "ScadaView"}], "services": ["http", "vnc"], "cpe_refs": []}
    res = scoring.target_config_similarity(reqs, cfg, ["SYN-1"])
    assert 0.99 <= res.score <= 1.0
    assert res.model_version == scoring.MODEL_VERSION
    # component breakdown must be present and traceable
    names = {c.component for c in res.components}
    assert {"software", "services", "vuln_presence"}.issubset(names)


def test_similarity_no_match():
    reqs = {"software": ["nothinghere"], "services": ["xyz"]}
    cfg = {"hardware": "", "software": [{"name": "Windows"}], "services": ["smb"], "cpe_refs": []}
    res = scoring.target_config_similarity(reqs, cfg, [])
    assert res.score < 0.2


def test_similarity_is_deterministic():
    reqs = {"software": ["a", "b"], "services": ["s1"]}
    cfg = {"hardware": "", "software": [{"name": "a"}], "services": ["s1"], "cpe_refs": []}
    r1 = scoring.target_config_similarity(reqs, cfg, [])
    r2 = scoring.target_config_similarity(reqs, cfg, [])
    assert r1.score == r2.score


def test_per_attack_effect_product():
    reqs = {"services": ["http"]}
    cfg = {"hardware": "", "software": [], "services": ["http"], "cpe_refs": []}
    sim = scoring.target_config_similarity(reqs, cfg, [])
    eff = scoring.per_attack_effect(sim, reliability=0.5, vuln_applicability=0.5,
                                    target_node_id=1, capability_id=1)
    assert abs(eff.effect - sim.score * 0.5 * 0.5) < 1e-3  # effect is rounded to 4dp


def test_chain_rollup_chained_is_product():
    effects = [
        scoring.AttackEffect(1, 1, 0, 0, 0, 0.5, {}),
        scoring.AttackEffect(2, 2, 0, 0, 0, 0.5, {}),
    ]
    r = scoring.chain_rollup(effects, "chained")
    assert abs(r["coa_effect"] - 0.25) < 1e-9


def test_chain_rollup_single_is_or():
    effects = [
        scoring.AttackEffect(1, 1, 0, 0, 0, 0.5, {}),
        scoring.AttackEffect(2, 2, 0, 0, 0, 0.5, {}),
    ]
    r = scoring.chain_rollup(effects, "single")
    assert abs(r["coa_effect"] - 0.75) < 1e-9  # 1 - 0.5*0.5


def test_mission_impact_weighted_rollup():
    functions = [
        {"id": 1, "parent_id": None, "name": "Top", "weight": 1.0, "node_weights": []},
        {"id": 2, "parent_id": 1, "name": "Sub", "weight": 1.0,
         "node_weights": [{"node_id": 10, "weight": 1.0}]},
    ]
    impact = scoring.mission_impact({10: 0.8}, functions)
    assert abs(impact["compromise"] - 0.8) < 1e-9
    assert abs(impact["operational_status"] - 0.2) < 1e-9
    assert impact["model_version"] == scoring.MODEL_VERSION
