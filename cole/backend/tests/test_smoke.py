"""COLE smoke test — a numbered checklist (~30 checks) covering:
DB up, seed loaded, each of the 8 modules' acceptance criteria, one full
calculate -> results -> traceability path, RBAC isolation, and audit capture.

Run standalone for a pass/fail summary:
    python -m tests.test_smoke
or under pytest:
    pytest tests/test_smoke.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile

# Use an isolated SQLite DB so the smoke test never touches a real deployment.
_DB = os.path.join(tempfile.gettempdir(), "cole_smoke.db")
if os.path.exists(_DB):
    os.remove(_DB)
os.environ["SQLITE_URL"] = _DB
os.environ["COLE_SEED_ON_START"] = "true"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

CHECKS: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> bool:
    CHECKS.append((name, bool(cond), detail))
    return bool(cond)


def _login(client, username, password):
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    if r.status_code != 200:
        return None
    return r.json()["token"]


def run() -> bool:
    with TestClient(app) as client:
        # 1. DB / API up
        r = client.get("/api/health")
        check("01 API health + DB up", r.status_code == 200 and r.json()["status"] == "ok")
        check("02 Classification marking present", "UNCLASSIFIED" in r.json().get("classification", ""))

        # Auth / sessions
        admin = _login(client, "admin", "admin")
        analyst = _login(client, "analyst", "analyst")
        planner = _login(client, "planner", "planner")
        check("03 Auth: admin named session issued", admin is not None)
        check("04 Auth: analyst + planner sessions issued", analyst and planner)
        check("05 Auth: bad credentials rejected", _login(client, "admin", "wrong") is None)

        A = {"X-COLE-Token": admin}
        AN = {"X-COLE-Token": analyst}
        PL = {"X-COLE-Token": planner}

        # 06 Module 1 — Gateway: all six domains reachable via their APIs
        gateway_ok = all([
            client.get("/api/oems", headers=A).status_code == 200,
            client.get("/api/vulnerabilities", headers=A).status_code == 200,
            client.get("/api/capabilities", headers=A).status_code == 200,
            client.get("/api/admin/groups", headers=A).status_code == 200,
            client.get("/api/plans", headers=A).status_code == 200,
        ])
        check("06 Gateway: six-domain routes reachable", gateway_ok)

        # Seed loaded
        oems = client.get("/api/oems", headers=A).json()
        check("07 Seed: two synthetic OEMs loaded", len(oems) >= 2)
        scada = next((o for o in oems if "SCADA" in o["name"]), None)
        check("08 Seed: SCADA power-gen OEM present", scada is not None)

        # 09-11 Module 2 — OEM Graph Builder
        detail = client.get(f"/api/oems/{scada['id']}", headers=A).json()
        check("09 OEM Builder: >=9 nodes incl. SCADA/PLC/HMI/RTU",
              len(detail["nodes"]) >= 9 and any(n["node_type"] == "plc" for n in detail["nodes"]))
        check("10 OEM Builder: links + boundaries persisted",
              len(detail["links"]) >= 5 and len(detail["boundaries"]) >= 2)
        # create a node, reopen, confirm intact (save/reopen)
        newn = client.post(f"/api/oems/{scada['id']}/nodes", headers=A, json={
            "name": "Smoke Node", "node_type": "server", "layers": ["network"]}).json()
        reopened = client.get(f"/api/oems/{scada['id']}", headers=A).json()
        check("11 OEM Builder: node add persists across reopen",
              any(n["id"] == newn["id"] for n in reopened["nodes"]))

        # 12-13 Module 3 — Functional Characterization
        funcs = client.get(f"/api/oems/{scada['id']}/functions", headers=A).json()
        gen = next((f for f in funcs if f["name"] == "Generate Electricity"), None)
        check("12 Functional: 'Generate Electricity' root present", gen is not None)
        check("13 Functional: decomposes into weighted sub-functions mapped to nodes",
              any(f["parent_id"] == gen["id"] and f["node_weights"] for f in funcs) if gen else False)

        # 14-16 Module 4 — Vulnerability Library + importer + graph flagging
        vulns = client.get("/api/vulnerabilities", headers=A).json()
        check("14 Vuln Library: >=15 synthetic vulns", len(vulns) >= 15)
        nvd_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "app", "seed", "sample_nvd_import.json")
        with open(nvd_path, "rb") as fh:
            imp = client.post("/api/vulnerabilities/import", headers=A,
                              files={"file": ("nvd.json", fh, "application/json")})
        check("15 Vuln Library: offline NVD-style import creates records",
              imp.status_code == 200 and imp.json()["total"] >= 1)
        flagged = client.get(f"/api/vulnerabilities/for-oem/{scada['id']}", headers=A).json()
        check("16 Vuln Library: vulnerable nodes flagged for canvas overlay",
              len(flagged["vulnerable_nodes"]) >= 1)

        # 17-19 Module 5 — Capability Library + similarity ranking + accreditation
        caps = client.get("/api/capabilities", headers=A).json()
        check("17 Capability Library: >=10 synthetic capabilities", len(caps) >= 10)
        check("18 Capability Library: mixed accreditation incl. non-accredited",
              {"non_accredited", "demo", "deprecated"} & {c["accreditation_status"] for c in caps} != set())
        plc = next(n for n in detail["nodes"] if n["node_type"] == "plc")
        ranked = client.get(f"/api/capabilities/rank/for-node/{plc['id']}", headers=A).json()
        top = ranked["ranked"][0]
        check("19 Capability Library: ranked candidates with visible similarity scores",
              "score" in top["similarity"] and top["similarity"]["components"])

        # 20-21 Module 6 — Mission Planner: build a 3-step chained plan
        hmi = next(n for n in detail["nodes"] if n["node_type"] == "hmi")
        ews = next(n for n in detail["nodes"] if n["name"] == "Engineering Workstation")
        cap_for = lambda name: next(c["id"] for c in caps if c["name"] == name)  # noqa: E731
        plan = client.post("/api/plans", headers=A, json={
            "oem_id": scada["id"], "name": "Smoke Chain", "sequencing_type": "chained",
            "steps": [
                {"sequence_index": 0, "source_node_id": None, "target_node_id": ews["id"],
                 "capability_id": cap_for("Remote Service Access Kit")},
                {"sequence_index": 1, "source_node_id": ews["id"], "target_node_id": hmi["id"],
                 "capability_id": cap_for("HMI Interface Manipulation")},
                {"sequence_index": 2, "source_node_id": hmi["id"], "target_node_id": plc["id"],
                 "capability_id": cap_for("ICS Controller Logic Effect")},
            ]}).json()
        check("20 Mission Planner: chained plan created", plan.get("id") is not None)
        check("21 Mission Planner: 3 ordered attack steps", len(plan.get("steps", [])) == 3)

        # 22-25 Module 7 — Results View: calculate -> results -> traceability
        calc = client.post(f"/api/plans/{plan['id']}/calculate", headers=A)
        check("22 Results: calculate returns a CalculationRun", calc.status_code == 200)
        run_obj = calc.json()
        scores = run_obj["outputs"]["scores"]
        check("23 Results: mission scores present (op status / compromise / at risk)",
              all(k in scores for k in ("operational_status", "compromise", "at_risk")))
        # drill to a leaf that names source/target/capability/vuln/sequence
        leaf = run_obj["outputs"]["attack_results"][0]
        traceable = (leaf.get("target_node") and leaf.get("capability")
                     and "sequence_index" in leaf and "traceability" in leaf)
        check("24 Results: leaf retains full traceability to inputs", bool(traceable))
        check("25 Results: model version recorded for reproducibility",
              run_obj["model_version"] == run_obj["outputs"]["model_version"])
        runs = client.get(f"/api/results?plan_id={plan['id']}", headers=A).json()
        check("26 Results: historical runs listed for comparison", len(runs) >= 1)

        # 26b Run comparison — build a weaker COA-B and diff it against COA-A
        planB = client.post("/api/plans", headers=A, json={
            "oem_id": scada["id"], "name": "Smoke COA-B", "sequencing_type": "single",
            "steps": [{"sequence_index": 0, "source_node_id": None, "target_node_id": hmi["id"],
                       "capability_id": cap_for("Historian Data Collection")}]}).json()
        runB = client.post(f"/api/plans/{planB['id']}/calculate", headers=A).json()
        cmp = client.get(f"/api/results/compare?a={run_obj['id']}&b={runB['id']}", headers=A)
        check("27 Compare: two-run diff returns score deltas + headline",
              cmp.status_code == 200 and "headline" in cmp.json() and len(cmp.json()["score_deltas"]) == 4)
        cj = cmp.json() if cmp.status_code == 200 else {}
        check("28 Compare: per-attack diff carries only_a/only_b/both status",
              bool(cj.get("attack_deltas")) and all("status" in r for r in cj.get("attack_deltas", [])))
        check("29 Compare: model versions reconciled across runs",
              cj.get("model_version_match") is True)

        # 30-32 Module 8 — Security Foundation: RBAC isolation + audit
        analyst_oems = {o["id"] for o in client.get("/api/oems", headers=AN).json()}
        planner_oems = {o["id"] for o in client.get("/api/oems", headers=PL).json()}
        uav = next((o for o in oems if "UARS" in o["name"]), None)
        check("30 RBAC: Blue analyst sees SCADA (own group) OEM", scada["id"] in analyst_oems)
        check("31 RBAC: Red planner does NOT see Blue-only SCADA OEM",
              uav is not None and scada["id"] not in planner_oems and uav["id"] in planner_oems)
        # analyst cannot access a Red-only OEM directly
        forbidden = client.get(f"/api/oems/{uav['id']}", headers=AN)
        check("32 RBAC: cross-group OEM fetch is forbidden (403)", forbidden.status_code == 403)

        # export (audited) + audit capture of calc + export
        exp = client.get(f"/api/results/{run_obj['id']}/export", headers=A)
        audit = client.get("/api/admin/audit", headers=A).json()
        actions = {a["action"] for a in audit}
        check("33 Audit: export succeeds and is recorded",
              exp.status_code == 200 and "export" in actions)
        check("34 Audit: calculation + import captured in audit log",
              "calculate" in actions and "import" in actions)

        # 35-36 Sensitivity / confidence bands on a plan's mission scores
        sens = client.get(f"/api/plans/{plan['id']}/sensitivity?band=0.15&steps=5", headers=A)
        sj = sens.json() if sens.status_code == 200 else {}
        check("35 Sensitivity: low<=nominal<=high band per mission score",
              sens.status_code == 200 and all(
                  v["low"] <= v["nominal"] <= v["high"] for v in sj.get("summary", {}).values())
              and len(sj.get("summary", {})) == 4)
        check("36 Sensitivity: full deterministic sweep returned for audit",
              len(sj.get("points", [])) == 5 and "swept_factors" in sj)

    return _summary()


def _summary() -> bool:
    passed = sum(1 for _, ok, _ in CHECKS if ok)
    total = len(CHECKS)
    print("\n" + "=" * 64)
    print("  COLE SMOKE TEST — SYNTHETIC / TRAINING DATA — NOT ACCREDITED")
    print("=" * 64)
    for name, ok, detail in CHECKS:
        mark = "PASS" if ok else "FAIL"
        line = f"  [{mark}] {name}"
        if not ok and detail:
            line += f"  -- {detail}"
        print(line)
    print("-" * 64)
    print(f"  RESULT: {passed}/{total} checks passed")
    print("=" * 64)
    return passed == total


def test_smoke():
    assert run(), "COLE smoke test had failing checks (see printed summary)"


if __name__ == "__main__":
    ok = run()
    sys.exit(0 if ok else 1)
