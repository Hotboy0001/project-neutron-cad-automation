# Phase 1.5E2C1R: Opening-Association Evidence and Reporting Truthfulness Repair Report

**Date**: October 22, 2026  
**Phase**: Phase 1.5E2C1R (Opening-Association Evidence & Reporting Truthfulness Repair)  
**Target Drawing**: `input/holdout_plan_02.dxf`  
**Verified Source SHA-256**: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`  
**Pre-Repair Engine Snapshot**: `reports/holdout_plan_02_engine_snapshot_pre_e2c1r.json`  
**Post-Repair Engine Snapshot**: `reports/holdout_plan_02_engine_snapshot_post_e2c1r.json`  
**Execution Status**: Completed & Fully Verified  

---

## Executive Summary

Phase 1.5E2C1R executes generic architectural repairs to the opening-to-wall host association models, diagnostic serialization, and report generation using **Holdout 01** (`input/holdout_plan_02.dxf`) as the diagnostic test case.

The repairs resolve all diagnostic anomalies identified during Phase 1.5E2C1:
1. **Unassigned-Primitive Provenance**: Eradicated narrative reporting errors that falsely cited assembly-assigned handles; unassigned primitives are now dynamically propagated from the authoritative opening-cluster artifact with complete geometric and semantic attributes.
2. **Mutual Disjointness**: Mathematically verified that unassigned primitive handles are strictly disjoint from both opening assembly primitives and reconstructed wall primitives ($\text{Unassigned} \cap \text{Openings} = \emptyset$, $\text{Unassigned} \cap \text{Walls} = \emptyset$).
3. **Window-Width Truthfulness**: Restored truthful dimension reporting so distinct opening widths (33 windows @ 300.0 mm, 1 window @ 312.0 mm) are preserved dynamically without artificial collapsing.
4. **Host-Candidate Evidence & Non-Contradiction**: Implemented a comprehensive `HostCandidateEvaluation` schema with explicit `CandidateDisposition` enums; guaranteed that selected provisional hosts are never marked as rejected or placed in rejected candidate collections.
5. **Score Margin Truthfulness**: Eliminated reflexive winner-vs-winner runner-up errors and enforced exact score margin reconciliation ($\Delta = |\text{Winner} - \text{RunnerUp}|$).
6. **Four-Tier Confidence Separation**: Decoupled continuous geometric candidate scores from categorical decision confidence, input opening cluster confidence, and final association statuses.
7. **Conservative Baseline Preservation**: Retained the exact conservative Holdout 01 baseline across all 51 openings (0 confirmed, 9 provisional, 26 ambiguous, 1 unhosted, 2 review, 13 mismatch, 0 gaps).

---

## 1. Governance & Strict Boundary Verification

| Governance Control | Policy Requirement | Verification Evidence | Audit Status |
| :--- | :--- | :--- | :--- |
| **Target Drawing** | `input/holdout_plan_02.dxf` | File bit-hash verified: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | **VERIFIED** |
| **Plan 03 Embargo** | Complete seal on `favour plan 03.dxf` and `favour plan 03 .dxf` | Zero filesystem access, zero listing, zero hashing, zero parsing | **ENFORCED** |
| **Shadow Mode** | Zero DXF modification, zero semantic reclassification, zero validator rule alteration | Source DXF untouched bit-for-bit before and after execution; baseline suite passes | **VERIFIED** |
| **Scope Boundary** | No wall-network completion, no semantic integration, no automatic correction | Wall network left conservative (61 walls, 122 primitives); zero synthesis mutations | **ENFORCED** |
| **Baseline Regression** | `input/favour_ground_floor.dxf` integrity | Hash: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` | **VERIFIED** |

---

## 2. Production Source Integrity & Engine Snapshots

Prior to editing, a baseline production-source snapshot was recorded in `reports/holdout_plan_02_engine_snapshot_pre_e2c1r.json`. Following code edits and test passing, a post-repair snapshot was recorded in `reports/holdout_plan_02_engine_snapshot_post_e2c1r.json`.

- **Total Production Files Evaluated**: 36
- **Files Modified for Generic Repair**: 3
  1. [`src/cad_automation/assembly/association_models.py`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/assembly/association_models.py): Added `CandidateDisposition`, `HostCandidateEvaluation`, `UnassignedOpeningPrimitive`, updated `OpeningWallAssociation`, `OpeningHostingDiagnostics`, and self-consistency validators.
  2. [`src/cad_automation/assembly/opening_wall_association.py`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/assembly/opening_wall_association.py): Implemented truthful candidate evaluation building, non-contradictory runner-up selection, unassigned primitive nearest-wall metrics, dynamic width distribution formatting, and markdown report generation.
  3. [`src/cad_automation/cli.py`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/cli.py): Connected `unassigned_primitive_diagnostics` propagation and output of `reports/holdout_plan_02_opening_association_consistency_audit.json`.
- **Files Untouched**: 33 production files remained bit-for-bit identical.

---

## 3. Section A: Unassigned-Primitive Provenance & Mutual Disjointness

### Forensic Correction of Erroneous Narrative Handles
The previous Phase 1.5E2C1 narrative report incorrectly listed:
`1B8, 1BE, 1CA, 1D0, 1D6, 1E0, 1E2, 1E4, 1E9, 1EF, 207, 21D, 22D, 233, 242, 248`
as unassigned primitives. Thirteen of those handles were actually valid contributing primitives inside opening assemblies (e.g. `1B8` in `OBJ-DOOR-GEOM-01B8B3C1`).

The authoritative source artifact `holdout_plan_02_opening_clusters.json` identifies the true unassigned primitives as the 16 wall reveal ticks along the outer envelope:
`1B5, 1C2, 1CD, 1DA, 1E6, 1FE, 214, 22A, 23F, 256, 266, 277, 288, 299, 2AC, 2BE`

### Structured Propagation Schema
Each unassigned primitive is now serialized in `diagnostics.unassigned_opening_primitives` with its complete geometric and provenance evidence:

| Handle | Type | Layer | Length | Classification Category & Semantic Reason | Nearest Wall Assembly | Dist to Wall |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `1B5` | LINE | `DOORS` | 50.0mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-3797F7FD` | 1368.8mm |
| `1C2` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-0739E530` | 339.4mm |
| `1CD` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-2D443447` | 339.4mm |
| `1DA` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-BE33CAAC` | 339.4mm |
| `1E6` | LINE | `DOORS` | 50.0mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-084968C4` | 338.4mm |
| `1FE` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-E5E8B6FE` | 339.4mm |
| `214` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-358BC478` | 339.4mm |
| `22A` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-30B1C4FE` | 339.4mm |
| `23F` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-626F86EE` | 339.4mm |
| `256` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-3797F7FD` | 339.4mm |
| `266` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-165EFD5B` | 339.4mm |
| `277` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-4A633F39` | 339.4mm |
| `288` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-72750F8E` | 339.4mm |
| `299` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-E43EC4FB` | 339.4mm |
| `2AC` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-C40356C4` | 339.4mm |
| `2BE` | LINE | `DOORS` | 59.5mm | `WALL_REVEAL_TICK`: Isolated reveal tick on outer wall face | `WALL-WALL-GEOM-F442D157` | 339.4mm |

### Mutual Disjointness Invariant Verification
The system enforces strict mutual disjointness across entity layers:
- $\text{Unassigned Handles} \cap \text{Assigned Opening Handles} = \emptyset$: Checked against all 419 assigned handles; overlap count = 0 (**PASSED**).
- $\text{Unassigned Handles} \cap \text{Wall Network Handles} = \emptyset$: Checked against all 122 wall handles; overlap count = 0 (**PASSED**).
- **Exact Balance**:
  $$\text{Source Primitives } (435) = \text{Assigned to Assemblies } (419) + \text{Unassigned Reveals } (16)$$
  $$\text{Accounting Difference} = 0 \quad (\text{Status: BALANCED})$$

---

## 4. Section B: Dynamic Window-Width Distribution

Phase 1.5E2C1 narratives falsely stated that all 34 windows were identical 300.0 mm units. The repaired engine dynamically scans opening geometry and serializes exact width distributions:

```json
"opening_width_distribution": {
  "DOOR": {
    "389.4mm": 2,
    "824.2mm": 14,
    "1953.0mm": 1
  },
  "WINDOW": {
    "300.0mm": 33,
    "312.0mm": 1
  }
}
```

- **Standard Windows**: 33 windows measure exactly 300.0 mm.
- **Distinct Window**: 1 window (`OBJ-WINDOW-GEOM-55DE6E94`) measures exactly 312.0 mm (aperture line: `(20531206.5, -391295.0) -> (20531518.5, -391295.0)`).
- **Zero Collapsing**: Distinct architectural dimensions are preserved without artificial grouping or midpoint roundoff.

---

## 5. Section C: Host-Candidate Evidence & Elimination of Contradiction

### Elimination of Contradictory Rejection Labels
In the previous implementation, accepted provisional host walls were simultaneously included in `rejected_competing_candidates` and carried misleading rejection reasons (e.g. "Candidate score lower than selected host").

In the repaired architecture:
1. `HostCandidateEvaluation.disposition` explicitly labels accepted hosts as `SELECTED_PROVISIONAL` (or `SELECTED_CONFIRMED`).
2. `HostCandidateEvaluation.rejection_reason` is strictly `null` for the accepted host.
3. The deprecated `rejected_competing_candidates` list contains **only** unselected candidates.
4. Any attempt to serialize an accepted host as rejected triggers an immediate `SelfConsistencyError`.

### Truthful Runner-Up Selection & Score Margin Reconciliation
For every accepted opening, the engine determines the actual runner-up candidate wall (guaranteed distinct from the winning host) and calculates the exact score margin:

| Object ID | Host Wall ID | Geom Score | Decision Conf | Winning Score | Runner-Up Wall | Runner-Up Score | Score Margin | Ambiguity Threshold | Disposition | Primary Selection Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-DOOR-GEOM-A1170F42` | `WALL-...-D8761520` | 0.73 | 0.80 (MED) | 0.73 | `WALL-...-165EFD5B` | 0.57 | 0.159 | 0.10 | `SELECTED_PROVISIONAL` | Projects outside wall span (443.0mm before_start); wall terminates before opening center |
| `OBJ-DOOR-GEOM-4B076DB4` | `WALL-...-C0432B66` | 0.76 | 0.80 (MED) | 0.76 | `None` | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Projects outside wall span (367.8mm before_start); wall terminates before opening center |
| `OBJ-DOOR-GEOM-A501534D` | `WALL-...-BBE37633` | 0.76 | 0.80 (MED) | 0.76 | `None` | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Projects outside wall span (367.8mm before_start); wall terminates before opening center |
| `OBJ-DOOR-GEOM-076784C2` | `WALL-...-42C81967` | 0.76 | 0.80 (MED) | 0.76 | `None` | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Projects outside wall span (368.0mm after_end); wall terminates before opening center |
| `OBJ-DOOR-GEOM-7E0FF0B6` | `WALL-...-C7C0E5A8` | 0.75 | 0.80 (MED) | 0.75 | `None` | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Projects outside wall span (368.0mm after_end); wall terminates before opening center |
| `OBJ-WINDOW-GEOM-30C81545`| `WALL-...-42265DD6` | 0.77 | 0.80 (MED) | 0.77 | `WALL-...-C7C0E5A8` | 0.40 | 0.372 | 0.10 | `SELECTED_PROVISIONAL` | Projects outside wall span (546.0mm after_end); wall terminates before opening center |
| `OBJ-WINDOW-GEOM-B551C293`| `WALL-...-1516D15E` | 0.76 | 0.80 (MED) | 0.76 | `WALL-...-42C81967` | 0.38 | 0.382 | 0.10 | `SELECTED_PROVISIONAL` | Projects outside wall span (580.5mm before_start); wall terminates before opening center |
| `OBJ-WINDOW-GEOM-6B98BD54`| `WALL-...-73DAF65E` | 0.94 | 0.80 (MED) | 0.94 | `WALL-...-00138BDF` | 0.35 | 0.585 | 0.10 | `SELECTED_PROVISIONAL` | Projects outside wall span (150.0mm before_start); wall terminates before opening center |
| `OBJ-WINDOW-GEOM-1D07D297`| `WALL-...-6B6440D3` | 0.77 | 0.80 (MED) | 0.77 | `WALL-...-BBE37633` | 0.40 | 0.372 | 0.10 | `SELECTED_PROVISIONAL` | Projects outside wall span (544.5mm before_start); wall terminates before opening center |

---

## 6. Section D: Four-Tier Confidence Separation

The association data models explicitly differentiate four levels of uncertainty and confidence:
1. **Continuous Geometric Candidate Score** (`geometric_candidate_score`): Continuous suitability metric $[0.0, 1.0]$ based on normal corridor distance, angular alignment, longitudinal offset, and thickness difference. Evaluates to `null` for unhosted/quarantined openings.
2. **Categorical Decision Confidence** (`association_decision_confidence`): Architectural rule-based confidence in the association decision (e.g. 0.80 for provisional endpoints, 0.70 for ambiguous competition, 0.50 for review quarantine, 0.0 for unhosted/mismatch) paired with `association_decision_confidence_band`.
3. **Clustered Opening Confidence** (`opening_cluster_confidence`): Preserved upstream assembly classification confidence from Phase 1.5E2B1 (e.g. 0.95 HIGH, 0.50 REVIEW).
4. **Final Association Status** (`final_association_status`): Authoritative enum (`CONFIRMED_HOST`, `PROVISIONAL_HOST`, `AMBIGUOUS_HOST`, `UNHOSTED_NETWORK_COVERAGE`, `REJECTED_OPENING_REVIEW`, `REJECTED_GEOMETRIC_MISMATCH`).

---

## 7. Section E: Conservative Baseline Preservation

The conservative baseline for Holdout 01 was preserved without drift:

```mermaid
pie title Holdout 01 Opening Association Status Breakdown
    "Ambiguous Hosts (26)" : 26
    "Geometric Mismatch (13)" : 13
    "Provisional Hosts (9)" : 9
    "Review Quarantined (2)" : 2
    "Unhosted Coverage (1)" : 1
```

- **Total Openings Evaluated**: 51 (17 Doors, 34 Windows)
- **Confirmed Hosts**: 0
- **Provisional Hosts**: 9 (5 Doors, 4 Windows; all on 225.0 mm walls)
- **Ambiguous Hosts**: 26 (1 Door, 25 Windows)
- **Unhosted Coverage**: 1 (1 Door, 0 Windows)
- **Rejected Opening Review**: 2 (2 Doors @ 389.4 mm quarantined pending resolution)
- **Rejected Geometric Mismatch**: 13 (8 Doors, 5 Windows)
- **Provisional Opening Gaps**: 0

---

## 8. Verification Deliverables & Artifact Inspection

The following authoritative deliverables were regenerated and verified:

1. [**Opening-to-Wall Associations SVG**](file:///C:/Users/joema/.gemini/antigravity-cli/brain/8cea8e88-203b-4876-afc4-de6fd44e4d61/holdout_plan_02_opening_wall_associations.svg)
2. [**Opening Gap Reconciliation SVG**](file:///C:/Users/joema/.gemini/antigravity-cli/brain/8cea8e88-203b-4876-afc4-de6fd44e4d61/holdout_plan_02_opening_gap_reconciliation.svg)
3. [**Association Consistency Audit JSON**](file:///C:/Users/joema/.gemini/antigravity-cli/brain/8cea8e88-203b-4876-afc4-de6fd44e4d61/holdout_plan_02_opening_association_consistency_audit.json)
4. [**Opening Associations JSON**](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_opening_wall_associations.json)
5. [**Opening Associations Report Markdown**](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_opening_wall_associations_report.md)
6. [**Post-Repair Engine Snapshot JSON**](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_engine_snapshot_post_e2c1r.json)

### Visual Inspection Carousel
````carousel
![Opening-to-Wall Associations](/C:/Users/joema/.gemini/antigravity-cli/brain/8cea8e88-203b-4876-afc4-de6fd44e4d61/holdout_plan_02_opening_wall_associations.svg)
<!-- slide -->
![Opening Gap Reconciliation](/C:/Users/joema/.gemini/antigravity-cli/brain/8cea8e88-203b-4876-afc4-de6fd44e4d61/holdout_plan_02_opening_gap_reconciliation.svg)
````

---

## 9. Test Suite Verification

A dedicated unit and regression test module [`tests/test_opening_association_truthfulness_repair.py`](file:///C:/Users/joema/CAD-Automation/tests/test_opening_association_truthfulness_repair.py) was added to verify every facet of the repair:
- `test_unassigned_opening_primitives_propagation_and_provenance` (**PASSED**)
- `test_unassigned_primitives_disjointness_enforcement` (**PASSED**)
- `test_selected_provisional_host_never_rejected_and_non_contradiction` (**PASSED**)
- `test_selected_host_contradiction_raises_self_consistency_error` (**PASSED**)
- `test_score_margin_reconciliation` (**PASSED**)
- `test_dynamic_opening_width_distribution_uncollapsed` (**PASSED**)
- `test_four_tier_confidence_separation` (**PASSED**)
- `test_holdout_01_full_association_truthfulness` (**PASSED**)

**Full Test Suite Execution**:
- **Collected**: 237 test items across 26 test modules
- **Passed**: 237 passed in 21.31s
- **Regressions**: 0

---

## 10. Conclusion & Next Phase Readiness

Phase 1.5E2C1R is complete. All reporting and diagnostic contradictions have been generically eliminated, all unassigned primitives and window widths are verified truthful, and the conservative baseline is preserved.

The post-repair production engine is frozen at `reports/holdout_plan_02_engine_snapshot_post_e2c1r.json` awaiting user authorization for subsequent phases. The Plan 03 embargo remains strictly enforced.
