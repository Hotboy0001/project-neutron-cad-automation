# Phase 1.5E3C1: Frozen Holdout-02 Wall-Network Reconstruction Evaluation Report

**Phase**: Phase 1.5E3C1 (Frozen Holdout-02 Wall-Network Reconstruction Evaluation)  
**Execution Timestamp**: 2026-10-25T18:20:00Z  
**Status**: Completed, Verified & Ready for Independent Review  
**Target Drawing**: Holdout 02 (`holdout_plan_03.dxf`)  
**Authorized Source**: `C:\Users\joema\Documents\favour plan 03.dxf`  
**Source SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`  
**Execution Mode**: Strict Shadow Mode (Conservative seed acceptance & aperture non-interference evaluation)  
**Embargo Status**: 100% Preserved (Alternate Plan 03 sealed; no opening association, completion, or auto-correction)  

---

## 1. Executive Summary

Phase 1.5E3C1 executes conservative, untuned wall-network reconstruction on Holdout 02 (`holdout_plan_03.dxf`) using the verified candidate geometry from Phase 1.5E3B and the frozen production engine. All evaluation invariants were strictly maintained:
1. **Engine Freeze**: Verified all 38 production source files bit-for-bit identical to the pre-evaluation snapshot before and after execution ([`reports/holdout_plan_03_engine_snapshot_post_e3c1.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_post_e3c1.json)). Zero production or test code changes were made.
2. **Conservative Seed Acceptance**: Reconstructed 20 wall assemblies totaling 19,038.5 mm of centerline from 42 unique primitives. Enforced primitive exclusivity, calibrated 112.5 mm thickness agreement, and rejected 4 conflicting candidate hypotheses.
3. **Four-Way Aperture Interference Verification**: Audited all 560 pairs (20 reconstructed wall assemblies × 28 opening assemblies): exactly **0 proper centerline crossings**, **0 collinear aperture-interior overlaps**, **14 permitted jamb endpoint contacts**, and **546 safe/no contact** ([`reports/holdout_plan_03_wall_network_aperture_interference_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_network_aperture_interference_audit.json)). Verdict: **`PASSED_ZERO_WALL_APERTURE_INTERFERENCE`**.
4. **Truthful Coverage Terminology**: Candidate-hypothesis selection ratio is truthfully serialized as **13.06%**, and geometric span coverage is explicitly recorded as **`NOT_AVAILABLE`** (no planar spatial-union denominator).
5. **Zero Contamination**: Static contamination scans across all 38 production files and 35 test files confirmed 0 occurrences of Holdout-02 identifiers or expectations. All 334 tests passed unchanged.

---

## 2. Reconstructed Wall-Network Metrics & Accounting

Executing `reconstruct-wall-network` on `holdout_plan_03.dxf` ([`reports/holdout_plan_03_wall_network.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_network.json)):

### 2.1 Reconstructed Network Totals
- **Reconstructed Wall Assemblies**: **20 assemblies**
- **Contributing CAD Primitives Used**: **42 primitives**
- **Total Reconstructed Centerline Length**: **19,038.5 mm**
- **Connected Components Count**: **12 components**
  - Component sizes: `[2, 2, 1, 2, 3, 2, 2, 1, 1, 1, 2, 1]`
  - Largest component: 3 assemblies (3,045.0 mm)
  - Isolated assemblies: 5 assemblies
- **Provisional Opening Gaps Formed**: 2 gaps
- **Long Gap Decisions Evaluated**: 66 decisions
- **Weak Stubs Demoted**: 0 demotions (zero weak short stubs or casing geometry admitted as walls)

### 2.2 Accepted Candidate Provenance
- **Seeds (HIGH Confidence)**: **15 candidates** (100% unambiguous, multiplicity = 1)
- **Corroborated Ambiguous Extensions**: **6 candidates**
  - All 6 extensions are typed `SAME_THICKNESS_BAND` corroborated by 90.0° Corner junctions with supporting assemblies:
    1. `CAND-WALL-DB_DE-6EF4C3`: Corroborated by Corner junction with `WALL-WALL-GEOM-39E5BDC6` (112.5mm vs 112.5mm)
    2. `CAND-WALL-7D_85-8FE99E`: Corroborated by Corner junction with `WALL-WALL-GEOM-E6C6E471` (112.5mm vs 112.5mm)
    3. `CAND-WALL-9C_A4-6E60D9`: Corroborated by Corner junction with `WALL-WALL-GEOM-FBF175A4` (112.5mm vs 112.5mm)
    4. `CAND-WALL-7E_86-DDEAD7`: Corroborated by Corner junction with `WALL-WALL-GEOM-E3266430` (112.5mm vs 112.5mm)
    5. `CAND-WALL-DF_E1-82E4B9`: Corroborated by Corner junction with `WALL-WALL-GEOM-423565B4` (112.5mm vs 112.5mm)
    6. `CAND-WALL-222_224-28B368`: Corroborated by Corner junction with `WALL-WALL-GEOM-E3266430` (112.5mm vs 112.5mm)
- **Conflicting Candidates Rejected by Primitive Exclusivity**: **4 candidates**
  - `CAND-WALL-224_93-92C0BB`
  - `CAND-WALL-32D_9C-20799B`
  - `CAND-WALL-7C_85-0F6ECA`
  - `CAND-WALL-7F_86-C92C73`
- **Competitors Referenced by Accepted Walls**: 10 candidates

### 2.3 Calibrated Thickness Distribution
- **`112.5mm` Band**: **20 assemblies** (100.0% of network, **19,038.5 mm**)
- **Other Bands**: 0 assemblies (No spurious or uncalibrated thickness bands)

### 2.4 Topology Nodes Breakdown
- Total Nodes: **32 nodes**
  - `UNRESOLVED_JUNCTION`: 18 nodes (branches awaiting potential T/L connection)
  - `CORNER`: 8 nodes (confirmed 90.0° corner junctions)
  - `OPENING_GAP`: 4 nodes (2 opening gap endpoints)
  - `ENDPOINT`: 2 nodes (free endpoints)
- Endpoint Accounting: `2 * 20 = 40` total physical endpoints:
  - 18 in unresolved junctions + 2 free endpoints + 20 in confirmed corners / opening gaps.

---

## 3. Four-Way Aperture Interference Audit

Audited via [`reports/holdout_plan_03_wall_network_aperture_interference_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_network_aperture_interference_audit.json) across all 20 reconstructed wall assemblies and all 28 verified opening assemblies (12 doors + 16 windows = 560 pairs):

| Interaction Classification | Count | Definition & Requirement | Audit Status |
| :--- | :---: | :--- | :--- |
| **Proper Centerline Crossing** | **0** | Transverse intersection (>45°) penetrating aperture interior | **PASSED (0 violations)** |
| **Collinear Aperture-Interior Overlap** | **0** | Wall centerline running collinear within aperture interior (>5mm) | **PASSED (0 overlaps)** |
| **Permitted Endpoint Contact at Jamb** | **14** | Wall terminates precisely at opening jamb frame boundary | **VERIFIED (Valid structural contact)** |
| **Safe / No Contact** | **546** | Wall is spatially separated from opening aperture | **VERIFIED** |
| **Total Evaluated Pairs** | **560** | `20 walls * 28 opening assemblies` | **100% Evaluated** |

**Audit Verdict**: **`PASSED_ZERO_WALL_APERTURE_INTERFERENCE`**  
Zero proper centerline crossings and zero collinear aperture-interior overlaps exist across all 20 accepted reconstructed wall assemblies.

---

## 4. Truthful Coverage & Spatial Distribution

- **Selected Wall Length**: `19,038.5 mm`
- **Eligible Candidate-Hypothesis Length**: `145,732.5 mm`
- **Candidate-Hypothesis Selection Ratio**: **`13.06%`**
- **Geometric Span Coverage**: **`NOT_AVAILABLE`**  
  *Audit Definition*: `candidate_hypothesis_length_selection_ratio` measures selected wall centerline length divided by the sum of eligible raw candidate-hypothesis lengths. True geometric span coverage is serialized as `NOT_AVAILABLE` without planar union deduplication of overlapping candidate hypotheses.
- **Spatial Quadrant Distribution**:
  - `NW`: 4 assemblies (5,754.0 mm)
  - `NE`: 3 assemblies (3,036.5 mm)
  - `SW`: 7 assemblies (6,061.0 mm)
  - `SE`: 6 assemblies (4,187.0 mm)

---

## 5. Aggregate Cross-Drawing Reconstruction Comparison

| Metric | Regression (`favour_ground_floor.dxf`) | Holdout-01 (`holdout_plan_02.dxf`) | Holdout-02 (`holdout_plan_03.dxf`) |
| :--- | :--- | :--- | :--- |
| **Evaluated Linear Primitives**| 840 primitives | 714 primitives | **390 primitives** |
| **Accepted Seed Walls** | 28 assemblies | 61 assemblies | **20 assemblies** |
| **Contributing Primitives** | 56 primitives | 122 primitives | **42 primitives** |
| **Centerline Length** | 28,650.0 mm | 69,598.5 mm | **19,038.5 mm** |
| **Dominant Thickness Band** | 225.0 mm | 225.0 mm | **112.5 mm** |
| **Connected Components** | 22 components | 38 components | **12 components** |
| **Candidate Selection Ratio** | 5.39% | 28.61% | **13.06%** |
| **Geometric Span Coverage** | `NOT_AVAILABLE` | `NOT_AVAILABLE` | **`NOT_AVAILABLE`** |
| **Aperture Crossings** | 0 crossings | 0 crossings | **0 crossings** |
| **Aperture Collinear Overlaps** | 0 overlaps | 1 overlap (seed review) | **0 overlaps** |
| **Aperture Interference Verdict** | `PASSED_ZERO_NEW_WALL_INTERFERENCE` | `PASSED_ZERO_NEW_WALL_INTERFERENCE` | **`PASSED_ZERO_WALL_APERTURE_INTERFERENCE`** |

---

## 6. Verification, Integrity & Embargo Ledger

1. **Wall Network Consistency Audit** ([`reports/holdout_plan_03_wall_network_consistency_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_network_consistency_audit.json)):
   - **Status**: **`PASSED`** (Stage truthfulness, thickness bands, extensions, stubs, conflicts, aperture non-interference, coverage truthfulness, and topology verified).
2. **Aperture Interference Audit** ([`reports/holdout_plan_03_wall_network_aperture_interference_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_wall_network_aperture_interference_audit.json)):
   - **Status**: **`PASSED_ZERO_WALL_APERTURE_INTERFERENCE`** (Producing command `reconstruct-wall-network`, 20 reconstructed wall assemblies evaluated, 560 pairs evaluated, 0 crossings, 0 overlaps).
3. **Static Code Contamination Audit**:
   - 38 production files and 35 test files scanned: **`CLEAN_ZERO_CONTAMINATION`** (0 occurrences).
4. **Engine Freeze Verification** ([`reports/holdout_plan_03_engine_snapshot_post_e3c1.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_post_e3c1.json)):
   - All 38 production files verified identical to pre-evaluation snapshot (**`ZERO_DRIFT`**).
5. **Complete Test Suite**:
   - `pytest -q`: **334 passed** in 23.39s (0 failed, 0 regressions).
6. **Cryptographic Hashes**:
   ```powershell
   Path                                                    SHA-256 Hash
   ----                                                    ------------
   input/holdout_plan_02.dxf                               C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486 (UNTOUCHED)
   input/favour_ground_floor.dxf                           7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD (UNTOUCHED)
   input/holdout_plan_03.dxf                               9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (VERIFIED)
   C:\Users\joema\Documents\favour plan 03.dxf            9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (UNTOUCHED)
   ```
7. **Embargo Status**:
   - Strict shadow mode maintained.
   - Non-authorized Plan 03 files remain strictly sealed and unreferenced.
   - Zero opening-to-wall host association, network completion, semantic integration, or automatic correction was executed.

---

## 7. Disposition

Phase 1.5E3C1 wall-network reconstruction evaluation is complete, verified, and consistent. Stopping here for independent Codex verification before proceeding to opening-to-wall association.
