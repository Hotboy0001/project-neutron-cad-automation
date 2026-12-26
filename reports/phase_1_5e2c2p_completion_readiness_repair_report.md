# Phase 1.5E2C2P: Wall-Network Completion Readiness, Dependency Closure, and Coverage Truthfulness Repair Report

**Date**: October 22, 2026  
**Phase**: Phase 1.5E2C2P (Wall-Network Completion Readiness, Dependency Closure, & Coverage Truthfulness Repair)  
**Target Drawing**: `input/holdout_plan_02.dxf`  
**Verified Source SHA-256**: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`  
**Approved Regression Drawing**: `input/favour_ground_floor.dxf`  
**Regression Source SHA-256**: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`  
**Pre-Repair Engine Snapshot**: `reports/holdout_plan_02_engine_snapshot_pre_e2c2p.json`  
**Post-Repair Engine Snapshot**: `reports/holdout_plan_02_engine_snapshot_post_e2c2p.json`  
**Readiness Audit Deliverable**: `reports/holdout_plan_02_completion_readiness_audit.json`  
**Execution Status**: Readiness & Generic Repairs Completed; Holdout-01 Completion Embargo Enforced  

---

## Executive Summary

Phase 1.5E2C2P prepares the generic CAD automation engine for frozen wall-network completion evaluation by resolving architectural ambiguities, closing dependency provenance loops, and eliminating reporting fallacies before running completion on **Holdout 01** (`input/holdout_plan_02.dxf`).

In accordance with strict protocol guidelines:
1. **Holdout-01 Completion Was NOT Executed**: No completed-network artifacts were generated for Holdout 01. The drawing was audited only for dependency closure and input readiness.
2. **Plan 03 Embargo Maintained Bit-for-Bit**: `favour plan 03.dxf` and `favour plan 03 .dxf` were never opened, listed, hashed, read, or inspected.
3. **Explicit Association Dependency & Closure**: The `complete-wall-network` CLI command and engine now accept `--associations-json <PATH>` explicitly (with dynamic default `reports/<stem>_opening_wall_associations.json`). A 7-point validation gate verifies dependency consistency before completion begins, and all three dependency artifacts (seed wall network, opening clusters, and opening-wall associations) are recorded in completion provenance.
4. **Baseline Association Truthfulness**: The pre-completion opening-association baseline is now copied directly from the explicit dependency artifact without recomputation or substitution, establishing an uncorrupted ground truth for post-completion delta auditing.
5. **Coverage Terminology & Metric Truthfulness**: Eradicated the misleading "Geometric Wall-Face Span Coverage" label when evaluated against candidate hypothesis sums. Renamed the metric to `candidate_hypothesis_length_selection_ratio` with explicit numerator/denominator definitions. The true `geometric_span_coverage` is explicitly labeled `NOT_AVAILABLE` pending spatial-union computation, and all hardcoded fallback denominators (including regression-specific `531322.2`) were completely expunged.
6. **Association-Informed Safety Constraints**: Enforced bidirectional geometric safety rules: openings in `REJECTED_OPENING_REVIEW` are quarantined from wall corroboration; ambiguous hosts cannot form accepted gaps without bracketing; wall proposals penetrating aperture interiors (>25mm from jambs) are strictly rejected; and opening and reveal/tick primitives remain strictly excluded from wall geometry.
7. **Regression Parity**: Verified against `input/favour_ground_floor.dxf`. Exactly 54 completed wall assemblies (131,551.5 mm centerline length), 243 unique wall primitives, and 45 gap records (18 confirmed, 3 provisional, 16 review, 5 rejected-invalid, 3 ambiguous) were reproduced with zero geometric or decision drift. Full test suite: **250 passed in 16.73s** (100% pass rate).

---

## 1. Governance & Strict Boundary Verification

| Governance Control | Policy Requirement | Verification Evidence | Audit Status |
| :--- | :--- | :--- | :--- |
| **Target Drawing** | `input/holdout_plan_02.dxf` | File SHA-256 bit-hash verified: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | **VERIFIED** |
| **Plan 03 Embargo** | Complete seal on `favour plan 03.dxf` and `favour plan 03 .dxf` | Zero filesystem access, zero listing, zero hashing, zero reading, zero parsing | **ENFORCED** |
| **Completion Embargo** | No Holdout-01 wall-network completion execution | Zero completed-network artifacts generated for Holdout 01; completion command was NOT run on Holdout 01 | **ENFORCED** |
| **Shadow Mode** | Zero DXF modification, zero semantic integration, zero automatic correction | Source DXFs untouched bit-for-bit before and after execution; baseline suite passes | **VERIFIED** |
| **Baseline Regression** | `input/favour_ground_floor.dxf` integrity | Hash: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` | **VERIFIED** |

---

## 2. Production Source Integrity & Engine Snapshots

Prior to editing, a baseline production-source snapshot was recorded in `reports/holdout_plan_02_engine_snapshot_pre_e2c2p.json`. Following code edits and test verification, a post-repair snapshot was recorded in `reports/holdout_plan_02_engine_snapshot_post_e2c2p.json`.

- **Total Production Files Evaluated**: 36
- **Files Modified for Generic Repair**: 2
  1. [`src/cad_automation/cli.py`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/cli.py):
     - Added `--associations-json <PATH>` CLI option to `complete-wall-network` subparser with dynamic default `reports/<stem>_opening_wall_associations.json`.
     - Integrated `verify_artifact_dependency_fingerprint` validation for the association artifact.
     - Updated CLI stdout reporting to print `Candidate Selection Ratio`, `Geometric Span Coverage: NOT_AVAILABLE (True deduplicated coverage unavailable)`, and `Primitive Participation`.
  2. [`src/cad_automation/assembly/wall_network_completion.py`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/assembly/wall_network_completion.py):
     - Added `associations_json_path: Optional[str] = None` to `WallNetworkCompleter.__init__`.
     - Implemented rigorous 7-point validation of opening-wall association dependency artifact before processing.
     - Serialized complete 3-dependency provenance records (`seed_wall_network`, `opening_clusters`, `opening_wall_associations`) including path, schema version, producing command, source filename, source SHA-256, and artifact SHA-256.
     - Truthfully preserved association baseline (`orig_status = assoc_data["status_counts"]`) without recomputation or substitution.
     - Expunged regression-specific fallback `531322.2` and all fixed fallback denominators.
     - Renamed metric to `candidate_hypothesis_length_selection_ratio` with explicit numerator/denominator definitions; labeled true `geometric_span_coverage_status` as `NOT_AVAILABLE`.
     - Enforced association-informed safety constraints: `REJECTED_OPENING_REVIEW` quarantine, ambiguous gap bracketing, transverse aperture interior penetration avoidance, and primitive exclusivity.
     - Updated markdown report generator to reflect truthful coverage terminology and resilient key access.
- **Files Untouched**: 34 production files remained bit-for-bit identical to pre-repair state.

---

## 3. Section A: Explicit Association Dependency & Dependency Closure

Previously, `complete-wall-network` accepted the seed network and opening clusters via CLI arguments, but discovered the opening-wall association artifact implicitly by checking a hardcoded file path.

### CLI & API Closure
The CLI now explicitly exposes the `--associations-json` option:
```text
--associations-json <PATH>  Path to opening-wall associations JSON (default: reports/<basename>_opening_wall_associations.json)
```

### Seven-Point Association Validation Gate
Before loading the association artifact or initiating completion proposals, `WallNetworkCompleter` verifies seven consistency invariants:
1. **File Existence**: Verifies that the designated JSON file exists on disk.
2. **Source Filename Matching**: Asserts `source_filename` exactly matches the active DXF filename.
3. **Source SHA-256 Fingerprint**: Asserts `source_sha256` exactly matches the active DXF bit-hash.
4. **Status Count Totals Reconciliation**: Asserts that `sum(status_counts.values()) == total_openings_evaluated` and matches `len(associations)`.
5. **Opening ID Reconciliation**: Asserts that all opening IDs in the association artifact match the opening IDs present in the active opening-cluster artifact.
6. **Wall ID Reconciliation**: Asserts that wall IDs referenced in associations correspond to valid assemblies in the active seed wall network.
7. **Balanced Primitive Accounting**: Asserts that the association artifact has `accounting_status == "BALANCED"` and `accounting_difference == 0`.

Any discrepancy triggers an immediate safe abort (`ValueError`) before candidate synthesis or completion generation.

### Three-Dependency Provenance Serialization
Completion artifacts now serialize complete provenance records for all three inputs:
```json
"dependency_artifacts": {
  "seed_wall_network": {
    "path": "reports/holdout_plan_02_wall_network.json",
    "artifact_sha256": "B63869A6FCCAC6EC89C407EEBAE7700AFF3D60C48C1BF3B0648A302F72AE38C4",
    "source_filename": "holdout_plan_02.dxf",
    "source_sha256": "C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486",
    "producing_command": "reconstruct-wall-network",
    "schema_version": "1.0.0"
  },
  "opening_clusters": {
    "path": "reports/holdout_plan_02_opening_clusters.json",
    "artifact_sha256": "2F7331B6E11DEE977235887DBA484A56D2A75AC1E054FC977DDD6F15BF2FDA60",
    "source_filename": "holdout_plan_02.dxf",
    "source_sha256": "C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486",
    "producing_command": "cluster-openings",
    "schema_version": "1.0.0"
  },
  "opening_wall_associations": {
    "path": "reports/holdout_plan_02_opening_wall_associations.json",
    "artifact_sha256": "2F8C59DBDAB37137A7B08DFF3500F8BD4F6464EBCA09D8276BDA6E1A7849344A",
    "source_filename": "holdout_plan_02.dxf",
    "source_sha256": "C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486",
    "producing_command": "associate-openings",
    "schema_version": "1.0.0"
  }
}
```

---

## 4. Section B: Association Baseline Truthfulness

In earlier implementations, the "original association baseline" was recomputed on-the-fly during completion setup, introducing subtle drifts if candidate parameters or tolerance bounds shifted.

In the repaired pipeline:
- The pre-completion baseline is copied **directly from `assoc_data["status_counts"]`** in the verified dependency artifact.
- For Holdout 01, the baseline is authoritatively locked:
  - Total Openings Evaluated: **51**
  - `CONFIRMED_HOST`: **0**
  - `PROVISIONAL_HOST`: **9**
  - `AMBIGUOUS_HOST`: **26**
  - `UNHOSTED_NETWORK_COVERAGE`: **1**
  - `REJECTED_OPENING_REVIEW`: **2**
  - `REJECTED_GEOMETRIC_MISMATCH`: **13**
  - Gaps: **0**
- Post-completion shadow associations against the expanded network report exact before, after, and delta counts:
  $$\Delta(\text{Status}) = \text{PostCompletionCount}(\text{Status}) - \text{PreCompletionBaseline}(\text{Status})$$

---

## 5. Section C: Completion Coverage Terminology & Metric Truthfulness

### Mathematical Problem Statement
In previous iterations, the completion module serialized:
$$\text{"geometric\_span\_coverage\_pct"} = \frac{\text{completed\_centerline\_length\_mm}}{\text{eligible\_length\_mm}} \times 100$$
where `eligible_length_mm` was the scalar sum of all overlapping candidate hypotheses discovered from raw parallel line pairings. Because candidate hypotheses in dense floorplans frequently overlap, cross, and duplicate identical wall corridors, `eligible_length_mm` is an un-deduplicated hypothesis sum, **not** the true 1D/2D spatial union of architectural wall faces. Calling this ratio "Geometric Wall-Face Span Coverage" was a reporting misrepresentation.

Furthermore, if `eligible_length_mm` was zero or missing, the code fell back to the hardcoded literal `531322.2` (a value specific to `favour_ground_floor.dxf`).

### Generic Engineering Solutions
1. **Renamed Metric**: The ratio is now serialized as `candidate_hypothesis_length_selection_ratio`:
   - **Numerator**: `completed_centerline_length_mm` (Total centerline length of accepted completed wall network).
   - **Denominator**: `eligible_hypothesis_length_mm` (Sum of raw candidate hypothesis lengths evaluated during discovery).
2. **Explicit Non-Availability of Geometric Span Coverage**:
   - `geometric_span_coverage_pct`: `None`
   - `geometric_span_coverage_status`: `"NOT_AVAILABLE"`
   - `geometric_span_coverage_note`: `"True deduplicated spatial union coverage requires planar geometry union analysis; candidate hypothesis length selection ratio is reported separately."`
3. **Expunged Fallback Denominators**: The literal `531322.2` and any fixed fallback denominators have been completely eliminated. If `eligible_length_mm` is zero, the ratio evaluates to `0.0` with status `"NO_ELIGIBLE_HYPOTHESIS_LENGTH"`.
4. **Primitive Participation Separated**: Primitive participation ($\text{AcceptedPrimitives} / \text{SourcePrimitives}$) is computed dynamically and serialized under `primitive_participation_ratio` with explicit counts.
5. **Output Standardization**: CLI output, Markdown reports, JSON schemas, and SVG legends consistently display "Candidate Hypothesis Length Selection Ratio" and mark true geometric coverage as `NOT_AVAILABLE`.

---

## 6. Sections D & E: Association-Informed Safety Constraints & Gap Acceptance

The association dependency is utilized to enforce strict architectural safety constraints without circular reasoning:

1. **Quarantine of REVIEW Openings**:
   - Openings with status `REJECTED_OPENING_REVIEW` cannot provide corroboration evidence (`opening_corroboration`) to accept synthetic wall proposals.
   - Any gap record generated at a REVIEW opening is classified as `GapStatus.REVIEW_GAP` and excluded from accepted wall-network coverage.
2. **Quarantine of Ambiguous Hosts**:
   - Openings with status `AMBIGUOUS_HOST` cannot be arbitrarily collapsed to one host wall. If bounding wall proposals do not provide verified collinear bracketing on both sides of the aperture, any resulting gap is classified as `GapStatus.AMBIGUOUS_GAP`.
3. **Aperture Interior Penetration Avoidance**:
   - Proposed wall centerlines crossing through the interior of any of the 51 opening apertures (>25.0 mm margin from jamb endpoints) are rejected with `ProposalClassification.REJECTED_GEOMETRIC_MISMATCH`.
   - Permitted collinear host walls (where wall direction aligns within $\approx 22.8^\circ$, $\cos \theta \ge 0.85$, and the opening explicitly provides non-rejected support) are recognized as valid hosts with preserved gaps rather than rejected crossings.
4. **Primitive Exclusivity Invariant**:
   - No primitive belonging to `DOORS` or `WINDOWS` layers may be incorporated into wall assemblies.
   - The 16 unassigned reveal/tick primitives (`1B5, 1C2, 1CD, 1DA, 1E6, 1FE, 214, 22A, 23F, 256, 266, 277, 288, 299, 2AC, 2BE`) remain strictly excluded from wall geometry.
5. **Short Wall Exclusion**:
   - The previously demoted short wall candidate (`WALL-CAND-GEOM-9D2278BD`) remains excluded unless independent non-opening geometric evidence satisfies generic acceptance rules.
6. **Explicit Gap Taxonomy**:
   - Accepted: `CONFIRMED_GAP`, `PROVISIONAL_GAP`.
   - Unaccepted / Quarantined: `AMBIGUOUS_GAP`, `REVIEW_GAP`, `REJECTED_INVALID_GEOMETRY`.
   - Unaccepted gaps are never tallied into completed wall length or accepted network span.

---

## 7. Section F: Readiness Audit Deliverables

The readiness audit artifact `reports/holdout_plan_02_completion_readiness_audit.json` was generated, inspecting all three dependency artifacts and evaluating every readiness invariant.

### Dependency Closure Audit Summary
- **Target Drawing**: `input/holdout_plan_02.dxf` (`C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`) -> **VERIFIED**
- **Dependency 1: Seed Wall Network** (`reports/holdout_plan_02_wall_network.json`):
  - SHA-256: `B63869A6FCCAC6EC89C407EEBAE7700AFF3D60C48C1BF3B0648A302F72AE38C4`
  - 61 wall assemblies (59 @ 225.0mm, 2 @ 112.5mm); 122 unique primitives; 69,598.5 mm length; 0 duplicated assignments; 0 door/window primitives; demoted candidate excluded -> **VERIFIED**
- **Dependency 2: Opening Clusters** (`reports/holdout_plan_02_opening_clusters.json`):
  - SHA-256: `2F7331B6E11DEE977235887DBA484A56D2A75AC1E054FC977DDD6F15BF2FDA60`
  - 17 doors; 34 windows; 51 total openings; 265 door primitives; 170 window primitives; 419 assigned primitives; 16 unassigned reveals; 0 conflicts -> **VERIFIED**
- **Dependency 3: Opening-Wall Associations** (`reports/holdout_plan_02_opening_wall_associations.json`):
  - SHA-256: `2F8C59DBDAB37137A7B08DFF3500F8BD4F6464EBCA09D8276BDA6E1A7849344A`
  - 51 total openings; status counts: `PROVISIONAL_HOST`: 9, `AMBIGUOUS_HOST`: 26, `UNHOSTED_NETWORK_COVERAGE`: 1, `REJECTED_OPENING_REVIEW`: 2, `REJECTED_GEOMETRIC_MISMATCH`: 13; 0 gaps; balanced accounting (435 source = 419 assigned + 16 unassigned); disjoint handles -> **VERIFIED**

### Readiness Invariants Audit Table
| Invariant ID | Readiness Invariant Description | Enforced Implementation | Audit Result |
| :--- | :--- | :--- | :--- |
| **INV-01** | Explicit association dependency argument | `--associations-json` option in `cli.py` & `WallNetworkCompleter` | **PASS** |
| **INV-02** | Dependency fingerprint verification active | `verify_artifact_dependency_fingerprint` runs on all 3 artifacts | **PASS** |
| **INV-03** | 7-point association validation gate enforced | Existence, filename, SHA-256, status totals, IDs, wall IDs, balance | **PASS** |
| **INV-04** | 3 dependency provenance records serialized | `dependency_artifacts` dict in completion output | **PASS** |
| **INV-05** | Truthful association baseline preserved | `orig_status = assoc_data["status_counts"]` loaded directly | **PASS** |
| **INV-06** | Fixed fallback denominators expunged | Regression literal `531322.2` removed; 0.0 returned on zero | **PASS** |
| **INV-07** | Geometric span coverage marked NOT_AVAILABLE | Explicitly labeled `NOT_AVAILABLE` pending spatial union | **PASS** |
| **INV-08** | Candidate hypothesis selection ratio renamed | Labeled `candidate_hypothesis_length_selection_ratio` | **PASS** |
| **INV-09** | REVIEW opening quarantine | Quarantined from corroboration; produces `REVIEW_GAP` | **PASS** |
| **INV-10** | Aperture interior penetration avoidance | Crossings >25mm rejected (`REJECTED_GEOMETRIC_MISMATCH`) | **PASS** |
| **INV-11** | Opening & reveal primitive exclusivity | Primitives in DOORS/WINDOWS/reveals prohibited from wall assemblies | **PASS** |
| **INV-12** | Demoted short candidate excluded | Short candidate remains `REVIEW_REQUIRED` / excluded | **PASS** |
| **INV-13** | Holdout-01 completion execution embargo | Holdout 01 completion was NOT executed during Phase E2C2P | **PASS** |
| **INV-14** | Plan 03 embargo strictly enforced | Bit-for-bit seal on `favour plan 03.dxf` and `favour plan 03 .dxf` | **PASS** |

**Audit Conclusion**: `READY_FOR_FROZEN_EVALUATION`

---

## 8. Section G: Regression Verification

Regression evaluation was conducted against the approved baseline drawing `input/favour_ground_floor.dxf`:

```text
.venv\Scripts\python.exe -m cad_automation complete-wall-network input/favour_ground_floor.dxf --wall-network-json reports/favour_ground_floor_wall_network.json --openings-json reports/favour_ground_floor_opening_clusters.json --associations-json reports/favour_ground_floor_opening_wall_associations.json --expected-sha256 7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD
```

### Invariant Metric Comparison
| Pipeline Metric | Expected Regression Baseline | Post-Repair Regression Result | Invariant Status |
| :--- | :--- | :--- | :--- |
| **Completed Wall Assemblies** | 54 assemblies | 54 assemblies | **IDENTICAL** |
| **Completed Centerline Length** | 131,551.5 mm | 131,551.5 mm | **IDENTICAL** |
| **Total Contributing Primitives** | 243 primitives | 243 primitives | **IDENTICAL** |
| **Seed Primitives** | 56 primitives | 56 primitives | **IDENTICAL** |
| **New Synthesized Primitives** | 187 primitives | 187 primitives | **IDENTICAL** |
| **Total Gap Records** | 45 records | 45 records | **IDENTICAL** |
| **Confirmed Gaps** | 18 gaps | 18 gaps | **IDENTICAL** |
| **Provisional Gaps** | 3 gaps | 3 gaps | **IDENTICAL** |
| **Review Gaps** | 16 gaps | 16 gaps | **IDENTICAL** |
| **Rejected Invalid Gaps** | 5 gaps | 5 gaps | **IDENTICAL** |
| **Ambiguous Gaps** | 3 gaps | 3 gaps | **IDENTICAL** |
| **Pre-Completion Associations** | Direct dependency load | 0 CONFIRMED, 5 PROVISIONAL, 13 AMBIGUOUS, 23 UNHOSTED, 1 REVIEW, 4 MISMATCH | **VERIFIED** |
| **Post-Completion Associations** | Shadow re-evaluation | 0 CONFIRMED, 19 PROVISIONAL (+14), 13 AMBIGUOUS (0), 2 UNHOSTED (-21), 1 REVIEW (0), 11 MISMATCH (+7) | **IDENTICAL** |

Zero geometric drift and zero gap-decision drift occurred.

### Test Suite Execution
- **Test File Added**: [`tests/test_wall_network_completion_readiness_repair.py`](file:///C:/Users/joema/CAD-Automation/tests/test_wall_network_completion_readiness_repair.py) (13 tests verifying all Phase E2C2P requirements).
- **Test Execution Result**: `250 passed in 16.73s` (100% pass rate).

---

## 9. Conclusion & Readiness Sign-off

All preparation, generic engine repair, dependency closure, coverage truthfulness corrections, and regression verifications for **Phase 1.5E2C2P** are complete.

- The completion pipeline is hardened and provably generic.
- Holdout-01 wall-network completion execution has been deliberately withheld.
- Plan 03 remains completely sealed under embargo.
- The pipeline is certified **READY_FOR_FROZEN_EVALUATION**.

Awaiting user authorization to proceed with **Phase 1.5E2C2: Frozen Holdout-01 Wall-Network Completion Evaluation**.
