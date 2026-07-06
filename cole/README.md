# COLE — Cyberspace Operations Lethality & Effectiveness

**UNCLASSIFIED prototype · v0.1.0**
**SYNTHETIC / TRAINING DATA — NOT ACCREDITED**

## BLUF

COLE is a commander decision-support **prototype** for cyberspace operations
planning. An analyst characterizes a network (OEM), assesses its vulnerabilities,
plans modeled attack courses of action (COAs) against it, and reads back
**mission-impact scores with full drill-down and traceability** — every score
traces to the exact metadata inputs and the model version that produced it.

This is an **unclassified prototype built entirely on synthetic/demo data**. It
contains **no real exploit code, no real payloads, no real target intelligence,
and no real capability performance data**. Capabilities and vulnerabilities are
**catalog metadata**, and the scoring engine is an **abstract, deterministic,
explainable model** over that metadata — a similarity/rollup function, not a real
exploit-to-target matcher.

## Quickstart — `docker compose up`

```bash
cd cole
docker compose up --build
```

- Web UI: http://localhost:5173
- API + docs: http://localhost:8000/api/health · http://localhost:8000/docs
- Optional Redis job scaffolding: `docker compose --profile queue up`

Demo users (created by the seed loader):

| user | password | permissions | groups |
|------|----------|-------------|--------|
| `admin` | `admin` | everything incl. `manage_groups` | Blue Cell, Red Cell |
| `analyst` | `analyst` | view/edit/calculate/export/import | Blue Cell |
| `planner` | `planner` | view/edit/calculate | Red Cell |

## Run without Docker (dev / air-gapped single file)

Backend (SQLite fallback — no Postgres, no network):

```bash
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install fastapi "uvicorn[standard]" "sqlalchemy>=2.0" "pydantic>=2.6" \
    pydantic-settings passlib python-multipart
export SQLITE_URL=./cole.db          # single-file, air-gap friendly
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
COLE_API_TARGET=http://localhost:8000 npm run dev
```

### SQLite fallback

Set `SQLITE_URL` (a path or a `sqlite:///…` URL) and the backend uses a single
local file instead of Postgres. This is the recommended air-gapped mode. When
`SQLITE_URL` is unset the backend uses `DATABASE_URL` (Postgres by default).

### Seed / reset

- The synthetic **sample pack** loads **idempotently on first start** (controlled
  by `COLE_SEED_ON_START`, default `true`). It is skipped if a seeded DB already
  exists (detected via the `analyst` user).
- **Reset:** delete the SQLite file (`rm backend/cole.db`) or drop the Postgres
  volume (`docker compose down -v`) and start again.

## Module map (MVP build order)

| # | Module | Route | What it does |
|---|--------|-------|--------------|
| 1 | **Gateway** | `/` | Six entry tiles; classification banners top+bottom. |
| 2 | **OEM Graph Builder** | `/oem` | React Flow canvas; IT & OT/ICS palette; nodes/links/boundaries; layer toggles; save/duplicate/reopen; vuln overlay. |
| 3 | **Functional Characterization** | `/functional` | Mission→function→sub-function tree with node weights. |
| 4 | **Vulnerability Management** | `/vulnerabilities` | CRUD + offline NVD-style JSON importer; severity/exploitability filters; graph flagging. |
| 5 | **Capability Management** | `/capabilities` | CRUD-ready catalog; tactic/technique filter; target-config **similarity ranking** vs a node with component breakdown; accreditation badges + non-accredited warnings. |
| 6 | **Mission Planning** | `/planner` | Create/select/duplicate/delete plans; pick source+target nodes; add attacks; single or chained/exchange-chain sequencing; Calculate. |
| 7 | **Results** | `/results` | Expandable result tree; Operational Status / Compromise / At-Risk + COA effect; drill to a leaf that names source/target/capability/vuln/sequence; historical runs; **side-by-side COA comparison** (score/attack/function diff); audited export. |
| 8 | **Group Management & Audit** | `/admin` | RBAC groups/users; move OEMs between groups; audit log of edits/imports/calcs/exports. |

## Scoring / effects engine

See `backend/app/services/scoring.py` (module docstring states it is an abstract
model over synthetic metadata). Pipeline:

1. **`target_config_similarity`** — weighted overlap of a capability's
   `target_config_requirements` against a node's TargetConfiguration
   (hardware / software / services / CPE + vuln presence) → `0..1` with a
   component-by-component breakdown.
2. **`per_attack_effect`** — `similarity × reliability × vuln_applicability`.
3. **`chain_rollup`** — `single`: `1 − ∏(1 − eᵢ)`; `chained`: `∏ eᵢ`.
4. **`mission_impact`** — propagates node effects up the functional model via
   function weights to **Operational Status / Compromise / At-Risk** + sub-mission
   impact.

Every output carries its inputs and `MODEL_VERSION` (`scoring-1.0.0`), stored
immutably in `CalculationRun` for reproducibility and comparison. **No score
appears in the UI without a drill-path to the numbers behind it.**

## Safety surface (first-class MVP requirements)

- **Classification banner** top **and** bottom of every page.
- **Non-accredited / under-review / deprecated warnings** on capabilities and
  wherever those models feed a calculation.
- **Audit log** capturing edits, imports, calculations, exports, logins, and
  move-OEM actions.
- **RBAC** scoping OEMs/plans/results to group membership.
- All seeded data labeled **SYNTHETIC / TRAINING DATA — NOT ACCREDITED** in-app.

## Smoke test

A numbered checklist (31 checks) covering DB up, seed loaded, each of the 8
modules' acceptance criteria, one full calculate→results→traceability path, RBAC
isolation, and audit capture:

```bash
cd backend && . .venv/bin/activate
pip install pytest httpx
python -m tests.test_smoke          # prints a PASS/FAIL summary
# or: pytest -q                     # includes scoring unit tests
```

## Assumptions & decisions (autonomous-build defaults)

- **Delivery adapted to a git repo.** The build prompt referenced
  `/mnt/user-data/outputs`; this environment is a git checkout, so the running
  app is committed/pushed to the working branch and a versioned zip is produced
  in the repo tree.
- **Passwords** use `pbkdf2_sha256` (pure-Python) instead of bcrypt — no native
  dependency, friendlier for offline installs. Auth is prototype-grade.
- **Auth token** is an opaque server-side session id sent via `X-COLE-Token`.
- **Frontend container** runs the Vite dev server (which proxies `/api`) for a
  one-command demo; a production deployment would serve the static build behind a
  reverse proxy that also fronts the API on one origin.
- **Vuln applicability** in the engine: when a node has no matching synthetic
  vuln, a discounted baseline (`0.35`) is used so an attack is modeled as
  unlikely-but-not-impossible, and this is shown in the traceability.
- **Redis** job scaffolding is present but off by default (behind the `queue`
  compose profile and `COLE_ENABLE_REDIS`).

## Known gaps / next version scope

See `CHANGELOG.md`.
