# Phase 1.5E3B: Frozen Holdout-02 Wall and Opening Discovery Evaluation Report

**Phase**: Phase 1.5E3B (Frozen Holdout-02 Wall and Opening Discovery Evaluation)  
**Execution Timestamp**: 2026-10-25T18:15:00Z  
**Status**: Completed, Verified & Ready for Independent Review  
**Target Drawing**: Holdout 02 (`holdout_plan_03.dxf`)  
**Authorized Source**: `C:\Users\joema\Documents\favour plan 03.dxf`  
**Source SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`  
**Execution Mode**: Strict Shadow Mode (Read-only validation, wall discovery & opening clustering)  
**Embargo Status**: 100% Preserved (Alternate Plan 03 sealed; no wall-network reconstruction or completion)  

---

## 1. Executive Summary

Phase 1.5E3B executes frozen wall-candidate discovery and opening clustering on Holdout 02 (`holdout_plan_03.dxf`) using the verified, untuned production engine. All evaluation invariants were strictly maintained:
1. **Engine Freeze**: All 38 production source files were verified identical before and after execution ([`reports/holdout_plan_03_engine_snapshot_post_e3b.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_post_e3b.json)). Zero code or threshold modifications were made.
2. **Boundary Enforcement**: Only ordinary validation, wall candidate discovery, and opening clustering were executed. Wall-network reconstruction, host association, network completion, semantic integration, and automatic correction remain strictly unexecuted.
3. **Pristine Provenance**: Every generated artifact binds to `holdout_plan_03.dxf` and SHA-256 `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`. Cross-drawing dependencies are zero.
4. **Zero Contamination**: Static contamination scans across all 38 production and 35 test files confirmed 0 occurrences of Holdout-02 strings or expectations. All 334 tests pass unchanged.

---

## 2. Ordinary Validation Baseline

Executing standard, unassisted validation on `holdout_plan_03.dxf` ([`reports/holdout_plan_03_validation.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_validation.json)):

- **Validation Status**: **`FAIL`** (Validation Score: **0.0/100**)
- **Entity Accounting**: Counted `443` / Reported `443` (**`BALANCED, Diff: 0`**)
- **Naive Semantic Counts**:
  - `wall_count`: **0** (Naive layer mapping fails to identify walls on layer `0`, classifying 180 lines as unknown)
  - `door_count`: **183** (Naive classification marks all primitives on `DOORS` as doors)
  - `window_count`: **48** (Naive classification marks all primitives on `WINDOWS` as windows)
  - `unknown_entity_count`: **180**
- **Issues Detected**: 464 (Errors: 12, Warnings: 451, Info: 1; primarily duplicate / collinear overlaps on door and window swing geometry)
- **Diagnostic Conclusion**: Confirms that raw CAD linework requires geometric discovery and semantic reconstruction; naive layer rules fail completely.

---

## 3. Wall Candidate Discovery Evaluation

Executing `discover-walls` on `holdout_plan_03.dxf` ([`reports/holdout_plan_03_wall_candidates.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_candidates.json)):

### 3.1 Candidate Breakdown by Confidence Band
- **Total Linear Primitives Evaluated**: 390 lines
- **Total Candidates Discovered**: **286**
  - **`HIGH` (Unambiguous)**: **15 candidates** (30 unique primitives, 0 in multiple HIGH candidates; multiplicity = 1)
  - **`HIGH_AMBIGUOUS`**: **12 candidates**
  - **`MEDIUM`**: **28 candidates**
  - **`LOW / Rejected`**: **231 candidates**

### 3.2 High-Confidence Metrics
- **Length Range**: `575.5 mm` to `2,000.0 mm`
- **Span Ratio Range**: `5.12` to `17.78`
- **Unambiguous Candidate Count**: 22 (across all bands)
- **Ambiguous Candidate Count**: 264 (competing parallel partners)
- **Decisive Partner Stats**: 233 primitives evaluated (104 decisive partners, 129 indecisive competitions)

### 3.3 Detected Thickness Modes & Recurring Offset Clusters
1. **`113.4 mm`** (82 support pairs) — Primary candidate wall thickness (93 assigned candidates: 15 HIGH, 12 HIGH_AMBIGUOUS, 27 MEDIUM, 39 LOW)
2. **`52.9 mm`** (36 support pairs) — Frame / mullion / casing offset (76 candidates, all LOW)
3. **`57.0 mm`** (33 support pairs) — Frame / mullion / casing offset (98 candidates, all LOW)
4. **`70.0 mm`** (21 support pairs) — Thin panel / partition offset (55 candidates, all LOW)
5. **`630.0 mm`** (11 support pairs) — Corridor / shaft offset (14 candidates, all LOW)
6. **`580.0 mm`** (8 support pairs) — Recurring spatial offset (9 candidates, all LOW)

### 3.4 Layer Combination Distribution
- `DOORS`: 107 candidates
- `0 + DOORS`: 66 candidates
- `0`: 65 candidates
- `WINDOWS`: 48 candidates

### 3.5 Generated Visual SVG Overlays
- Overview (HIGH + HIGH_AMBIGUOUS + MEDIUM): [`reports/holdout_plan_03_wall_candidates.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_candidates.svg)
- HIGH Only: [`reports/holdout_plan_03_wall_candidates_high.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_candidates_high.svg)
- HIGH + MEDIUM: [`reports/holdout_plan_03_wall_candidates_high_medium.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_candidates_high_medium.svg)
- Rejected Only: [`reports/holdout_plan_03_wall_candidates_rejected.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_candidates_rejected.svg)
- Labeled Detail: [`reports/holdout_plan_03_wall_candidates_labeled.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_candidates_labeled.svg)

---

## 4. Opening Clustering Evaluation

Executing `cluster-openings` on `holdout_plan_03.dxf` ([`reports/holdout_plan_03_opening_clusters.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_clusters.json)):

### 4.1 Opening Assemblies & Primitive Reconciliation
- **Total Inferred Opening Assemblies**: **28 assemblies**
  - **Door Assemblies**: **12** (from 183 input primitives on layer `DOORS`)
  - **Window Assemblies**: **16** (from 48 input primitives on layer `WINDOWS`)
- **Primitive Reconciliation**:
  - `DOORS`: 183 input = 171 assigned to 12 door assemblies + 12 unassigned (**`BALANCED`**)
  - `WINDOWS`: 48 input = 48 assigned to 16 window assemblies + 0 unassigned (**`100% ASSIGNED`**)
- **Unassigned Primitives Breakdown** (12 total):
  - `WALL_REVEAL_TICK`: 11 primitives (short transverse boundary linework at door reveals)
  - `FRAME_DETAIL`: 1 primitive (minor decorative casing detail)
- **Membership Conflicts**: **0** (Zero primitives assigned to multiple assemblies)
- **Geometric Invariant Failures**: **0**

### 4.2 Door Assembly Diagnostics
- **Confidence Distribution**:
  - `HIGH (>=0.90)`: 3 doors
  - `MEDIUM (0.70-0.89)`: 8 doors
  - `REVIEW`: 1 door
- **Leaf Breakdown**: 12 `single_leaf` (0 multi-leaf)
- **Inferred Widths**: 1 `<600mm`, 11 `600–899mm`
- **Frame Depths**: 6 `<200mm`, 6 `200–299mm`
- **Door Cross-Assembly Collision Audit**:
  - `NO_CONFLICT`: 60 pairs
  - `VALID_ADJACENT_DOORS`: 4 pairs
  - `REVIEW_REQUIRED`: 2 pairs (closely positioned swing arcs requiring downstream gap verification)
  - `MERGED_COMPOUND_GEOMETRY`: 0

### 4.3 Window Assembly Diagnostics
- **Confidence Distribution**: 16 `MEDIUM (0.70-0.89)`
- **Inferred Widths**: 5 `600–899mm`, 11 `1200–1799mm`
- **Frame Depths**: 16 `<200mm`
- **Cluster Size**: Exactly 3 primitives per window assembly (16 assemblies × 3 = 48 primitives)

### 4.4 Generated Visual SVG Overlays
- All Openings: [`reports/holdout_plan_03_opening_clusters.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_clusters.svg)
- Doors Only: [`reports/holdout_plan_03_doors.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_doors.svg)
- Windows Only: [`reports/holdout_plan_03_windows.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_windows.svg)
- Door Collision Audit: [`reports/holdout_plan_03_door_collision_audit.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_door_collision_audit.svg)

---

## 5. Aggregate Cross-Drawing Comparison

Comparison is performed strictly at the aggregate diagnostic level without imposing fixed counts:

| Diagnostic Metric | Regression (`favour_ground_floor.dxf`) | Holdout-01 (`holdout_plan_02.dxf`) | Holdout-02 (`holdout_plan_03.dxf`) |
| :--- | :--- | :--- | :--- |
| **Document Entities** | 1,003 entities | 900 entities | **624 entities** |
| **Model Space Entities** | 906 entities | 774 entities | **443 entities** |
| **Evaluated Linear Primitives**| 840 primitives | 714 primitives | **390 primitives** |
| **Naive Validation Status** | `FAIL` (0.0/100) | `FAIL` (0.0/100) | **`FAIL` (0.0/100)** |
| **Discovered Wall Candidates** | 1,183 candidates | 878 candidates | **286 candidates** |
| - **HIGH Confidence Candidates**| 22 candidates | 29 candidates | **15 candidates** |
| - **HIGH_AMBIGUOUS Candidates** | 18 candidates | 12 candidates | **12 candidates** |
| - **MEDIUM Candidates** | 89 candidates | 65 candidates | **28 candidates** |
| - **LOW / Rejected Candidates** | 1,054 candidates | 772 candidates | **231 candidates** |
| **Dominant Thickness Mode** | 225.0 mm | 225.0 mm | **113.4 mm** (partition-dominated core) |
| **Inferred Door Assemblies** | 22 doors (226 primitives) | 17 doors (265 primitives) | **12 doors** (183 primitives) |
| **Inferred Window Assemblies** | 30 windows (184 primitives) | 34 windows (170 primitives) | **16 windows** (48 primitives) |
| **Total Opening Assemblies** | 52 assemblies | 51 assemblies | **28 assemblies** |
| **Opening Primitive Conflicts** | 0 conflicts | 0 conflicts | **0 conflicts** |
| **Geometric Invariant Failures**| 0 failures | 0 failures | **0 failures** |

---

## 6. Verification, Integrity & Contamination Audits

1. **Discovery Consistency Audit** ([`reports/holdout_plan_03_discovery_consistency_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_discovery_consistency_audit.json)):
   - **33/33 checks PASSED** with 0 discrepancies.
2. **Static Code Contamination Audit**:
   - 38 production files and 35 test files scanned: **0 violations found**.
3. **Engine Freeze Verification** ([`reports/holdout_plan_03_engine_snapshot_post_e3b.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_post_e3b.json)):
   - All 38 production source files bit-for-bit identical to pre-evaluation snapshot (**`ZERO_DRIFT`**).
4. **Complete Test Suite**:
   - `pytest -q`: **334 passed** in 24.70s (0 failed, 0 regressions).
5. **Cryptographic Hashes**:
   ```powershell
   Path                                                    SHA-256 Hash
   ----                                                    ------------
   input/holdout_plan_02.dxf                               C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486 (UNTOUCHED)
   input/favour_ground_floor.dxf                           7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD (UNTOUCHED)
   input/holdout_plan_03.dxf                               9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (VERIFIED)
   C:\Users\joema\Documents\favour plan 03.dxf            9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (UNTOUCHED)
   ```
6. **Embargo Status**:
   - Strict shadow mode maintained.
   - Non-authorized Plan 03 files remain strictly sealed and unreferenced.
   - Zero wall-network reconstruction, host association, or completion was executed.

---

## 7. Disposition

Phase 1.5E3B discovery evaluation is complete, verified, and consistent. Stopping here for independent Codex verification before proceeding to wall-network reconstruction.
