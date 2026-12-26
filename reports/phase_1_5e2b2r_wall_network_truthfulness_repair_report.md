# Phase 1.5E2B2R: Holdout-01 Wall-Network Diagnostic Truthfulness and Conservative-Acceptance Repair Report

## 1. Executive Summary & Scope

Phase 1.5E2B2R executes targeted diagnostic truthfulness repairs and conservative topological acceptance rules on the architectural wall-network reconstruction engine, utilizing Holdout 01 (`input/holdout_plan_02.dxf`) as an authorized diagnostic case.

All operations were executed strictly within the mandated shadow-mode boundaries:
- **Zero DXF Mutations**: Source DXF files remain 100% bit-for-bit identical to their intake baselines.
- **Strict Plan 03 Embargo**: Neither sealed Plan 03 file (`favour plan 03.dxf` / `favour plan 03 .dxf`) was accessed, listed, hashed, opened, or parsed.
- **Stage Boundaries Maintained**: No opening-to-wall association, wall-network completion, semantic integration into ordinary validators, or automatic corrections were performed.
- **Generic Engineering**: No drawing-specific heuristics, handles, or filenames were hardcoded into production code. All rules are fully generic and verified across the complete test suite.

---

## 2. Integrity Verification Baseline

Before and after code modifications and reconstruction, cryptographic SHA-256 fingerprints were verified against the authoritative source manifest:

| Drawing Role | Relative Path | Verified SHA-256 Fingerprint | Status |
| :--- | :--- | :--- | :--- |
| **Diagnostic Holdout 01** | `input/holdout_plan_02.dxf` | `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | **VERIFIED UNTOUCHED** |
| **Regression Baseline** | `input/favour_ground_floor.dxf` | `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` | **VERIFIED UNTOUCHED** |
| **Sealed Plan 03** | `favour plan 03.dxf` | Embargo Active | **SEALED (ZERO ACCESS)** |
| **Sealed Plan 03 (Alt)** | `favour plan 03 .dxf` | Embargo Active | **SEALED (ZERO ACCESS)** |

---

## 3. Root-Cause Analysis and Diagnostic Repairs

### A. Thickness-Distribution Serialization Repair
- **Root Cause**: Line 422 of `src/cad_automation/assembly/wall_network.py` calculated thickness distribution dictionary keys using `key = f"{round(w.thickness_mm / 5.0) * 5.0}mm"`. Because Python 3 employs round-half-to-even bankers rounding, `round(112.5 / 5.0)` evaluated to `round(22.5) == 22`, yielding `110.0mm`. This incorrectly reported calibrated 112.5 mm partition walls under a non-existent 110 mm band.
- **Generic Repair**: Introduced `format_thickness_key(thickness_mm, clusters)`:
  - If recurring offset clusters with calibrated target thicknesses are provided, matches within 15.0 mm of the cluster target and formats to the calibrated nominal value.
  - Generically snaps to multiples of 2.5 mm when within 1.0 mm tolerance, correctly preserving fractional half-step architectural values such as 112.5 mm and 225.0 mm without midpoint rounding distortions.
- **Holdout 01 Outcome**:
  - `225.0mm`: 59 assemblies, 64,048.5 mm total centerline length.
  - `112.5mm`: 2 assemblies, 5,550.0 mm total centerline length.
  - Erroneous `110.0mm` key completely eliminated.

### B. AcceptedExtensionRecord Schema Expansion & Truthful Rationale
- **Root Cause**: In Phase 1.5E2B2, orthogonal junctions between partitions (112.5 mm) and exterior/structural walls (225.0 mm) were serialized with `thickness_agreement_mm: 112.5` and described in the rationale as `(thickness match: 225.0mm vs 112.5mm)`. Mislabelling a 112.5 mm discrepancy as a "match" was misleading.
- **Schema Expansion**: Added five explicit fields to `AcceptedExtensionRecord` and its serialized `to_dict()` output:
  - `thickness_relationship`: `"SAME_THICKNESS_BAND"` or `"CROSS_THICKNESS_JUNCTION"`.
  - `supporting_thickness_mm`: Float representing the thickness of the corroborating assembly.
  - `candidate_thickness_mm`: Float representing the candidate thickness.
  - `within_same_band`: Boolean flag (`abs(thick_diff) <= thickness_tol_mm`).
  - `cross_thickness_junction_evidence`: Optional string detailing the junction type and geometry when spanning distinct thickness bands.
- **Rationale Generation**:
  - Same-band extensions: `(thickness match: 225.0mm vs 225.0mm)`.
  - Cross-thickness junctions: `(cross-thickness junction: 225.0mm partition/wall meeting 112.5mm assembly)`.
  - Zero instances of thickness discrepancies labeled as matches.

### C. Re-evaluation & Conservative Demotion of Weak Short Stub
- **Root Cause**: Candidate `CAND-WALL-41F_420-22A97D` (length 225.0 mm, thickness 112.5 mm, aspect ratio 2.0) was previously accepted into the wall network purely on a single corner proximity (125.8 mm) to assembly `WALL-WALL-GEOM-074F3CFD` (225 mm). It possessed no opposite-end support, no bracketing between walls, no continuation, and no two-sided face contact. Accepting this stub prematurely absorbed primitive `41F` (a 7,900 mm line).
- **Conservative Acceptance Rule**:
  - In `_test_both_ends_cross_thickness_support()`, for cross-thickness junctions where `cand.length_mm <= 2.5 * cand.thickness_mm` or `cand.length_mm < 350.0mm`, corroboration is strictly required on **both** ends of the candidate centerline or via two-sided face contact.
  - If a short cross-thickness candidate connects to an existing wall at only one end while the opposite end terminates in open space without support, it is demoted to `DemotedCandidateRecord` with disposition `REVIEW_REQUIRED`.
- **Holdout 01 Outcome**:
  - `CAND-WALL-41F_420-22A97D` was successfully demoted to `REVIEW_REQUIRED` with reason: `Short cross-thickness candidate (length=225.0mm <= 2.5*t=281.2mm) lacks opposite-end corroboration or two-sided contact with supporting assembly WALL-WALL-GEOM-074F3CFD; demoted to REVIEW_REQUIRED`.
  - Wall assembly count updated from 62 to 61.
  - Layer `0` primitives absorbed reduced from 124 to 122.
  - Centerline length reduced from 69,823.5 mm to 69,598.5 mm.
  - Connected components reduced from 39 to 38.
  - Legitimate partition assemblies (`CAND-WALL-C4_C6-E5E8B6`, `CAND-WALL-125_126-33F35A`, and the two 2,775 mm seeds) remain fully accepted.

### D. Truthful Coverage Naming and Accounting
- **Root Cause**: The ratio of selected wall centerline length to the sum of eligible raw candidate-hypothesis lengths was previously labeled as `coverage_percentage`. This metric does not represent true planar/spatial wall span coverage because candidate hypotheses overlap extensively in raw discovery.
- **Reporting Repair**:
  - Added `candidate_hypothesis_length_selection_ratio` (28.61% on Holdout 01) to `coverage_diagnostics`.
  - Added `geometric_span_coverage: "NOT_AVAILABLE"` with an explicit `coverage_definition` string explaining that true geometric span coverage requires planar union deduplication of overlapping hypotheses.
  - Mapped `coverage_percentage` to `candidate_hypothesis_length_selection_ratio` for backward compatibility.
  - Updated SVG visualizer legend to: `Selection Ratio: 28.61% | Span Coverage: NOT_AVAILABLE`.

### E. Conflict Accounting Clarification
- **Accounting Separation**:
  - `rejected_conflict_count`: 14 candidates actively rejected during runtime seed-and-grow selection due to primitive exclusivity (their CAD entities had already been assigned to an earlier accepted assembly).
  - `candidates_actually_rejected_by_selection`: The 14 exact candidate IDs rejected at runtime.
  - `competitor_ids_referenced_by_accepted`: 29 candidate IDs statically identified during candidate discovery as overlapping with accepted candidates.
  - `competitor_ids_referenced_count`: 29.

### F. 4-Way Aperture Non-Interference Audit
An automated spatial audit was executed evaluating all 51 opening assemblies (17 doors, 34 windows) against the 61 accepted wall assemblies:

| Audit Classification Category | Count | Status | Notes |
| :--- | :---: | :---: | :--- |
| **Proper Centerline Crossing** | 0 | PASSED | Zero wall centerlines improperly intersect opening aperture bodies. |
| **Collinear Overlap (>25mm from jamb)** | 0 | PASSED | Zero wall segments run along opening spans. |
| **Permitted Endpoint Contact at Jamb** | 26 | PASSED | Clean architectural returns meeting opening frames within 25 mm jamb tolerance. |
| **No Contact** | 25 | PASSED | Free-standing openings or openings in unformed partitions. |
| **Total Openings Audited** | **51** | **PASSED** | **100% of opening assemblies accounted for with zero non-conformance.** |

---

## 4. Reconstructed Wall-Network Metrics Comparison

| Diagnostic Metric | Pre-Repair (E2B2 Frozen) | Post-Repair (E2B2R) | Net Delta | Architectural Assessment |
| :--- | :---: | :---: | :---: | :--- |
| **Wall Assemblies** | 62 | 61 | -1 | Demoted weak short cross-thickness stub `41F_420` |
| **Thickness Band 1 (225.0 mm)** | 59 (64,048.5 mm) | 59 (64,048.5 mm) | 0 | Exterior & structural walls fully preserved |
| **Thickness Band 2 (112.5 mm)** | 3 (5,775.0 mm)* | 2 (5,550.0 mm) | -1 | Exact 112.5 mm key; stub removed |
| **Total Centerline Length** | 69,823.5 mm | 69,598.5 mm | -225.0 mm | Removed 225.0 mm floating stub |
| **Total Primitives Used** | 124 | 122 | -2 | Primitives `41F` and `420` released |
| **Seeds (HIGH Candidates)** | 29 | 29 | 0 | Unambiguous seeds untouched |
| **Accepted Extensions** | 33 | 32 | -1 | Exactly 32 corroborations accepted |
| **Demoted Candidates** | 0 | 1 | +1 | `CAND-WALL-41F_420-22A97D` to `REVIEW_REQUIRED` |
| **Connected Components** | 39 | 38 | -1 | Floating stub component eliminated |
| **Runtime Conflict Rejections** | 15 | 14 | -1 | `41F_420` no longer competing against `1AA_41F` |
| **Selection Ratio** | 28.70% | 28.61% | -0.09% | Truthfully named selection ratio |
| **Geometric Span Coverage** | Misnamed 28.70% | `NOT_AVAILABLE` | N/A | Clarified pending planar union |
| **Topology Nodes** | 100 | 99 | -1 | Eliminated extraneous node |
| **Corner Nodes** | 17 | 17 | 0 | Core structural corners preserved |
| **Crossing Nodes** | 2 | 2 | 0 | Core crossings preserved |
| **Unresolved Junctions** | 80 | 79 | -1 | One stub endpoint eliminated |
| **Dead-End Endpoints** | 1 | 1 | 0 | Verified termination preserved |

*\* Note: In E2B2 frozen, Band 2 was incorrectly labeled as `110.0mm` due to round-to-even midpoint distortion.*

---

## 5. Verification Suite and Engine Snapshots

### Production Source Modifications Audit
Across the entire production engine (`src/cad_automation`), exactly two files were modified:
- `src/cad_automation/assembly/wall_network.py`: Added `format_thickness_key()`, `DemotedCandidateRecord`, schema expansion in `AcceptedExtensionRecord`, stub demotion logic in `_test_both_ends_cross_thickness_support()`, and truthful coverage/conflict accounting.
- `src/cad_automation/assembly/__init__.py`: Exported `DemotedCandidateRecord` and `format_thickness_key`.

All other 34 production source files remain identical:

| Snapshot File | Phase | Timestamp (UTC) | Source Files | Production Integrity |
| :--- | :--- | :--- | :---: | :---: |
| `reports/holdout_plan_02_engine_snapshot_pre_e2b2r_repair.json` | Pre-Repair | 2026-10-22T07:01:40Z | 36 | Verified Baseline |
| `reports/holdout_plan_02_engine_snapshot_post_e2b2r.json` | Post-Repair | 2026-10-22T09:11:52Z | 36 | 2 Modified, 34 Untouched |

### Automated Test Suite Execution
- **Full Test Suite**: 229 / 229 passed in 14.40s.
- **Production Assumption Audit**: `tests/test_production_assumption_audit.py` passed with 0 violations (no hardcoded dimensions, drawing names, or handles).
- **New Regression Tests**: `tests/test_wall_network_truthfulness_repair.py` (9 tests) verifying thickness serialization, schema expansion, stub demotion, bracketed partition acceptance, long partition acceptance, truthful coverage naming, conflict accounting, Holdout 01 consistency, and 51-opening non-interference audit.
- **Regression Drawing Baseline**: `input/favour_ground_floor.dxf` executed with 100% metric match (28 assemblies, 24 components, 56 primitives, 28,650.0 mm total length, zero regressions).

---

## 6. Authoritative Artifact Registry

The following authoritative diagnostic artifacts document Phase 1.5E2B2R:

1. **Reconstructed Wall Network JSON**: `reports/holdout_plan_02_wall_network.json`
2. **Reconstructed Wall Network SVG Overlay**: `reports/holdout_plan_02_wall_network.svg`
3. **Wall Network Consistency Audit JSON**: `reports/holdout_plan_02_wall_network_consistency_audit.json`
4. **Pre-Repair Engine Snapshot**: `reports/holdout_plan_02_engine_snapshot_pre_e2b2r_repair.json`
5. **Post-Repair Engine Snapshot**: `reports/holdout_plan_02_engine_snapshot_post_e2b2r.json`
6. **New Truthfulness Test Suite**: `tests/test_wall_network_truthfulness_repair.py`
7. **Phase Report**: `reports/phase_1_5e2b2r_wall_network_truthfulness_repair_report.md`
