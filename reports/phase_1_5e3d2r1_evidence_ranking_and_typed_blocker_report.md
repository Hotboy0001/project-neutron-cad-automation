# Phase 1.5E3D2R1: Calibration Evidence-Ranking and Typed Completion-Blocker Closure Report

**Date**: 2026-11-25  
**Status**: COMPLETED / READY FOR INDEPENDENT VERIFICATION  
**Target Drawing**: `input/holdout_plan_03.dxf` (SHA-256: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`)  
**Authorized Source Path**: `C:\Users\joema\Documents\favour plan 03.dxf`  
**Regression Baselines**:
- `input/favour_ground_floor.dxf` (SHA-256: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`)
- `input/holdout_plan_02.dxf` (SHA-256: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`)

---

## 1. Executive Summary & Defects Closed

Following independent Codex review of Phase 1.5E3D2R, three remaining generalization and contract-safety defects were resolved without breaking any baseline metrics or executing Holdout-02 completion:

1. **Eliminated Hard Size Boundaries (`75 mm` / `150 mm`) in Primary Band Selection**:
   - Replaced size-tier primary band selection in [`calibrate_drawing()`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/calibration.py#L742) with deterministic evidence ranking via [`_score_cluster_evidence()`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/calibration.py#L519) across all positive recurring offset clusters.
   - A weak thick cluster in a conventional structural size band can no longer outrank a strongly corroborated thin wall, and no absolute `75 mm` or `150 mm` cutoff automatically disqualifies or qualifies a band.
   - Frame/mullion/casing and gross spatial offsets are rejected on independent evidence: zero credible `HIGH`/`MEDIUM` candidates, short/detail length or non-wall aspect ratio, and excluded semantics.
2. **Replaced Free-Text Keyword Scanning with Typed Machine-Readable Blockers**:
   - Replaced keyword scanning in [`get_blocking_uncertainty_reasons()`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/calibration.py#L421) with typed enum codes ([`CalibrationBlockerCode`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/calibration.py#L31)) and explicit [`CompletionEligibility`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/calibration.py#L49) (`ELIGIBLE` / `BLOCKED`) evaluated by [`get_typed_blockers()`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/calibration.py#L384).
3. **Hardened Unified Completion-Contract Gating (`DEGRADED` Fail-Closed)**:
   - Updated [`DrawingCalibration.validate_completion_contract()`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/calibration.py#L425) to require verified provenance, verified units, positive normalized thickness, backed primary band (`support_count >= 2`), explicit `is_completion_eligible is True and completion_eligibility == 'ELIGIBLE'`, and zero typed blockers.
   - Removed broadening `DEGRADED` fallbacks from both [`BracketingTolerances.from_calibration()`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/assembly/wall_network_completion.py#L216) and [`WallNetworkCompleter.complete_network()`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/assembly/wall_network_completion.py#L1308).

---

## 2. Architecture of Evidence Ranking & Typed Blockers

### 2.1 Multi-Signal Cluster Scoring ([`ClusterEvidenceScore`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/calibration.py#L55))
Every positive cluster is scored across seven transparent, serialized components and recorded in `DrawingCalibration.scored_cluster_ledger`:
- `support_score` ($[0, 40]$): Recurring parallel-pair support count (`min(40.0, support * 0.4)` for `support >= 2`).
- `candidate_quality_score` ($[0, 50]$): Weighted `HIGH` ($\times 3.0$), `MEDIUM` ($\times 1.5$), and `HIGH_AMBIGUOUS` ($\times 0.5$) candidate participation.
- `candidate_ratio_score` ($[0, 25]$): Proportion of credible (`HIGH + MEDIUM`) candidates relative to assigned cluster candidates.
- `detail_penalty` ($[-25, 0]$): Penalty applied when `assigned_candidate_count >= 3` with zero `HIGH`/`MEDIUM`/`HIGH_AMBIGUOUS` candidates.
- `continuity_aspect_score` ($[-30, +15]$): Rewards long spans (`max_length_mm >= 1500` or `mean_length_mm >= 600`) and wall-like aspect (`mean_span_ratio >= 2.0`); penalizes short/stubby details (`max_length_mm < 400`, `mean_span_ratio < 1.0`).
- `semantic_evidence_score` ($[-30, +6]$): Uses serialized `semantic_rejection_ratio` ($\ge 0.95$ with 0 credible candidates), explicit detail/annotation flags, and soft interpretation priors.
- `dimensional_prior_score` ($[-15, +5]$): Soft prior only (`+5` for $75\text{--}450\text{ mm}$, `+3` for $35\text{--}75\text{ mm}$, `-15` outside) that cannot override candidate/support evidence.

### 2.2 Typed Blocker Codes & Eligibility
- `UNVERIFIED_PROVENANCE`, `UNVERIFIED_UNITS`, `NO_RECURRING_CLUSTERS`, `INSUFFICIENT_SUPPORT`, `NO_CREDIBLE_WALL_CANDIDATES`, `AMBIGUOUS_COMPETING_BANDS`, `UNRESOLVED_THICKNESS`, `INVALID_NORMALIZED_THICKNESS`, `UNBACKED_PRIMARY_BAND`, `INELIGIBLE_FOR_COMPLETION`, `DEGRADED_WITHOUT_ELIGIBILITY`, `STATUS_UNRESOLVED`, `STATUS_FAILED`, `ANNOTATION_OR_DETAIL_ONLY`.
- `DEGRADED` status never auto-defaults to `ELIGIBLE` and always fails closed if explicit eligibility is missing or any typed blocker is active—regardless of whether human-readable `uncertainty_reasons` contains keywords.

---

## 3. Holdout 02 Calibration Audit Under Evidence Ranking

Machine-readable audit: [`reports/holdout_plan_03_calibration_contract_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_calibration_contract_audit.json)

- **Calibration Status**: `CALIBRATED` | **Completion Eligibility**: `ELIGIBLE` | **Typed Blockers**: `[]`
- **Selected Primary Band**: `113_PRIMARY` ($113.4\text{ mm}$, support $82$, `HIGH+MEDIUM`: $42/93$)
- **Selection Reason**: Rank #1 evidence score ($120.09$; support=$82$, `HIGH+MEDIUM`=$42/93$) outranked 5 competing cluster(s).

| Rank | Nominal Offset | Support | H+M / Total | Mean Len (mm) | Mean Span Ratio | Total Score | Disposition | Rejection / Selection Rationale |
|---|---|---|---|---|---|---|---|---|
| 1 | $113.4\text{ mm}$ | 82 | 42 / 93 | 880.8 | 7.82 | **120.09** | `SELECTED_PRIMARY` | Rank #1 corroborated wall evidence |
| 2 | $52.9\text{ mm}$ | 36 | 0 / 76 | 633.9 | 11.72 | **-17.60** | `REJECTED_AS_DETAIL` | Excluded semantics ($1.00$) & 0 credible candidates |
| 3 | $70.0\text{ mm}$ | 21 | 0 / 55 | 655.4 | 11.43 | **-23.60** | `REJECTED_AS_DETAIL` | Excluded semantics ($1.00$) & 0 credible candidates |
| 4 | $57.0\text{ mm}$ | 33 | 0 / 98 | 527.2 | 9.60 | **-28.80** | `REJECTED_AS_DETAIL` | Excluded semantics ($1.00$) & 0 credible candidates |
| 5 | $630.0\text{ mm}$ | 11 | 0 / 14 | 212.6 | 0.33 | **-75.60** | `REJECTED_AS_SPATIAL` | 0 credible candidates & non-wall aspect ($0.33$) / span |
| 6 | $580.0\text{ mm}$ | 8 | 0 / 9 | 191.1 | 0.33 | **-76.80** | `REJECTED_AS_SPATIAL` | 0 credible candidates & non-wall aspect ($0.33$) / span |

**Scope Invariant**: `completion_execution_status: NOT_EXECUTED_IN_REPAIR_PHASE` (deferred to separate authorized Phase 1.5E3D2 rerun).

---

## 4. Regression & Holdout-01 Preservation Proof

Both authoritative baselines were re-verified **both** against frozen on-disk completion artifacts (hashes untouched) and live via [`WallNetworkCompleter.complete_network()`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/assembly/wall_network_completion.py#L1150) using the repaired engine:

| Drawing | Artifact Path (Unmodified SHA-256) | Walls | Total Length (mm) | Unique Primitives | Primary Band (Score) | Eligibility / Blockers |
|---|---|---|---|---|---|---|
| Regression (`favour_ground_floor.dxf`) | `88733AFC7926C3A4A4B899110ED028FBD00DBB75945FA375D78D1FF0B16E8EC3` | **56** | **115,883.0** | **214** | `226_PRIMARY` ($120.17$) | `ELIGIBLE` / `[]` |
| Holdout 01 (`holdout_plan_02.dxf`) | `9D5D6FACA2B451DB520ED507A5DA0FBE20AF4256AC3FBD1585CE045538EBA93F` | **65** | **95,798.5** | **153** | `225_PRIMARY` ($129.64$) | `ELIGIBLE` / `[]` |

- Machine-readable deltas:
  - [`reports/favour_ground_floor_calibration_contract_delta.json`](file:///C:/Users/joema/CAD-Automation/reports/favour_ground_floor_calibration_contract_delta.json)
  - [`reports/holdout_plan_02_calibration_contract_delta.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_calibration_contract_delta.json)

---

## 5. Verification Summary & Snapshot

- **Complete Test Suite**: **346 passed, 0 failed** (including 13 generic evidence-ranking / typed-blocker tests in [`tests/test_generic_wall_thickness_calibration.py`](file:///C:/Users/joema/CAD-Automation/tests/test_generic_wall_thickness_calibration.py) and static assumption + Holdout-02 contamination audit in [`tests/test_production_assumption_audit.py`](file:///C:/Users/joema/CAD-Automation/tests/test_production_assumption_audit.py)).
- **DXF Checksums**: All 4 DXF inputs verified unmodified (`holdout_plan_03.dxf`: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`; `favour_ground_floor.dxf`: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`; `holdout_plan_02.dxf`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`; `floorplan.dxf`: `C83E96FD94DFB42EDF14299F21172CF781B82852C20AF565718C081EBBEF7786`).
- **Post-E3D2R1 Engine Snapshot**: [`reports/holdout_plan_03_engine_snapshot_post_e3d2r1.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_post_e3d2r1.json) (38 production files tracked: 35 unchanged vs E3D2, 3 modified: `generalization/__init__.py`, `generalization/calibration.py`, `assembly/wall_network_completion.py`).
