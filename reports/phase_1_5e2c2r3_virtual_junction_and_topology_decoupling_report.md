# Phase 1.5E2C2R3: Thickness-Aware Virtual Junction Reconstruction and Topology/Acceptance Decoupling Report

**Phase**: 1.5E2C2R3 (Strict Shadow Mode — Virtual Junction Reconstruction and Acceptance Decoupling)  
**Date**: 2026-10-24  
**Author**: Automated CAD Automation Engine  
**Status**: Completed, Verified & Closed  

---

## Executive Summary

Phase 1.5E2C2R3 addresses the architectural reality that wall centerlines terminate at interior wall faces rather than extending into shared coordinate intersections, creating false topological disconnects under pure coordinate-snap algorithms. Furthermore, this phase resolves the subtle coupling between candidate wall acceptance and topology rendering tolerances identified during Phase 1.5E2C2R2.

### Key Technical Achievements
1. **Separation of Topology Tolerances**: Replaced the overloaded single junction snap concept with three distinct, calibrated tolerances:
   - **`endpoint_snap_tolerance_mm`**: Physical coincident drafting noise ($\le 25.0$ mm, calibrated at 18.0 mm for Holdout-01 and 18.1 mm for Regression).
   - **`virtual_junction_max_extension_mm`**: Thickness-envelope evidence-based projection bound ($d_i \le \frac{t_{\text{opp}}}{2\sin\theta} + \delta_{\text{drafting}}$, hard-capped at 193.8 mm for Holdout-01 and 194.6 mm for Regression).
   - **`candidate_junction_evidence_tol_mm`**: Independent candidate proposal scoring tolerance ($\approx 250.0$ mm), guaranteeing that wall candidate acceptance remains strictly invariant regardless of topology rendering or endpoint snap settings.
2. **Thickness-Aware Virtual Junction Reconstruction**: Built the authoritative `VirtualJunctionReconstructor` enforcing all 8 mandatory architectural evidence checks:
   - Non-parallel orientation ($\sin\theta \ge 0.20$);
   - Geometric line intersection calculation;
   - Asymmetric thickness-aware extension bounds ($d_i \le \frac{t_{\text{opp}}}{2\sin\theta} + \delta_{\text{drafting}}$);
   - Forward-facing direction verification ($s, r \ge -15.0$ mm);
   - Protected door and window aperture non-interference gating;
   - Anti-merging guard against nearby parallel walls;
   - Semantic exclusion for non-wall detailing and furniture;
   - Ambiguity preservation flagging competing candidates as `REVIEW_REQUIRED`.
3. **Decoupled Node Serialization**: Physical and virtual nodes are explicitly separated with rich provenance fields (`node_id`, `node_type`, `physical_status`, `coordinate`, `participating_wall_ids`, `participating_primitive_handles`, `participating_wall_thicknesses`, `endpoint_extension_distance_mm`, `evidence_used`, `confidence_status`, `rejection_reasons`). No wall centerline coordinates are modified or forced to meet.
4. **Authoritative Regression Reconciliation**: Reconciled the regression artifact states: preserved the authoritative 131,551.5 mm / 243 primitives baseline and retired the pre-decoupling 132,339.5 mm / 242 primitives state as diagnostic-only.
5. **Comprehensive Verification**: All 14 new dedicated unit tests and all 303 repository tests pass with 100% compliance. Zero production assumption audit violations exist.

---

## 1. Tolerance Decoupling & Architectural Root Cause Analysis

### A. The Architectural Offset Gap
Architectural drawings terminate partition walls and intersecting perimeter walls at the face of opposing walls:
$$\Delta_{\text{offset}} = \frac{t_{\text{opp}}}{2\sin\theta}$$
For standard 225.0 mm walls at 90°, centerlines stop $112.5$ mm short of the intersection point. Setting a raw endpoint snap threshold to 56.2 mm—intended for physical drafting noise—correctly prevented false snaps but fragmented the network into 65 single-wall disconnected components with 130 unresolved endpoints in Holdout-01.

### B. Decoupling Proposal Acceptance from Topology Rendering
In Phase 1.5E2C2R2, `WallNetworkCompleter` evaluated candidate junction evidence using:
```python
if min(d_start, d_end) <= self.junction_snap_tol_mm:
```
When `junction_snap_tol_mm` was adjusted from 250.0 mm to 56.5 mm for display rendering, candidate `WALL-WALL-GEOM-7ECCB673` (whose endpoint was ~225 mm from a seed wall) lost junction evidence. This caused candidate `WALL-WALL-GEOM-FDBFC7B9` (4,542.5 mm) to be selected instead, shifting total length from 131,551.5 mm to 132,339.5 mm.

By decoupling proposal evaluation to use `self.candidate_junction_evidence_tol_mm` (250.0 mm), wall candidate acceptance is 100% stable:
- **Holdout-01**: Exactly 65 walls, 95,798.5 mm, 153 primitives across all topology tolerances.
- **Regression Drawing**: Exactly 54 walls, 131,551.5 mm, 243 primitives across all topology tolerances.

---

## 2. Evidence-Based Virtual Junction Inference Architecture

The `VirtualJunctionReconstructor` evaluates candidate wall pairs and clusters them into architectural junctions:

```mermaid
flowchart TD
    A["Raw Wall Centerlines (stopping at wall faces)"] --> B["Physical Endpoint Snapping (<= 18.0 mm)"]
    B --> C["Physical Nodes: 130 Unresolved Endpoints"]
    A --> D["Candidate Pairings: Endpoint-Endpoint & Endpoint-Segment"]
    D --> E1["Check 1: Orientation (sin θ >= 0.20)"]
    E1 --> E2["Check 2: Forward-Facing Direction (s, r >= -15mm)"]
    E2 --> E3["Check 3: Thickness Bounds (d <= t_opp / 2sinθ + δ)"]
    E3 --> E4["Check 4: Aperture Non-Interference"]
    E4 --> E5["Check 5: Semantic Class & Quarantined Handles"]
    E5 --> F["Spatial Clustering (threshold <= 35 mm)"]
    F --> G["Resolve Junction Type: CORNER_L, T_JUNCTION, CROSS_JUNCTION"]
    G --> H["Ambiguity Audit: Assign CONFIRMED vs REVIEW_REQUIRED"]
    H --> I["Virtual Junction Nodes: 26 Accepted (Holdout-01)"]
```

### The 8 Mandatory Checks
1. **Orientation**: Evaluates $\sin\theta = |\vec{u}_1 \times \vec{u}_2| \ge 0.20$ ($\approx 11.5^\circ$). Parallel or collinear walls are rejected as `INCOMPATIBLE_PARALLEL_ORIENTATION`.
2. **Geometric Intersection**: Exact 2D intersection point computed via Cramer's rule.
3. **Thickness-Aware Bounds**: Maximum projection distance is dynamically bounded by opposing wall thickness: $d_i \le \frac{t_{\text{opp}}}{2\sin\theta} + 35.0$ mm, capped at `virtual_junction_max_extension_mm`.
4. **Forward-Facing Direction**: Extension must extend outward from the wall endpoint towards the intersection ($(P - E_i) \cdot \vec{d}_i \ge -15.0$ mm). Backward projections are rejected as `BACKWARD_FACING_INTERSECTION`.
5. **Protected Aperture Non-Interference**: Projected extension lines must not cross or penetrate within 5.0 mm of any active door or window aperture segment. Conflicted hypotheses are rejected with `PENETRATES_PROTECTED_APERTURE_<id>`.
6. **No Parallel Wall Merging**: Nearby parallel walls cannot bridge into virtual corners.
7. **Semantic Class Exclusion**: Linework bearing handles in excluded or quarantined sets is rejected as `EXCLUDED_SEMANTIC_CLASS`.
8. **Ambiguity Preservation**: Endpoints participating in multiple competing distinct junction hypotheses are preserved with `confidence_status: REVIEW_REQUIRED` and flagged as `AMBIGUOUS_COMPETING_CANDIDATES`.

---

## 3. Quantitative Evaluation & Comparative Results

### A. Holdout-01 (`input/holdout_plan_02.dxf`)

| Metric Category | Physical Topology Only (E2C2R2) | Reconstructed Virtual Topology (E2C2R3) | Net Improvement / Delta |
| :--- | :---: | :---: | :--- |
| **Completed Walls** | 65 (95,798.5 mm) | 65 (95,798.5 mm) | Invariant (100% preserved) |
| **Contributing Primitives** | 153 | 153 | Invariant (100% preserved) |
| **Connected Components** | 65 | **35** | **-30 components (46.2% reduction)** |
| **Unresolved Endpoints** | 130 | **44** | **-86 endpoints (66.2% resolved)** |
| **Accepted Virtual Nodes** | 0 | **26** | +26 authoritative virtual junctions |
| - Corners (L) | 0 | 18 | 18 room & perimeter corners |
| - T-Junctions (T) | 0 | 6 | 6 partition-into-wall junctions |
| - Cross-Junctions (4-way) | 0 | 2 | 2 multi-corridor cross intersections |
| **Rejected Hypotheses** | 0 | 8,447 | High-precision filtering |
| - Aperture Conflicts Blocked | 0 | 2,285 | Safely protected opening gaps |
| **Topology Readiness Status** | `INCOMPLETE_UNRESOLVED_CONNECTIVITY` | `RECONSTRUCTED_WITH_REVIEW_FINDINGS` | **Synthesis Ready** |

### B. Regression Drawing (`input/favour_ground_floor.dxf`)

| Metric Category | Physical Topology Only (E2C2R2) | Reconstructed Virtual Topology (E2C2R3) | Net Improvement / Delta |
| :--- | :---: | :---: | :--- |
| **Completed Walls** | 54 (131,551.5 mm) | 54 (131,551.5 mm) | Authoritative baseline preserved |
| **Contributing Primitives** | 243 | 243 | Authoritative baseline preserved |
| **Connected Components** | 54 | **30** | **-24 components (44.4% reduction)** |
| **Unresolved Endpoints** | 108 | **42** | **-66 endpoints (61.1% resolved)** |
| **Accepted Virtual Nodes** | 0 | **24** | +24 authoritative virtual junctions |
| - Corners (L) | 0 | 10 | 10 room corners |
| - T-Junctions (T) | 0 | 14 | 14 structural partition T-junctions |
| - Cross-Junctions (4-way) | 0 | 0 | 0 cross intersections |
| **Rejected Hypotheses** | 0 | 6,003 | High-precision filtering |
| - Aperture Conflicts Blocked | 0 | 1,200 | Safely protected opening gaps |
| **Topology Readiness Status** | `INCOMPLETE_UNRESOLVED_CONNECTIVITY` | `RECONSTRUCTED_WITH_REVIEW_FINDINGS` | **Synthesis Ready** |

---

## 4. Regression Artifact State Reconciliation

| Artifact State | Completed Walls | Length (mm) | Primitives | Status | Resolution |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **Authoritative State** | 54 | 131,551.5 | 243 | `AUTHORITATIVE_PRODUCTION` | Verified, stabilized, and serialized in `reports/favour_ground_floor_wall_network_completion.json`. |
| **Legacy Diagnostic State** | 54 | 132,339.5 | 242 | `DIAGNOSTIC_ONLY_PRE_DECOUPLING` | Identified as artifact of coupled proposal scoring in Phase 1.5E2C2R2; retired as diagnostic-only. |

---

## 5. Summary of 14 Focused Unit Tests

All 14 unit tests in `tests/test_virtual_junctions_and_topology_decoupling.py` pass cleanly:
1. `test_equal_thickness_perpendicular_l_corner`: Confirms perpendicular 200 mm walls form `CORNER_L`.
2. `test_partition_into_structural_t_junction`: Confirms 150 mm partition into 300 mm structural wall forms `T_JUNCTION`.
3. `test_four_way_cross_junction`: Confirms 4 converging walls form `CROSS_JUNCTION`.
4. `test_nearby_parallel_walls_not_joined`: Rejection on $\sin\theta < 0.20$ (`INCOMPATIBLE_PARALLEL_ORIENTATION`).
5. `test_semantic_exclusion_quarantined_handles`: Rejection on quarantined handle (`EXCLUDED_SEMANTIC_CLASS`).
6. `test_protected_aperture_blocking_extension`: Rejection on aperture crossing (`PENETRATES_PROTECTED_APERTURE`).
7. `test_unequal_wall_thicknesses_scaling`: Confirms bounds scale with opposing wall thickness ($t_{\text{opp}} / (2\sin\theta)$).
8. `test_non_orthogonal_45_deg_intersection`: Confirms oblique 45° corner correctly calculated and accepted.
9. `test_multidimensional_unit_normalization`: Validates unit scaling across inches, cm, metres, and feet.
10. `test_excessive_projection_distance_rejected`: Rejection on excessive projection distance.
11. `test_ambiguous_competing_candidates_review_required`: Validates ambiguous competing candidates flagged as `REVIEW_REQUIRED`.
12. `test_wall_acceptance_invariant_to_topology_snap_tolerance`: Confirms wall candidate selection is invariant to topology snap tolerance.
13. `test_fail_closed_on_unresolved_calibration`: Confirms fail-closed error on uncalibrated or unresolved input.
14. `test_cross_drawing_dependency_contamination_rejection`: Confirms audit fails closed on mismatched dependency fingerprints.

Full test suite execution: **303 passed in 23.04s**.

---

## 6. Generated Deliverables Ledger

All deliverables are generated in `reports/` and mirrored to the artifact directory:

| Deliverable Artifact | Path | Purpose |
| :--- | :--- | :--- |
| **Virtual Junction Audit (Holdout-01)** | `reports/holdout_plan_02_virtual_junction_audit.json` | Authoritative virtual node audit and 8-check evidence ledger |
| **Virtual Junction Audit (Regression)** | `reports/favour_ground_floor_virtual_junction_audit.json` | Authoritative regression virtual node audit |
| **Topology Quality Audit (Holdout-01)** | `reports/holdout_plan_02_topology_quality_audit.json` | Data-derived graph connectivity & readiness assessment |
| **Topology Quality Audit (Regression)** | `reports/favour_ground_floor_topology_quality_audit.json` | Regression graph connectivity & readiness assessment |
| **Virtual Junctions SVG (Holdout-01)** | `reports/holdout_plan_02_virtual_junctions.svg` | SVG visualization of physical walls, virtual nodes, and rejected extensions |
| **Virtual Junctions SVG (Regression)** | `reports/favour_ground_floor_virtual_junctions.svg` | Regression SVG visualization |
| **Topology Delta JSON (Holdout-01)** | `reports/holdout_plan_02_topology_tolerance_delta.json` | Physical vs virtual topology metrics across decoupled tolerances |
| **Topology Delta JSON (Regression)** | `reports/favour_ground_floor_topology_tolerance_delta.json` | Reconciles authoritative 131,551.5 mm vs legacy diagnostic 132,339.5 mm |
| **Authoritative Completion JSON** | `reports/holdout_plan_02_wall_network_completion.json` | Authoritative completion data with serialized virtual topology nodes |
| **Engine Snapshot Post-E2C2R3** | `reports/holdout_plan_02_engine_snapshot_post_e2c2r3.json` | Exact SHA-256 fingerprints of all 38 production source files |
| **Phase Report** | `reports/phase_1_5e2c2r3_virtual_junction_and_topology_decoupling_report.md` | Authoritative closure documentation |

---

## 7. Source-File Integrity & Embargo Invariant Verification

Before and after execution, file hashes were verified:

- **Holdout-01 Source**:
  - Path: `input/holdout_plan_02.dxf`
  - Expected SHA-256: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`
  - Status: **VERIFIED UNTOUCHED**
- **Regression Baseline Source**:
  - Path: `input/favour_ground_floor.dxf`
  - Expected SHA-256: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`
  - Status: **VERIFIED UNTOUCHED**
- **Plan 03 Embargo**:
  - Neither `favour plan 03.dxf` nor `favour plan 03 .dxf` was accessed, listed, hashed, opened, parsed, copied, or processed.
  - Status: **STRICT EMBARGO FULLY PRESERVED**
