# Changelog

All notable changes to COLE are documented here. This project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- **Sensitivity / confidence bands** — `GET /api/plans/{id}/sensitivity` sweeps the
  two uncertain factors (capability reliability and modeled vuln applicability)
  over a ±band grid and returns low / nominal / high ranges per mission score plus
  the full deterministic sweep for audit. Surfaced in Results as adjustable-band
  range bars under the score meters. Bands are modeled ranges over synthetic
  metadata, not statistical confidence intervals (stated in-app). The core
  per-step computation was refactored into `compute_outputs(...)` so the nominal
  run and every sweep point share one code path.
- **CI** — GitHub Actions workflow running the backend scoring + comparison unit
  tests and the numbered smoke test (SQLite fallback, no DB service), plus a
  frontend type-check + build. The DB engine is now created lazily so importing
  the app never opens a connection or requires the Postgres driver.
- **Course-of-Action comparison** — a `GET /api/results/compare?a=&b=` endpoint
  and a "Compare" mode in the Results module that diff two immutable
  `CalculationRun`s side by side: top-line mission-score deltas (with a headline
  verdict on which COA degrades the mission more), per-target attack-effect diff
  (flagging attacks present in only one COA), and per-function degradation deltas.
  Operational Status is correctly inverted (higher = less degradation) when
  deciding "more impact". Mismatched model versions between runs are flagged
  rather than silently compared. Deterministic (`app/services/compare.py`), unit
  tested, and covered by the smoke test.

## [0.1.0] — 2026-07-06

Initial working prototype. **UNCLASSIFIED · SYNTHETIC / TRAINING DATA — NOT ACCREDITED.**

### Added
- **Full-stack app**: FastAPI + SQLAlchemy 2.x + Pydantic v2 backend; React 18 +
  TypeScript + Vite + Tailwind + React Flow frontend; Docker Compose stack
  (api + db + web, optional redis).
- **8 MVP modules**: Gateway, OEM Graph Builder, Functional Characterization,
  Vulnerability Management (+ offline NVD-style importer), Capability Management
  (+ target-config similarity ranking), Mission Planner (single & chained
  sequencing), Results (drill-down + traceability), Group Management & Audit.
- **Deterministic, explainable scoring engine** (`scoring-1.0.0`): target-config
  similarity with component breakdown, per-attack effect, chain rollup, and
  functional mission-impact propagation. Every score is traceable to its inputs.
- **Immutable `CalculationRun` history** with input snapshot, model version, and
  full result tree for reproducibility and comparison.
- **Safety surface as features**: classification banners (top+bottom),
  non-accredited/under-review/deprecated warnings, and an audit log
  (edits/imports/calcs/exports/logins/move-OEM).
- **RBAC**: users, groups, permissions, group-scoped OEM/plan/result visibility,
  and move-OEM-between-groups.
- **Synthetic sample pack** (idempotent seed): a SCADA power-generation OEM with a
  *Generate Electricity* functional model, a UARS/UAV mission-control OEM,
  15 synthetic vulnerabilities + an NVD-style import file, 10 synthetic
  capabilities across ATT&CK-style tactics with mixed accreditation, a sample
  chained mission plan, a saved calculation run, and 3 users across 2 groups.
- **Local-first / air-gap** support: `SQLITE_URL` single-file fallback; no runtime
  outbound network calls; the NVD importer reads offline files only.
- **Tests**: a 31-check numbered smoke test with a PASS/FAIL summary, plus scoring
  unit tests.

### Known gaps
- Auth is prototype-grade (opaque session tokens; no refresh/rotation, no MFA).
- Effects models are a single baseline; no scenario Monte-Carlo or confidence
  intervals yet (a "model assumptions / confidence" field exists but is static).
- Boundary containers render but node↔boundary membership is not yet drag-to-nest
  in the canvas.
- Persona/time layers are toggleable but have no dedicated timeline editor.
- No CSV/PDF export (JSON export only); no diff view for comparing two runs
  side-by-side (both are listed and individually inspectable).
- Frontend served via Vite dev server in the compose demo rather than a hardened
  static build behind one reverse proxy.

### Suggested next version (v0.2.0) scope
- Run-comparison (side-by-side diff of two CalculationRuns) in Results.
- Monte-Carlo / sensitivity analysis over reliability & applicability with
  confidence bands.
- Drag-to-nest node/boundary membership and a timeline (time-layer) editor.
- Real NVD schema mapping in the importer (still offline-file only) + a Redis
  worker that processes vuln-update jobs.
- Capability create/edit forms in the UI (backend CRUD already exists).
- Hardened auth (rotating tokens, per-object ACLs) and a production web image.
