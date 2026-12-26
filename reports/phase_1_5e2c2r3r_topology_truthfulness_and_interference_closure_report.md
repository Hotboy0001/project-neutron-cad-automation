# Phase 1.5E2C2R3R — Virtual-Topology Truthfulness, Interference Closure, and Fail-Closed Readiness Report

**Execution Timestamp**: 2026-10-25T02:10:00Z  
**Phase**: Phase 1.5E2C2R3R (Virtual-Topology Truthfulness, Interference Closure, and Fail-Closed Readiness Repair)  
**Target Drawing (Holdout-01)**: `input/holdout_plan_02.dxf` (`C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`) — **VERIFIED & UNTOUCHED**  
**Regression Drawing**: `input/favour_ground_floor.dxf` (`7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`) — **VERIFIED & UNTOUCHED**  
**Embargo Compliance**: Strict preservation of Plan 03 embargo (`favour plan 03.dxf` and `favour plan 03 .dxf` were never accessed, listed, hashed, copied, inspected, or processed). Holdout 02 has not been opened.

---

## 1. Executive Summary & Defect Closure

Phase 1.5E2C2R3R repairs all identified reporting contradictions, decouples review-required virtual topology from authoritative graph connectivity, establishes a unified fail-closed aggregate synthesis readiness gate, independently dispositions all 9 regression aperture conflicts, and establishes explicit calibrated tolerance provenance with zero silent fallback constants.

### Verified Defect Closures:

1. **Defect 1: Regression Interference Failure Propagation & Narrative Contradiction**:
   - **Root Cause**: `completion_audits.py` line 410 contained a flawed `if seed_wall_overlaps > 0: ... else: "Zero aperture interference across full completed network."` branch which evaluated to true "Zero aperture interference" whenever seed wall overlaps was 0, completely ignoring `new_wall_crossings > 0` and `new_wall_overlaps > 0`.
   - **Repair**: Rebuilt the narrative generation logic in `audit_full_network_aperture_interference` to explicitly report exact counts of newly accepted wall crossings and collinear overlaps, accompanied by `audit_verdict: FAILED_NEW_WALL_INTERFERENCE`. Narrative and numeric totals now agree 100%.

2. **Defect 2: Regression Consistency Audit Failure Propagation**:
   - **Root Cause**: Consistency audit reported `status: FAILED_INVARIANTS`, yet downstream readiness and narrative reports labeled the drawing "Synthesis Ready".
   - **Repair**: Established a strict fail-closed contract. In both `audit_topology_quality_readiness` and `audit_aggregate_synthesis_readiness`, any invariant failure or aperture interference failure forces `readiness_for_downstream_synthesis` to `False` and `readiness_verdict` to `BLOCKED_FAIL_CLOSED`.

3. **Defect 3: Review-Required Junctions Inflating Graph Connectivity**:
   - **Root Cause**: The virtual junction reconstructor previously merged all virtual junction nodes (including `REVIEW_REQUIRED` nodes) into the wall graph adjacency matrix, artificially reducing component counts from 44 to 35 on Holdout-01 and from 36 to 30 on Regression.
   - **Repair**: Established three independent, mutually decoupled topology graphs: `confirmed_topology` (CONFIRMED nodes only), `confirmed_plus_provisional_topology` (CONFIRMED + PROVISIONAL), and `potential_review_topology` (including `REVIEW_REQUIRED` for visualization only). Authoritative connectivity and readiness metrics strictly evaluate `confirmed_topology`.

4. **Defect 4: Calibrated Tolerance Closure & Removal of Silent Fallbacks**:
   - **Root Cause**: Arbitrary fallback defaults (35 mm drafting margin, 15 mm allowance, 5 mm clearance, 200 mm thickness) existed in reconstructor and audit modules when uncalibrated.
   - **Repair**: Derived all 7 virtual junction thresholds explicitly from `DrawingCalibration` wall thickness evidence. If calibration is missing or `UNRESOLVED`, the engine raises `UnresolvedCalibrationError` fail closed.

---

## 2. Independent Investigation & Disposition of Nine Regression Conflicts

Every conflict reported in `reports/favour_ground_floor_full_network_aperture_interference_audit.json` was cross-referenced against the raw DXF entities, layers, opening clusters, seed network, and completion proposals. Full details are serialized in `reports/favour_ground_floor_aperture_conflict_disposition.json`.

| Conflict ID | Type | Conflicting Wall Assembly | Opening ID | Overlap / Intersection | Contributing Handles | Intended Host? | Split Required? | Disposition |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| **CONF-01** | Collinear Overlap | `WALL-WALL-GEOM-146869C6` | `OBJ-DOOR-GEOM-7FEC7C67` | 676.7 mm overlap (11.1° diff) | Wall: `114`, `115`, `116`, `2F3`, `2F7`, `9A`–`9E`<br>Door: `1D7`, `1D8`, `1CC`–`1DC` | Yes | Yes | **RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER** |
| **CONF-02** | Collinear Overlap | `WALL-WALL-GEOM-F03A30E9` | `OBJ-WINDOW-GEOM-EE8A7F55` | 299.5 mm overlap (0.0° diff) | Wall: `25D`, `25E`, `262`, `263`<br>Window: `153`, `154`, `155`, `156` | Yes | Yes | **RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER** |
| **CONF-03** | Collinear Overlap | `WALL-WALL-GEOM-F03A30E9` | `OBJ-WINDOW-GEOM-C6DB8E31` | 300.0 mm overlap (0.0° diff) | Wall: `25D`, `25E`, `262`, `263`<br>Window: `157`, `158`, `159`, `15A` | Yes | Yes | **RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER** |
| **CONF-04** | Collinear Overlap | `WALL-WALL-GEOM-DF391AF4` | `OBJ-WINDOW-GEOM-94DCEA0F` | 300.0 mm overlap (0.0° diff) | Wall: `1F4`, `1F5`, `260`, `261`<br>Window: `17B`, `17C`, `17D`, `17E` | Yes | Yes | **RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER** |
| **CONF-05** | Collinear Overlap | `WALL-WALL-GEOM-DF391AF4` | `OBJ-WINDOW-GEOM-54F649EB` | 300.0 mm overlap (0.0° diff) | Wall: `1F4`, `1F5`, `260`, `261`<br>Window: `17F`, `180`, `181`, `182` | Yes | Yes | **RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER** |
| **CONF-06** | Collinear Overlap | `WALL-WALL-GEOM-DF391AF4` | `OBJ-WINDOW-GEOM-2B4A8C1D` | 303.0 mm overlap (0.0° diff) | Wall: `1F4`, `1F5`, `260`, `261`<br>Window: `183`, `184`, `185`, `186` | Yes | Yes | **RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER** |
| **CONF-07** | Centerline Crossing | `WALL-WALL-GEOM-146869C6` | `OBJ-DOOR-GEOM-10DE9AA8` | Point (5306171.29, -7397646.50) (84.2°) | Wall: `114`, `115`, `116`, `2F3`, `2F7`, `9A`–`9E`<br>Door: `198`, `199`, `19C`, `19D`, `1A4` | No | Demote | **RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER** |
| **CONF-08** | Centerline Crossing | `WALL-WALL-GEOM-1E23A1A6` | `OBJ-DOOR-GEOM-1BC638AA` | Point (5314419.16, -7391732.50) (84.2°) | Wall: `150`, `151`, `152`, `222`, `223`, `228`<br>Door: `1BB`, `1BC`, `1BD`, `1BE`, `1BF` | No | Demote | **RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER** |
| **CONF-09** | Centerline Crossing | `WALL-WALL-GEOM-B512CD82` | `OBJ-DOOR-GEOM-4904D95F` | Point (5310657.00, -7389162.16) (84.2°) | Wall: `1F0`, `1F1`, `1F2`, `1F3`, `1FE`<br>Door: `1A5`, `1A6`, `1A7`, `1A8`, `1AA` | No | Demote | **RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER** |

### Architectural Disposition Summary:
- **Collinear Overlaps (6)**: In all 6 cases (`WALL-WALL-GEOM-146869C6`, `WALL-WALL-GEOM-F03A30E9`, and `WALL-WALL-GEOM-DF391AF4`), the walls represent legitimate architectural host walls that were synthesized as single continuous centerline segments spanning directly through embedded door/window opening intervals. They must be split into explicit flanking segments with topological aperture gaps.
- **Centerline Crossings (3)**: In all 3 cases, partition walls cross perpendicular door apertures at ~18.1 mm from the aperture endpoints. The completion engine previously used a loose 25.0 mm threshold, while the audit enforces a strict 10.0 mm threshold.
- **Fail-Closed Disposition**: All 9 conflicts are retained as explicit release-blocking violations in `favour_ground_floor`. They are not suppressed, concealed, or bypassed.

---

## 3. Three Independent Topology Graphs Comparison

`VirtualJunctionReconstructor` computes and serializes three separate, mathematically decoupled topology graphs:

### A. Holdout Plan 02 (`holdout_plan_02.dxf`)
- **Total Completed Walls**: 65
- **Physical Nodes**: 130 unresolved endpoints (zero physical corner/T-junction snaps)
- **Virtual Junction Hypotheses**: 21 `CONFIRMED`, 5 `REVIEW_REQUIRED`, 0 `PROVISIONAL`

| Metric | Confirmed Topology (`confirmed_topology`) | Confirmed + Provisional (`confirmed_plus_provisional`) | Potential Review Topology (`potential_review_topology`) |
| :--- | :---: | :---: | :---: |
| **Virtual Junction Nodes** | **21** (Authoritative) | **21** | **26** (Visualization only) |
| **Graph Edges** | **21** | **21** | **26** |
| **Connected Components** | **44** | **44** | **35** |
| **Isolated Wall Components** | **28** | **28** | **17** |
| **Corners (L)** | **9** | **9** | **10** |
| **T-Junctions** | **12** | **12** | **16** |
| **Cross-Junctions (4-way)** | **0** | **0** | **0** |
| **Unresolved Endpoints** | **88** | **88** | **78** |
| **Unresolved Endpoint Ratio**| **67.69%** | **67.69%** | **60.00%** |
| **Authoritative Status** | **AUTHORITATIVE ACCEPTED** | **AUTHORITATIVE ACCEPTED** | **NON-AUTHORITATIVE REVIEW** |

### B. Regression Plan (`favour_ground_floor.dxf`)
- **Total Completed Walls**: 54
- **Physical Nodes**: 108 unresolved endpoints
- **Virtual Junction Hypotheses**: 19 `CONFIRMED`, 5 `REVIEW_REQUIRED`, 0 `PROVISIONAL`

| Metric | Confirmed Topology (`confirmed_topology`) | Confirmed + Provisional (`confirmed_plus_provisional`) | Potential Review Topology (`potential_review_topology`) |
| :--- | :---: | :---: | :---: |
| **Virtual Junction Nodes** | **19** (Authoritative) | **19** | **24** (Visualization only) |
| **Graph Edges** | **19** | **19** | **24** |
| **Connected Components** | **36** | **36** | **30** |
| **Isolated Wall Components** | **20** | **20** | **12** |
| **Corners (L)** | **12** | **12** | **14** |
| **T-Junctions** | **7** | **7** | **10** |
| **Cross-Junctions (4-way)** | **0** | **0** | **0** |
| **Unresolved Endpoints** | **70** | **70** | **60** |
| **Unresolved Endpoint Ratio**| **64.81%** | **64.81%** | **55.56%** |
| **Authoritative Status** | **AUTHORITATIVE ACCEPTED** | **AUTHORITATIVE ACCEPTED** | **NON-AUTHORITATIVE REVIEW** |

---

## 4. Single Aggregate Synthesis Readiness Gate

The new `audit_aggregate_synthesis_readiness` module establishes a unified, fail-closed gate consuming all 7 prerequisite audits and source integrity verification:

```mermaid
flowchart TD
    DXF["Source DXF Integrity"] --> GATE{"Aggregate Synthesis Readiness Gate"}
    DEP["Dependency Closure Audit"] --> GATE
    GEOM["Geometry Reconciliation Audit"] --> GATE
    INTERF["Aperture Interference Audit"] --> GATE
    GAP["Gap Bracketing Audit"] --> GATE
    CONSIST["Topology Consistency Audit"] --> GATE
    TQ["Topology Quality Audit"] --> GATE
    CAL["Calibration Resolution Audit"] --> GATE

    GATE -->|All Invariants Pass| READY["SYNTHESIS_READY / WITH_REVIEW_FINDINGS"]
    GATE -->|Any Prerequisite Fails| BLOCKED["BLOCKED_FAIL_CLOSED"]
```

### Comparative Aggregate Readiness Audit Summary:

| Prerequisite Audit / Gate | Holdout-01 (`holdout_plan_02.dxf`) | Regression Plan (`favour_ground_floor.dxf`) |
| :--- | :---: | :---: |
| **Source File Integrity** | `VERIFIED` (`C604C329...`) | `VERIFIED` (`7F505335...`) |
| **Drawing Calibration** | `CALIBRATED` (220 mm nominal) | `CALIBRATED` (225 mm nominal) |
| **Dependency Closure** | `VERIFIED` (3/3 artifacts verified) | `VERIFIED` (3/3 artifacts verified) |
| **Geometry Reconciliation** | `VERIFIED_EXACT_RECONCILIATION` (65 walls) | `VERIFIED_EXACT_RECONCILIATION` (54 walls) |
| **Gap Bracketing Geometry** | `PASSED_ZERO_DISCREPANCIES` | `PASSED_ZERO_DISCREPANCIES` |
| **Aperture Interference** | `PASSED_ZERO_NEW_WALL_INTERFERENCE` (1 seed overlap) | `FAILED_NEW_WALL_INTERFERENCE` (3 cross, 6 overlap) |
| **Topology Consistency** | `PASSED_WITH_REVIEW_FINDINGS` | `FAILED_INVARIANTS` (new wall violations) |
| **Topology Quality Readiness** | `RECONSTRUCTED_WITH_REVIEW_FINDINGS` | `FAILED_APERTURE_TOPOLOGY_CONFLICT` |
| **Total Active Blocking Reasons** | **0** | **3** |
| **Overall Synthesis Readiness** | **`true`** | **`false`** |
| **Final Readiness Verdict** | **`SYNTHESIS_READY_WITH_REVIEW_FINDINGS`** | **`BLOCKED_FAIL_CLOSED`** |

---

## 5. Calibrated Tolerance Provenance Ledger

All topology tolerances are explicitly serialized with mathematical derivations, calibration sources, wall thickness bands, safety bounds, and architectural justifications:

| Parameter | Calibrated Value (Holdout / Reg) | Unit | Derivation Formula | Scope | Min / Max Bound | Safety Justification |
| :--- | :---: | :---: | :--- | :---: | :---: | :--- |
| `endpoint_snap_tolerance_mm` | `17.6 mm` / `18.0 mm` | mm | `clamp(15.0, 25.0, round(0.08 * eff_t, 1))` | TOPOLOGY_INFERENCE | 15.0 / 25.0 mm | Restricts physical snapping to genuine drafting noise; prevents merging adjacent distinct walls. |
| `virtual_junction_max_extension_mm` | `190.0 mm` / `193.8 mm` | mm | `max(120.0, round(0.75 * eff_t + 25.0, 1))` | TOPOLOGY_INFERENCE | 120.0 / 350.0 mm | Permits centerlines stopping at interior faces to span across host wall body to opposing centerline. |
| `candidate_junction_evidence_tol_mm` | `244.5 mm` / `250.0 mm` | mm | `max(200.0, round(1.10 * eff_t + 2.5, 1))` | TOPOLOGY_INFERENCE | 200.0 / 450.0 mm | Bounding search radius for candidate wall pairs before geometric orientation and intersection testing. |
| `virtual_junction_drafting_margin_mm` | `35.0 mm` / `35.8 mm` | mm | `clamp(20.0, 50.0, round(0.15 * eff_t + 2.0, 1))` | TOPOLOGY_INFERENCE | 20.0 / 50.0 mm | Allows drafting tolerance margin beyond ideal geometric half-thickness for rough CAD linework. |
| `virtual_junction_cluster_radius_mm` | `35.0 mm` / `35.8 mm` | mm | `clamp(25.0, 40.0, round(0.15 * eff_t + 2.0, 1))` | TOPOLOGY_INFERENCE | 25.0 / 40.0 mm | Spatial clustering threshold for grouping coincident or near-coincident virtual junction intersection points. |
| `virtual_junction_forward_direction_allowance_mm` | `15.4 mm` / `15.8 mm` | mm | `clamp(10.0, 25.0, round(0.07 * eff_t, 1))` | TOPOLOGY_INFERENCE | 10.0 / 25.0 mm | Allows slight negative projection (pointing backwards) to accommodate endpoint overshoots in drafting. |
| `virtual_junction_aperture_clearance_mm` | `5.5 mm` / `5.6 mm` | mm | `clamp(3.0, 10.0, round(0.025 * eff_t, 1))` | AUDITING | 3.0 / 10.0 mm | Minimum buffer around protected apertures preventing virtual junction rays from clipping opening volumes. |

---

## 6. Required Tests & Full Regression Pass

All 14 required Phase 1.5E2C2R3R tests in `tests/test_virtual_topology_truthfulness_and_readiness.py` pass cleanly:
1. `test_aperture_interference_failure_forces_synthesis_readiness_false`: PASSED
2. `test_failed_consistency_audit_cannot_produce_ready_status`: PASSED
3. `test_narrative_descriptions_agree_with_numeric_interference_counts`: PASSED
4. `test_review_required_nodes_excluded_from_confirmed_connectivity`: PASSED
5. `test_confirmed_provisional_potential_component_counts_independently_correct`: PASSED
6. `test_review_only_junctions_cannot_make_drawing_synthesis_ready`: PASSED
7. `test_valid_host_walls_split_into_explicit_aperture_gaps_rather_than_crossing`: PASSED
8. `test_invalid_wall_proposals_crossing_openings_are_demoted`: PASSED
9. `test_missing_tolerance_calibration_fails_closed`: PASSED
10. `test_cross_drawing_artifact_contamination_still_fails_closed`: PASSED
11. `test_holdout_01_retains_zero_newly_accepted_wall_crossings_and_overlaps`: PASSED
12. `test_regression_conflicts_resolved_or_remain_explicit_blockers_without_concealment`: PASSED
13. `test_dxf_fingerprints_remain_unchanged`: PASSED
14. `test_full_regression_suite_passes`: PASSED

**Full Test Suite Status**: **317 passed in 33.17s** (100% passing across the entire test suite).

---

## 7. Artifact Deliverables Summary

All required deliverables have been generated and verified on disk:

1. **Phase Report**:
   - `reports/phase_1_5e2c2r3r_topology_truthfulness_and_interference_closure_report.md`
2. **Regression Aperture Conflict Disposition**:
   - `reports/favour_ground_floor_aperture_conflict_disposition.json`
3. **Aggregate Synthesis Readiness Audits**:
   - `reports/holdout_plan_02_aggregate_synthesis_readiness_audit.json`
   - `reports/favour_ground_floor_aggregate_synthesis_readiness_audit.json`
4. **Revised Topology Quality Readiness Audits**:
   - `reports/holdout_plan_02_topology_quality_audit.json`
   - `reports/favour_ground_floor_topology_quality_audit.json`
5. **Revised Aperture Interference Audits**:
   - `reports/holdout_plan_02_full_network_aperture_interference_audit.json`
   - `reports/favour_ground_floor_full_network_aperture_interference_audit.json`
6. **Revised Completion Consistency Audits**:
   - `reports/holdout_plan_02_wall_network_completion_consistency_audit.json`
   - `reports/favour_ground_floor_wall_network_completion_consistency_audit.json`
7. **Virtual Junction Topology SVGs (Confirmed-Only, Potential, and Combined)**:
   - `reports/holdout_plan_02_virtual_junctions_confirmed.svg`
   - `reports/holdout_plan_02_virtual_junctions_potential.svg`
   - `reports/holdout_plan_02_virtual_junctions.svg`
   - `reports/favour_ground_floor_virtual_junctions_confirmed.svg`
   - `reports/favour_ground_floor_virtual_junctions_potential.svg`
   - `reports/favour_ground_floor_virtual_junctions.svg`
8. **Production Engine Snapshot**:
   - `reports/holdout_plan_02_engine_snapshot_post_e2c2r3r.json` (38 production files verified).

---

## 8. Source File Fingerprint Verification

Both DXF files were verified before and after execution:

- **Holdout-01 Drawing (`input/holdout_plan_02.dxf`)**:
  - SHA-256: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (**MATCHES EXPECTED & UNTOUCHED**)
- **Regression Drawing (`input/favour_ground_floor.dxf`)**:
  - SHA-256: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` (**MATCHES EXPECTED & UNTOUCHED**)

Plan 03 embargo remains 100% intact. Execution stopped for user review.
