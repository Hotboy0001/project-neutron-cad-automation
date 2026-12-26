# Phase 1.5E3D1: Frozen Holdout-02 Opening-to-Wall Association Evaluation Report

**Phase**: Phase 1.5E3D1 (Frozen Holdout-02 Opening-to-Wall Association Evaluation)  
**Execution Timestamp**: 2026-10-25T18:41:00Z  
**Status**: Completed, Verified & Ready for Independent Review  
**Target Drawing**: Holdout 02 (`holdout_plan_03.dxf`)  
**Authorized Source**: `C:\Users\joema\Documents\favour plan 03.dxf`  
**Source SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`  
**Reconstructed Wall Network Dependency**: `reports/holdout_plan_03_wall_network.json` (SHA-256: `5D782DD6C73D07EF9ACDE148C0217E38295604ADE520DF57A8E70EABCD5C210E`)  
**Opening Clusters Dependency**: `reports/holdout_plan_03_opening_clusters.json` (SHA-256: `FB0CD2F5A52FF9EDD7A5BDEDBF5BD4F0065D19CCE44E5E1FA5ED0A9C331B5A0F`)  
**Execution Mode**: Strict Shadow Mode (Association and Invariant Verification Only)  
**Embargo Status**: 100% Preserved (Alternate Plan 03 sealed; no completion, semantic integration, or auto-correction)  

---

## 1. Executive Summary

Phase 1.5E3D1 executes untuned, frozen opening-to-wall host association and gap reconciliation on Holdout 02 (`holdout_plan_03.dxf`). Evaluating against the 20 conservatively reconstructed wall assemblies and 28 verified opening assemblies (12 doors, 16 windows), the association engine maintained all core evaluation invariants:

1. **Engine Freeze & Provenance**: Verified all 38 production source files bit-for-bit identical to the pre-evaluation snapshot ([`reports/holdout_plan_03_engine_snapshot_post_e3d1.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_post_e3d1.json)). Input artifact dependencies were bound to verified SHA-256 hashes with zero cross-drawing contamination.
2. **Strict Shadow Mode (Zero Network Mutation)**: Zero wall assemblies were extended, split, merged, or completed. Zero opening primitives were consumed or altered (`wall_topology_altered: false`, `primitives_consumed_or_altered: 0`).
3. **Truthful Host Association Statuses**: Refused to manufacture artificial confirmed hosts where the conservative seed network is incomplete. The 28 openings evaluated to:
   - **`CONFIRMED_HOST`**: **0** (Consistent with conservative seed network state prior to completion)
   - **`PROVISIONAL_HOST`**: **10** (2 doors, 8 windows; valid longitudinal corridor fit projecting beyond wall ends)
   - **`AMBIGUOUS_HOST`**: **1** (0 doors, 1 window; two competitive candidate walls with close margin)
   - **`UNHOSTED_NETWORK_COVERAGE`**: **6** (3 doors, 3 windows; in unbuilt sectors >1,500mm from walls)
   - **`REJECTED_OPENING_REVIEW`**: **1** (1 door, 0 windows; collision-review door quarantined)
   - **`REJECTED_GEOMETRIC_MISMATCH`**: **10** (6 doors, 4 windows; perpendicular orientation or offset > corridor)
4. **Collision Review Door Findings Preserved**: `OBJ-DOOR-GEOM-5DD0CD64` and `OBJ-DOOR-GEOM-6264E427` (the material door collision pair) were preserved under review/quarantine without arbitrary selection:
   - `OBJ-DOOR-GEOM-5DD0CD64`: `REJECTED_OPENING_REVIEW` (`host_wall_id: null`, confidence 0.50)
   - `OBJ-DOOR-GEOM-6264E427`: `PROVISIONAL_HOST` (`host_wall_id: WALL-WALL-GEOM-91D75C47`, provisional dispute recorded)
5. **Full Primitive Accounting & Unassigned Disjointness**: Carried all 12 unassigned opening primitives from the opening clusters dependency. Complete accounting balanced exactly: 231 source primitives = 219 assigned + 12 unassigned (diff = 0). Unassigned primitives are strictly disjoint from assigned opening primitives and wall network primitives.
6. **Separation of Four Confidence Concepts**: Successfully serialized continuous geometric candidate scores, categorical decision confidence/bands, upstream cluster confidence, and final association statuses across all 28 association records.

---

## 2. Opening-to-Wall Association Status Matrix

Evaluated via [`reports/holdout_plan_03_opening_wall_associations.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_wall_associations.json) and [`reports/holdout_plan_03_opening_wall_associations_report.md`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_wall_associations_report.md):

| Diagnostic Status | Total | Doors | Windows | Percentage | Definition & Architectural Rationale |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`CONFIRMED_HOST`** | **0** | 0 | 0 | 0.0% | Opening aperture fully contained within host wall span (zero in conservative incomplete network). |
| **`PROVISIONAL_HOST`** | **10** | 2 | 8 | 35.7% | High longitudinal alignment and corridor fit, but aperture projects outside reconstructed wall end. |
| **`AMBIGUOUS_HOST`** | **1** | 0 | 1 | 3.6% | Opening has multiple viable host walls with competitive geometric scores (margin ≤ 0.10). |
| **`UNHOSTED_NETWORK_COVERAGE`** | **6** | 3 | 3 | 21.4% | Opening located in floor plan sector without reconstructed wall coverage (>1,500mm from nearest wall). |
| **`REJECTED_OPENING_REVIEW`** | **1** | 1 | 0 | 3.6% | `OBJ-DOOR-GEOM-5DD0CD64`: Review-band opening quarantined from host wall confirmation. |
| **`REJECTED_GEOMETRIC_MISMATCH`**| **10** | 6 | 4 | 35.7% | Nearest wall exists (≤800mm), but aperture orientation is transverse (>45°) or offset exceeds corridor. |
| **Total Evaluated Openings** | **28** | **12** | **16** | **100.0%** | Exact 28-opening reconciliation. |

---

## 3. Host Assignment & Topological Safety Invariants

### 3.1 Host Exclusivity & Distinct Projected Spans
- **Host Walls Utilized**: Exactly 10 distinct reconstructed wall assemblies serve as hosts.
- **One Host Per Opening**: Every assigned opening has exactly one host wall (`host_wall_id` is a unique string).
- **One Opening Per Host Wall**: Every host wall hosts exactly one opening:
  1. `WALL-WALL-GEOM-91D75C47`: `OBJ-DOOR-GEOM-6264E427` (thickness: 112.5mm, length: 731.0mm)
  2. `WALL-WALL-GEOM-FBF175A4`: `OBJ-DOOR-GEOM-216C7A8A` (thickness: 112.5mm, length: 850.0mm)
  3. `WALL-WALL-GEOM-732AF5C2`: `OBJ-WINDOW-GEOM-4FA42B65` (thickness: 112.5mm, length: 803.0mm)
  4. `WALL-WALL-GEOM-91D0A883`: `OBJ-WINDOW-GEOM-A0C09B7C` (thickness: 112.5mm, length: 663.5mm)
  5. `WALL-WALL-GEOM-123E3377`: `OBJ-WINDOW-GEOM-10D7B59F` (thickness: 112.5mm, length: 1,288.5mm)
  6. `WALL-WALL-GEOM-2E745B7D`: `OBJ-WINDOW-GEOM-B29710D2` (thickness: 112.5mm, length: 904.5mm)
  7. `WALL-WALL-GEOM-C4BFABDA`: `OBJ-WINDOW-GEOM-851A3F7D` (thickness: 112.5mm, length: 1,288.5mm)
  8. `WALL-WALL-GEOM-EF5B561F`: `OBJ-WINDOW-GEOM-AFE6CD09` (thickness: 112.5mm, length: 1,003.5mm)
  9. `WALL-WALL-GEOM-23602D5F`: `OBJ-WINDOW-GEOM-7952E1A3` (thickness: 112.5mm, length: 1,125.5mm)
  10. `WALL-WALL-GEOM-F923B338`: `OBJ-WINDOW-GEOM-E9B1A295` (thickness: 112.5mm, length: 622.5mm)
- **Zero Spatial Host Conflicts**: Because each host wall receives at most one opening, zero overlapping projected spans exist along any host wall.

### 3.2 Thickness Agreement
- **Calibrated Thickness Band**: 100% of host walls (10/10) belong to the calibrated `112.5mm` partition thickness band.
- **Host Wall Confidence Distribution**: `HIGH`: 9 assemblies, `HIGH_AMBIGUOUS`: 1 assembly (`WALL-WALL-GEOM-FBF175A4`).

### 3.3 Candidate Evaluation Non-Contradiction
- Audited across all 28 associations: **0 selected hosts appear among rejected competing candidates**.
- Score margins are exact and verified (0 margin discrepancies).

---

## 4. Multi-Candidate and Review Openings Ledger

### 4.1 Collision-Review Door Pair
1. **`OBJ-DOOR-GEOM-5DD0CD64`**:
   - Status: `REJECTED_OPENING_REVIEW`
   - Upstream Cluster Confidence: 0.50 (`REVIEW`)
   - Decision Confidence: 0.50 (`REVIEW`)
   - Host Wall ID: `null`
   - Geometric Evidence: Aperture width 389.4mm (<600mm), material collision with `OBJ-DOOR-GEOM-6264E427` (center distance 586.1mm, bounding box overlap 42,245.0 mm²). Quarantined.
2. **`OBJ-DOOR-GEOM-6264E427`**:
   - Status: `PROVISIONAL_HOST`
   - Upstream Cluster Confidence: 0.80 (`HIGH`)
   - Decision Confidence: 0.75 (`MEDIUM`)
   - Host Wall ID: `WALL-WALL-GEOM-91D75C47`
   - Geometric Evidence: Aperture width 824.2mm, geometric score 0.537. Provisional status explicitly records the collision partner dispute.

### 4.2 Ambiguous Opening
1. **`OBJ-WINDOW-GEOM-581C2A07`**:
   - Status: `AMBIGUOUS_HOST`
   - Upstream Cluster Confidence: 0.85 (`HIGH`)
   - Decision Confidence: 0.70 (`MEDIUM`)
   - Host Wall ID: `null`
   - Competing Candidates: `WALL-WALL-GEOM-91D75C47` (score 0.75) vs `WALL-WALL-GEOM-FA351FBF` (score 0.75)
   - Score Margin: `0.000` (<= 0.10 threshold) -> Ambiguity preserved truthfully without arbitrary host election.

---

## 5. Opening Dimensions & Dynamic Width Distribution

Dimensions are extracted directly from geometry without nominal bin collapsing:

### 5.1 Window Widths (16 Windows)
| Width Band | Actual Measurement | Count | Percentage | Representative Opening IDs |
| :--- | :---: | :---: | :---: | :--- |
| `604.0mm` | 604.0mm | 5 | 31.2% | `OBJ-WINDOW-GEOM-4FA42B65`, `OBJ-WINDOW-GEOM-EC862C6C`, `OBJ-WINDOW-GEOM-8C98AF93`, `OBJ-WINDOW-GEOM-709122E9`, `OBJ-WINDOW-GEOM-581C2A07` |
| `1200.0mm` | 1200.0mm | 3 | 18.8% | `OBJ-WINDOW-GEOM-AFE6CD09`, `OBJ-WINDOW-GEOM-7952E1A3`, `OBJ-WINDOW-GEOM-B87BE43E` |
| `1204.0mm` | 1204.0mm | 8 | 50.0% | `OBJ-WINDOW-GEOM-A0C09B7C`, `OBJ-WINDOW-GEOM-10D7B59F`, `OBJ-WINDOW-GEOM-B29710D2`, `OBJ-WINDOW-GEOM-851A3F7D`, `OBJ-WINDOW-GEOM-E9B1A295`, `OBJ-WINDOW-GEOM-F5C2DE6F`, `OBJ-WINDOW-GEOM-61774476`, `OBJ-WINDOW-GEOM-05E20792` |

### 5.2 Door Widths (12 Doors)
| Width Band | Actual Measurement | Count | Percentage | Representative Opening IDs |
| :--- | :---: | :---: | :---: | :--- |
| `389.4mm` | 389.4mm | 1 | 8.3% | `OBJ-DOOR-GEOM-5DD0CD64` (Collision-review narrow door) |
| `824.2mm` | 824.2mm | 11 | 91.7% | `OBJ-DOOR-GEOM-6264E427`, `OBJ-DOOR-GEOM-216C7A8A`, `OBJ-DOOR-GEOM-D0EB6D75`, `OBJ-DOOR-GEOM-B286295C`, `OBJ-DOOR-GEOM-EFDD232D`, etc. |

---

## 6. Complete Primitive Accounting & Unassigned Provenance

Complete 231-primitive source accounting balances with zero discrepancies:

| Accounting Metric | Value | Reference / Audit Source |
| :--- | :---: | :--- |
| `source_opening_primitive_total` | **231** | Primitives on DOORS (183) and WINDOWS (48) layers |
| `door_candidate_primitive_total` | **183** | Primitives on DOORS layer |
| `window_candidate_primitive_total` | **48** | Primitives on WINDOWS layer |
| `assembly_assigned_primitive_total` | **219** | Primitives assigned to opening assemblies |
| `unassigned_opening_primitive_total` | **12** | Unassigned primitives carried from clusters |
| `accounting_difference` | **0** | `231 - (219 + 12) = 0` |
| `accounting_status` | **BALANCED** | Verified invariant |
| `wall_primitive_total` | **42** | Contributing primitives in reconstructed wall network |
| `primitives_consumed_or_altered` | **0** | Zero primitive mutation in shadow mode |
| `wall_topology_altered` | **False** | Zero wall network extension/splitting |

### 6.1 Unassigned Primitives Provenance & Disjointness
The 12 unassigned opening primitives (`1B2`, `1B5`, `1CF`, `1E3`, `1F3`, `205`, `22A`, `239`, `23D`, `267`, `26A`, `290`) comprise 11 wall reveal ticks (50.0-60.0mm) along outer faces and 1 point-length frame detail (`22A`).
- **Disjoint from Assigned Openings**: `unassigned ∩ assigned = ∅` (0 overlapping handles).
- **Disjoint from Reconstructed Walls**: `unassigned ∩ walls = ∅` (0 overlapping handles).

---

## 7. Cross-Drawing Association Comparison

| Diagnostic Metric | Regression (`favour_ground_floor.dxf`) | Holdout-01 (`holdout_plan_02.dxf`) | Holdout-02 (`holdout_plan_03.dxf`) |
| :--- | :--- | :--- | :--- |
| **Total Openings Evaluated** | 50 (16 doors, 34 windows) | 51 (17 doors, 34 windows) | **28 (12 doors, 16 windows)** |
| **CONFIRMED_HOST** | 0 (0.0%) | 0 (0.0%) | **0 (0.0%)** |
| **PROVISIONAL_HOST** | 11 (22.0%) | 9 (17.6%) | **10 (35.7%)** |
| **AMBIGUOUS_HOST** | 24 (48.0%) | 26 (51.0%) | **1 (3.6%)** |
| **UNHOSTED_NETWORK_COVERAGE** | 1 (2.0%) | 1 (2.0%) | **6 (21.4%)** |
| **REJECTED_OPENING_REVIEW** | 1 (2.0%) | 2 (3.9%) | **1 (3.6%)** |
| **REJECTED_GEOMETRIC_MISMATCH** | 13 (26.0%) | 13 (25.5%) | **10 (35.7%)** |
| **Host Wall Thickness Agreement** | 100% (225.0mm) | 100% (225.0mm) | **100% (112.5mm)** |
| **Unassigned Opening Primitives**| 16 primitives | 16 primitives | **12 primitives** |
| **Accounting Balance Status** | BALANCED (Diff = 0) | BALANCED (Diff = 0) | **BALANCED (Diff = 0)** |

---

## 8. Verification, Integrity & Embargo Ledger

1. **Structured Consistency Audit** ([`reports/holdout_plan_03_opening_association_consistency_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_association_consistency_audit.json)):
   - **Status**: **`PASSED`** (fail-closed evaluation: 100% of applicable subchecks true).
   - **Unassigned Provenance Verified**: `true` (dynamically verified against opening clusters dependency; exact 12-handle set equality, 231 = 219 + 12 balance, disjointness from assigned opening and wall handles).
   - **Width Distribution Truthfulness Verified**: `true` (dynamically verified from all 28 serialized assemblies without nominal bias; 12 doors [1x389.4mm, 11x824.2mm], 16 windows [5x604.0mm, 3x1200.0mm, 8x1204.0mm]).
   - **Candidate Non-Contradiction Verified**: `true` (0 selected hosts among rejected competitors, 0 score margin discrepancies).
   - **Four-Tier Confidence Separation Verified**: `true` (continuous geometric score, categorical decision confidence, upstream cluster confidence, final status).
2. **Static Code Contamination Audit**:
   - 38 production source files and 35 test files scanned: **`CLEAN_ZERO_CONTAMINATION`** (0 occurrences).
3. **Engine Freeze Verification** ([`reports/holdout_plan_03_engine_snapshot_post_e3d1.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_post_e3d1.json)):
   - All 38 production source files verified bit-for-bit identical to pre-evaluation snapshot (**`ZERO_DRIFT`**).
4. **Complete Regression Test Suite**:
   - `pytest -q`: **334 passed** in 24.36s (0 failed, 0 regressions).
5. **Cryptographic Fingerprints**:
   ```
   input/holdout_plan_02.dxf                     : C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486 (UNTOUCHED)
   input/favour_ground_floor.dxf                 : 7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD (UNTOUCHED)
   input/holdout_plan_03.dxf                     : 9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (VERIFIED)
   C:\Users\joema\Documents\favour plan 03.dxf  : 9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (UNTOUCHED)
   ```
6. **Embargo Status**:
   - Strict shadow mode maintained.
   - Non-authorized Plan 03 drawings remain strictly sealed and forbidden.
   - Zero wall-network completion (`complete-wall-network`), semantic integration, or automatic correction was performed.

---

## 9. Generated Phase Artifacts

- [**Opening-to-Wall Associations JSON**](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_wall_associations.json)
- [**Opening-to-Wall Associations SVG**](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_wall_associations.svg)
- [**Gap Reconciliation SVG**](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_gap_reconciliation.svg)
- [**Opening Associations Markdown Report**](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_wall_associations_report.md)
- [**Association Consistency Audit JSON**](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_association_consistency_audit.json)
- [**Post-E3D1 Engine Snapshot**](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_post_e3d1.json)
- [**Phase 1.5E3D1 Evaluation Report**](file:///C:/Users/joema/CAD-Automation/reports/phase_1_5e3d1_holdout_02_opening_wall_association_evaluation_report.md)

---

## 10. Disposition

Phase 1.5E3D1 frozen opening-to-wall association evaluation is complete, verified, and consistent. Stopping here for independent Codex verification before proceeding to wall-network completion.
