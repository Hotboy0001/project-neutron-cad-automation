# Phase 1.5E3D1R: Holdout-02 Opening-Association Audit Truthfulness Closure Report

**Phase**: Phase 1.5E3D1R (Holdout-02 Opening-Association Audit Truthfulness Closure)  
**Execution Timestamp**: 2026-10-25T18:52:00Z  
**Status**: Completed, Verified & Ready for Independent Review  
**Target Drawing**: Holdout 02 (`holdout_plan_03.dxf`)  
**Authorized Source**: `C:\Users\joema\Documents\favour plan 03.dxf`  
**Source SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`  
**Execution Mode**: Strict Shadow Mode (Audit / Reporting Invariant Truthfulness Reconciliation)  
**Embargo Status**: 100% Preserved (Alternate Plan 03 sealed; no completion, semantic integration, or auto-correction)  

---

## 1. Executive Summary & Defect Remediation

During independent Codex review of Phase 1.5E3D1, an audit reporting inconsistency was identified in [`reports/holdout_plan_03_opening_association_consistency_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_association_consistency_audit.json):
1. **Defect**: The audit JSON declared an overall summary status of `PASSED`, while two internal boolean subchecks evaluated to `false`:
   - `unassigned_primitives_provenance_audit.provenance_verified: false`
   - `opening_dimensions_and_width_audit.width_distribution_truthfulness_verified: false`
2. **Root Cause**: The underlying audit generator carried legacy static checks tailored to the regression floor plan (`favour_ground_floor.dxf`), which expected exactly 16 unassigned handles and 33 300.0mm windows (+ 1 312.0mm window). For Holdout 02 (`holdout_plan_03.dxf`), whose verified upstream dependencies truthfully contain 12 unassigned handles and dynamic window widths of 604.0mm, 1,200.0mm, and 1,204.0mm, these hardcoded expectations evaluated to `false`.
3. **Remediation**:
   - Recomputed unassigned-primitive provenance dynamically against [`reports/holdout_plan_03_opening_clusters.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_clusters.json): verified exact 12-handle set equality (`12 == 12`), full record provenance, the exact 231 = 219 + 12 primitive balance equation, and strict mutual disjointness from assigned opening (219) and wall network (42) handles.
   - Recomputed width-distribution truthfulness dynamically across all 28 serialized opening assemblies without expecting any fixed width, count, object ID, or nominal assumption.
   - Removed obsolete legacy regression fields (`window_300mm_count`, `window_312mm_count`, `window_312mm_opening_id`, `window_312mm_actual_width`).
   - Enforced a fail-closed overall status: `PASSED` is permitted only when 100% of applicable subchecks are true.
   - Synchronized [`reports/holdout_plan_03_opening_wall_associations_report.md`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_wall_associations_report.md) and [`reports/phase_1_5e3d1_holdout_02_opening_wall_association_evaluation_report.md`](file:///C:/Users/joema/CAD-Automation/reports/phase_1_5e3d1_holdout_02_opening_wall_association_evaluation_report.md) to reflect the truthful dynamic audit.
   - Verified that zero production code or test code was modified, zero test contamination exists, the full test suite passes (334 passed), and all DXF cryptographic fingerprints remain bit-for-bit identical.

---

## 2. Exact Before / After Audit Comparison

[`reports/holdout_plan_03_opening_association_consistency_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_association_consistency_audit.json):

| Subcheck / Field | Pre-R State (Inconsistent) | Post-R State (Truthful & Verified) | Rationale & Verification Basis |
| :--- | :--- | :--- | :--- |
| `unassigned_provenance_verified` | `false` | **`true`** | Dynamically verified against `opening_clusters.json`: exact 12-handle equality, 231=219+12 balance, 0 overlaps. |
| `exact_handle_set_equality_verified` | Not evaluated | **`true`** | Exact match with upstream handles: `1B2`, `1B5`, `1CF`, `1E3`, `1F3`, `205`, `22A`, `239`, `23D`, `267`, `26A`, `290`. |
| `primitive_balance_verified` | Implicit | **`true`** | `231 source = 219 assigned + 12 unassigned` (diff = 0). |
| `disjoint_from_assigned_openings` | `true` | **`true`** | 0 overlapping handles between unassigned and 219 assigned opening primitives. |
| `disjoint_from_wall_network` | `true` | **`true`** | 0 overlapping handles between unassigned and 42 wall network primitives. |
| `width_distribution_truthfulness_verified` | `false` | **`true`** | Dynamically verified across all 28 assemblies; 12 doors (1x389.4mm, 11x824.2mm), 16 windows (5x604.0mm, 3x1200.0mm, 8x1204.0mm). |
| `window_300mm_count` | `0` | **Removed** | Obsolete regression field expecting 33 windows removed. |
| `window_312mm_count` | `0` | **Removed** | Obsolete regression field expecting 1 window removed. |
| `window_312mm_opening_id` | `null` | **Removed** | Obsolete regression field expecting specific regression object ID removed. |
| `total_doors_reconciled` | Implicit | **`true`** | `1 + 11 = 12` doors evaluated. |
| `total_windows_reconciled` | Implicit | **`true`** | `5 + 3 + 8 = 16` windows evaluated. |
| `host_candidate_non_contradiction_verified` | `true` | **`true`** | 0 selected hosts in rejected competitors; 0 score margin discrepancies. |
| `four_tier_confidence_separation_verified` | `true` | **`true`** | Continuous score, decision confidence, cluster confidence, final status. |
| **`audit_summary.status`** | `PASSED` *(Contradictory)* | **`PASSED`** *(Fail-Closed)* | Permitted only because all required subchecks are verified `true`. |

---

## 3. Authoritative Geometry & Metric Invariance

All association geometry, classifications, and metrics remain bit-for-bit identical to the verified Phase 1.5E3D1 evaluation:

- **Total Openings Evaluated**: **28 openings** (12 doors, 16 windows)
- **Status Accounting**:
  - `CONFIRMED_HOST`: **0**
  - `PROVISIONAL_HOST`: **10** (2 doors, 8 windows)
  - `AMBIGUOUS_HOST`: **1** (0 doors, 1 window)
  - `UNHOSTED_NETWORK_COVERAGE`: **6** (3 doors, 3 windows)
  - `REJECTED_OPENING_REVIEW`: **1** (1 door, 0 windows)
  - `REJECTED_GEOMETRIC_MISMATCH`: **10** (6 doors, 4 windows)
- **Host Walls**: Exactly 10 distinct host walls, each hosting exactly 1 opening.
- **Calibrated Thickness Agreement**: 100% of host walls (10/10) belong to the calibrated `112.5mm` partition thickness band.
- **Collision-Review Doors**: Quarantined without arbitrary selection (`OBJ-DOOR-GEOM-5DD0CD64` rejected review, `OBJ-DOOR-GEOM-6264E427` provisional host with partner dispute recorded).
- **Primitive Accounting Balance**: `231 source = 219 assigned + 12 unassigned` (diff = 0, `BALANCED`).
- **Visual Overlays**: [`reports/holdout_plan_03_opening_wall_associations.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_wall_associations.svg) and [`reports/holdout_plan_03_opening_gap_reconciliation.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_gap_reconciliation.svg) unchanged.

---

## 4. Code Freeze, Contamination & Cryptographic Verification

1. **Production Engine Freeze**:
   - All 38 production source files in `src/cad_automation/` verified bit-for-bit identical against [`reports/holdout_plan_03_engine_snapshot_pre_evaluation.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_pre_evaluation.json):
   - **`0` files drifted** out of 38 (**`ZERO_DRIFT`**).
2. **Static Code Contamination Scan**:
   - Scanned all 38 production source files and 35 test files for Holdout-02 tokens:
   - **`0` violations** (**`CLEAN_ZERO_CONTAMINATION`**).
3. **Full Regression Test Suite**:
   - `pytest -q`: **334 passed** in 23.93s (0 failed, 0 regressions).
4. **Target DXF Cryptographic Hashes**:
   ```
   input/holdout_plan_02.dxf                     : C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486 (UNTOUCHED)
   input/favour_ground_floor.dxf                 : 7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD (UNTOUCHED)
   input/holdout_plan_03.dxf                     : 9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (VERIFIED)
   C:\Users\joema\Documents\favour plan 03.dxf  : 9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (UNTOUCHED)
   ```
5. **Dependency Fingerprints**:
   - Wall Network: [`reports/holdout_plan_03_wall_network.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_network.json) (SHA-256 `5D782DD6C73D07EF9ACDE148C0217E38295604ADE520DF57A8E70EABCD5C210E`)
   - Opening Clusters: [`reports/holdout_plan_03_opening_clusters.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_clusters.json) (SHA-256 `FB0CD2F5A52FF9EDD7A5BDEDBF5BD4F0065D19CCE44E5E1FA5ED0A9C331B5A0F`)
6. **Embargo & Shadow-Mode Invariants**:
   - Strict shadow mode maintained.
   - Alternate Plan 03 files remain strictly sealed, uninspected, and forbidden.
   - Zero wall-network completion, semantic integration, or automatic correction was executed.

---

## 5. Disposition

Phase 1.5E3D1R opening-association audit truthfulness closure is complete, verified, and consistent. All audit subchecks evaluate truthfully to `true`, obsolete nominal fields have been removed, and the overall status is fail-closed `PASSED`. Stopping here for independent Codex verification before proceeding to wall-network completion.
