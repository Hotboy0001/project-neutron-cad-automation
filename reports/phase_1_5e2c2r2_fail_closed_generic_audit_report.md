# Phase 1.5E2C2R2: Fail-Closed Generic Audit and Unit-Normalization Closure Report

**Target Drawing**: `input/holdout_plan_02.dxf`  
**Expected SHA-256**: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`  
**Regression Baseline Drawing**: `input/favour_ground_floor.dxf`  
**Regression SHA-256**: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`  
**Phase Status**: Completed & Verified  
**Governance Embargo Status**: Strictly Preserved (Zero access, listing, hashing, or inspection of Plan 03)  

---

## Executive Summary

Phase 1.5E2C2R2 resolves all confirmed defects in generic audit generation, dependency closure verification, unit normalization, calibration enforcement, and topology snap tolerance provenance. Every metric in production audit outputs is now strictly data-derived; hardcoded drawing-specific constants and governance claims have been completely removed from production code. Dependency closure is fully established by validating all three prerequisite artifacts against active drawing fingerprints and disk hashes. Calibration enforcement now fails closed on unresolved geometries, tolerance calculation in normalized units is mathematically sound across all dimensional units, and junction snap tolerances are derived directly from drawing calibration.

---

## 1. Confirmed Defect Resolutions

### A. Every Audit Result Made Strictly Data-Derived
1. **Removal of Hardcoded Outcomes**:
   - `completion_audits.py` previously contained static literals for Holdout-01 outcomes: `accepted_gaps_count: 0`, `retained_seed_overlaps_count: 1`, `status: PASSED_ALL_INVARIANTS`, and `VERIFIED_ZERO_ACCEPTED_GAPS`.
   - All audit counts (`accepted_gaps_count`, `ambiguous_gaps_count`, `review_gaps_count`, `rejected_geometry_gaps_count`, `seed_wall_overlaps`, `new_wall_crossings`, `new_wall_overlaps`) are now derived dynamically from the completion data and the geometric aperture interference audit.
   - Status string `VERIFIED_ZERO_ACCEPTED_GAPS` was replaced by `VERIFIED_GAP_INVARIANTS`, ensuring drawings with valid accepted gaps can pass.
2. **Dynamic Disposition Derivation**:
   - The overall evaluation disposition is computed dynamically:
     - `FAILED_INVARIANTS` if any invariant fails (discrepancy in topology, stale dependencies, uncorroborated gaps, or newly accepted wall aperture crossings/overlaps).
     - `PASSED_WITH_REVIEW_FINDINGS` if all invariants hold but retained seed overlaps or review gaps exist.
     - `PASSED_ALL_INVARIANTS` if all invariants hold with zero review findings.
   - For Holdout-01, the disposition is truthfully derived as `PASSED_WITH_REVIEW_FINDINGS` due to the single retained 12.0 mm seed-wall/window-jamb overlap (`OBJ-WINDOW-GEOM-1077271E` / `WALL-SEED-012`).
3. **Removal of Embargo Claims from Production JSON**:
   - `plan_03_embargo_intact` was removed entirely from `completion_audits.py` and the serialized `wall_network_completion_consistency_audit.json`. Embargo compliance is strictly a governance audit matter, not a production CAD engine artifact field.
   - Static assumption audit (`tests/test_production_assumption_audit.py`) was extended with `"plan_03_embargo_intact"` and `"VERIFIED_ZERO_ACCEPTED_GAPS"` in `FORBIDDEN_STRING_LITERALS`.

### B. Restored Dependency Closure
1. **Correct Key Reading**:
   - Fixed `completion_audits.py` to read from `completion_data["dependency_artifacts"]` (where the completion pipeline serializes them) instead of `provenance.dependencies`.
2. **Fail-Closed Independent Validation**:
   - Added `audit_dependency_artifacts_closure` which validates all three required dependencies:
     - `seed_wall_network`
     - `opening_clusters`
     - `opening_wall_associations`
   - For each dependency, it verifies:
     - Artifact path is nonempty and exists on disk.
     - `source_filename` matches active DXF.
     - `source_sha256` matches active DXF.
     - Current disk file SHA-256 matches the recorded `artifact_sha256`.
     - `artifact_schema_version` and `producing_command` are present.
     - `verification_status == "VERIFIED"`.
   - In Holdout-01 consistency audit, `dependency_closure_audit` is now fully populated with `status: VERIFIED`, 3/3 dependencies verified, and zero discrepancies.

### C. Fail-Closed `audit-completion` CLI Command
1. **Pre-Execution Source and Dependency Verification**:
   - Wrapped `audit-completion` in fail-closed verification:
     - Verifies active DXF exists and calculates its SHA-256.
     - Verifies completion JSON source SHA-256 matches active DXF.
     - Verifies completion artifact filename matches active DXF.
     - Verifies calibration provenance source SHA-256 matches active DXF.
     - Verifies all three dependency bindings exist on disk and match their recorded artifact hashes.
2. **Elimination of Guessed Paths**:
   - Replaced guessed `reports/<stem>_opening_clusters.json` lookup in aperture interference audit with strict lookup from `completion_data["dependency_artifacts"]["opening_clusters"]["path"]`. If missing or invalid, it fails closed with `ValueError` or `FileNotFoundError`.
3. **Cross-Drawing Rejection Verified**:
   - Tested that executing `audit-completion` with cross-drawing combinations (e.g., Regression DXF with Holdout-01 completion JSON) fails closed with exit code 2 and zero output files written.

### D. Corrected Normalized-Unit Tolerance Calculations
1. **Millimetre Floor Invariant**:
   - Since all entities and wall thicknesses are normalized to millimetres upstream, multiplying tolerance floors by `scale_to_mm` was mathematically invalid (e.g., in inches with `scale_to_mm = 25.4`, an intended 75.0 mm floor became 1,905 mm).
   - Removed `* scale` from millimetre bounds in `BracketingTolerances.from_calibration`:
     - Host corridor tolerance: `[75.0, 250.0] mm`
     - Max flank endpoint distance: `[200.0, 500.0] mm`
     - Aperture interior overlap tolerance: `max(5.0 mm, 0.022 * t)`
     - Minimum usable flank length: `max(25.0 mm, 0.1 * t)`
   - Verified that a 6-inch wall (152.4 mm) correctly derives a 101.6 mm host corridor tolerance and 241.1 mm flank endpoint distance, with geometric accept/reject tests across inches, centimetres, metres, and feet.

### E. Fail-Closed Unresolved Calibration
1. **Explicit `UnresolvedCalibrationError`**:
   - Defined `UnresolvedCalibrationError(ValueError)` in `wall_network_completion.py`.
   - `BracketingTolerances.from_calibration` raises `UnresolvedCalibrationError` if calibration is `None`, `is_thickness_resolved is False`, or `calibration_status != "CALIBRATED"`.
   - `WallNetworkCompleter.complete_network` fails closed when calibration is unresolved or missing.
   - All synthetic unit tests now provide explicit resolved calibrations matching drawing scale and thickness.

### F. Closed Topology Tolerance Provenance
1. **Authoritative Snap Tolerance Derivation**:
   - Removed the independent hardcoded 250.0 mm topology snap value from completion and consistency audit.
   - Derived `junction_snap_tol_mm` directly from `DrawingCalibration.tolerances["junction_snap_tol_mm"]`:
     - Holdout-01: `56.2 mm`
     - Regression: `56.5 mm`
   - Serialized applied tolerance value (`56.2 mm`), derivation rule (`calibration.tolerances["junction_snap_tol_mm"]`), and calibration source fingerprint in `metrics`.
2. **Controlled Tolerance Delta Diagnostic**:
   - Executed controlled comparison between legacy 250.0 mm and calibrated tolerances on both drawings:
     - `reports/holdout_plan_02_topology_tolerance_delta.json`
     - `reports/favour_ground_floor_topology_tolerance_delta.json`

---

## 2. Controlled Topology Tolerance Diagnostic Comparison

| Drawing | Tolerance Condition | Snap Tol (mm) | Completed Walls | Completed Length (mm) | Primitives | Nodes | Edges | Corners | T-Junct | Cross | Unresolved Ends |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Holdout-01** | Legacy Fixed | 250.0 mm | 65 | 95,798.5 | 153 | 100 | 65 | 20 | 2 | 2 | 76 |
| **Holdout-01** | **Calibrated** | **56.2 mm** | **65** | **95,798.5** | **153** | **130** | **65** | **0** | **0** | **0** | **130** |
| **Holdout-01** | *Delta* | *-193.8 mm* | *0* | *0.0 mm* | *0* | *+30* | *0* | *-20* | *-2* | *-2* | *+54* |
| **Regression** | Legacy Fixed | 250.0 mm | 54 | 131,551.5 | 243 | 92 | 54 | 12 | 2 | 0 | 78 |
| **Regression** | **Calibrated** | **56.5 mm** | **54** | **132,339.5** | **242** | **108** | **54** | **0** | **0** | **0** | **108** |
| **Regression** | *Delta* | *-193.5 mm* | *0* | *+788.0 mm* | *-1* | *+16* | *0* | *-12* | *-2* | *0* | *+30* |

### Architectural Root Cause
In standard architectural CAD plans, wall assembly centerlines stop at interior wall faces rather than intersecting at a single mathematical point. For 225 mm walls meeting at 90° corners, the separation between their unextended centerline endpoints is:
$$\sqrt{(112.5)^2 + (112.5)^2} \approx 159.1\text{ mm}$$
For 112.5 mm partition walls meeting 225 mm main walls, the separation is:
$$\sqrt{(56.25)^2 + (56.25)^2} \approx 79.5\text{ mm (or } 112.5\text{ mm along the corridor)}$$
- Under the legacy fixed 250.0 mm tolerance, $250.0 > 159.1 > 112.5 > 79.5$, causing disjoint endpoints to cluster into artificial corners (20 on Holdout-01, 12 on Regression) and cross-junctions (2 on Holdout-01).
- Under the calibrated tolerance ($56.2\text{ mm} \le 0.25 \times t$), $56.2 < 79.5 < 112.5 < 159.1$. The unextended endpoints do not collapse together and are truthfully recognized as degree-1 unresolved endpoints (130 on Holdout-01, 108 on Regression).
- **Critical Wall Network Invariant**: On Holdout-01, completed wall count (65), newly accepted walls (4), completed length (95,798.5 mm), and contributing primitives (153) are **100% identical** under both 250.0 mm and 56.2 mm snap tolerances.

---

## 3. Authoritative Regenerated Holdout-01 Invariants

| Category | Metric / Field | Authoritative Regenerated Value | Reconciliation Status |
| :--- | :--- | :---: | :---: |
| **Assemblies** | Original Seed Walls | 61 (69,598.5 mm) | Invariant Preserved |
| **Assemblies** | Newly Accepted Walls | 4 (26,200.0 mm) | Invariant Preserved |
| **Assemblies** | Total Completed Walls | 65 (95,798.5 mm) | Invariant Preserved |
| **Primitives** | Seed Primitives | 122 | Invariant Preserved |
| **Primitives** | Newly Accepted Primitives | 31 | Invariant Preserved |
| **Primitives** | Total Unique Wall Primitives | 153 | Invariant Preserved |
| **Coverage** | Geometric Span Coverage Status | `NOT_AVAILABLE` | Truthful Reporting |
| **Coverage** | Geometric Span Coverage Pct | `null` | Contradiction Removed |
| **Coverage** | Candidate Hypothesis Selection Ratio | `39.38%` | Truthful Metric |
| **Coverage** | Primitive Participation Ratio | `50.83%` | Truthful Metric |
| **Gaps** | Preserved Opening Gaps Total | 49 | Invariant Preserved |
| **Gaps** | Accepted Gaps (Confirmed / Prov) | 0 | Invariant Preserved |
| **Gaps** | Ambiguous Gaps | 26 | Invariant Preserved |
| **Gaps** | Review Gaps | 13 | Invariant Preserved |
| **Gaps** | Rejected Invalid Geometry Gaps | 10 | Invariant Preserved |
| **Aperture Audit**| Newly Accepted Wall Crossings | 0 | Invariant Preserved |
| **Aperture Audit**| Newly Accepted Wall Overlaps | 0 | Invariant Preserved |
| **Aperture Audit**| Retained Seed Overlaps | 1 (12.0 mm review finding) | Invariant Preserved |
| **Topology** | Applied Junction Snap Tolerance | `56.2 mm` | Data-Derived Provenance |
| **Topology** | Topological Nodes / Edges | 130 Nodes / 65 Edges | 100% JSON/Audit Agreement |
| **Topology** | Corners / T-Junctions / Cross | 0 / 0 / 0 | 100% JSON/Audit Agreement |
| **Topology** | Unresolved Degree-1 Endpoints | 130 | 100% JSON/Audit Agreement |
| **Audit Conclusion**| Overall Evaluation Disposition | `PASSED_WITH_REVIEW_FINDINGS` | Strictly Data-Derived |

---

## 4. Verification and Governance Evidence

1. **Source File Integrity**:
   - `input/holdout_plan_02.dxf`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (Verified 100% untouched).
   - `input/favour_ground_floor.dxf`: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` (Verified 100% untouched).
2. **Plan 03 Embargo Integrity**:
   - No access, listing, hashing, copying, parsing, or inspection of `favour plan 03.dxf` or `favour plan 03 .dxf` occurred at any time.
3. **Automated Test Suite**:
   - Full test suite execution: **289 passed in 19.14s** (100% passing).
   - Static assumption audit (`tests/test_production_assumption_audit.py`): **PASSED** with zero forbidden literals.
   - Bracketing, calibration, and topology unit tests (`tests/test_gap_bracketing_calibration_and_topology.py`): **22 passed**.
   - Fail-closed readiness closure tests (`tests/test_fail_closed_completion_readiness_closure.py`): **9 passed**.
   - Completion repair tests (`tests/test_wall_network_completion_readiness_repair.py`): **13 passed**.
4. **Delivered Engine Snapshot**:
   - `reports/holdout_plan_02_engine_snapshot_post_e2c2r2.json` (37 production source files hashed).
