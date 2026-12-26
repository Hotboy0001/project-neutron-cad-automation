# Phase 1.5E2C2R3R1: Endpoint-Incidence Accounting & Aperture-Safe Wall Segmentation Report

**Phase**: Phase 1.5E2C2R3R1 (Strict Shadow Mode — Endpoint-Incidence Accounting & Aperture-Safe Wall Segmentation)  
**Execution Timestamp**: 2026-10-25T17:00:00Z  
**Status**: Completed, Verified & Closed (Ready for Independent Review)  
**Embargo Status**: Preserved 100% (Plan 03 completely untouched; Holdout 02 unopened)  

---

## 1. Executive Summary

Phase 1.5E2C2R3R1 resolves the final structural synthesis blockers identified in Phase 1.5E2C2R3R:
1. **Endpoint-Incidence Accounting**: Eliminated the false assumption that participating in a virtual junction resolves both ends of a wall. Added explicit per-wall `attachment_records` (`START_ENDPOINT`, `END_ENDPOINT`, `SEGMENT_INTERIOR`) to every physical and virtual node. Unresolved endpoints are computed from unique `(wall_id, "START")` and `(wall_id, "END")` identities.
2. **Aperture Conflict Closure**: Generically repaired all nine regression aperture conflicts without hardcoded IDs:
   - Demoted 3 perpendicular invalid wall proposals crossing door apertures (`WALL-WALL-GEOM-146869C6`, `WALL-WALL-GEOM-1E23A1A6`, `WALL-WALL-GEOM-B512CD82`), safely releasing their 29 primitives.
   - Segmented 2 legitimate host walls spanning collinear openings (`WALL-WALL-GEOM-F03A30E9` into 3 child spans; `WALL-WALL-GEOM-DF391AF4` into 4 child spans), removing 1,502.5 mm of opening gap intervals from centerlines.
3. **Cross-Artifact Consistency & Atomic Publication**: Unified completion JSON metrics with `VirtualJunctionReconstructor` confirmed topology. Implemented `assert_atomic_artifact_consistency(...)`, which fails closed with `ArtifactConsistencyError` on any discrepancy before artifact publication.

---

## 2. Decisive Authoritative Metrics

### 2.1 Regression Drawing (`favour_ground_floor.dxf`)

| Metric Description | Pre-R3R1 Baseline | Post-R3R1 Segmented | Delta / Evidence Rationale |
| :--- | :--- | :--- | :--- |
| **Total Completed Walls** | 54 walls | **56 walls** | -3 demoted + 5 net segmented child spans |
| **Immutable Seed Walls** | 28 walls | **28 walls** | Verbatim preservation (28,650.0 mm) |
| **Newly Accepted Walls** | 26 walls | **28 walls** | 6 High + 17 Provisional spans + 5 segmented spans |
| **Completed Centerline Length** | 131,551.5 mm | **115,883.0 mm** | -14,166.0 mm (demoted) - 1,502.5 mm (opening gaps) |
| **Unique Wall Primitives** | 243 primitives | **214 primitives** | -29 released from demotions; exact conservation |
| **Logical Parent Walls** | 0 | **2 walls** | `F03A30E9` (3 spans), `DF391AF4` (4 spans) |
| **Proper Centerline Crossings** | 3 crossings | **0 crossings** | 100% closed (`PASSED_ZERO_NEW_WALL_INTERFERENCE`) |
| **Collinear Aperture Overlaps** | 6 overlaps | **0 overlaps** | 100% closed (`PASSED_ZERO_NEW_WALL_INTERFERENCE`) |
| **Retained Seed Overlaps** | 0 overlaps | **0 overlaps** | Zero seed interference |
| **Total Physical Endpoints** | 108 | **112 endpoints** | `2 * 56 walls` |
| **Resolved Endpoints** | N/A (flawed) | **23 endpoints** | Unique `(wall_id, START/END)` attached to junctions |
| **Unresolved Endpoints** | 52 / 70 (contradictory)| **89 endpoints** | Exactly `112 - 23 = 89` |
| **Confirmed Corners (L)** | 7 / 12 (contradictory) | **7 corners** | Identical across JSON, audits, SVG |
| **Confirmed T-Junctions (T)** | 12 / 7 (contradictory) | **9 T-junctions** | Identical across JSON, audits, SVG |
| **Cross-Junctions (X)** | 0 | **0 cross-junctions**| Interior crosses resolve 0 endpoints |
| **Connected Components** | 30 / 36 (contradictory)| **40 components** | Confirmed virtual topology graph |
| **Consistency Status** | `FAILED_INVARIANTS` | **`PASSED_WITH_REVIEW_FINDINGS`** | Zero invariant failures |
| **Aggregate Synthesis Ready** | `false` (BLOCKED) | **true (SYNTHESIS_READY_WITH_REVIEW_FINDINGS)** | Ready for downstream synthesis (contains 2 non-blocking review virtual junctions) |

### 2.2 Holdout-01 Drawing (`holdout_plan_02.dxf`)

| Metric Description | Pre-R3R1 (Flawed Accounting) | Post-R3R1 (Authoritative) | Status / Disposition |
| :--- | :--- | :--- | :--- |
| **Total Completed Walls** | 65 walls | **65 walls** | Immutable seeds: 61, New: 4 |
| **Completed Centerline Length** | 95,798.5 mm | **95,798.5 mm** | Exact reconciliation |
| **Unique Wall Primitives** | 153 primitives | **153 primitives** | Seeds: 122, New: 31 |
| **New-Wall Crossings / Overlaps** | 0 / 0 | **0 / 0** | Zero new-wall aperture interference |
| **Retained Seed Overlaps** | 1 overlap | **1 overlap** | Retained immutable seed finding |
| **Total Physical Endpoints** | 130 endpoints | **130 endpoints** | `2 * 65 walls` |
| **Resolved Endpoints** | N/A | **37 endpoints** | Authoritative incidence records |
| **Unresolved Endpoints** | 58 / 88 (contradictory) | **93 endpoints** | Exactly `130 - 37 = 93` |
| **Confirmed Corners (L)** | 16 / 9 (contradictory) | **16 corners** | Exactly unified across all artifacts |
| **Confirmed T-Junctions (T)** | 5 / 12 (contradictory) | **5 T-junctions** | Exactly unified across all artifacts |
| **Cross-Junctions (X)** | 0 | **0 cross-junctions**| Verified |
| **Connected Components** | 35 / 44 (contradictory) | **44 components** | Confirmed virtual components |
| **Consistency Status** | `PASSED_WITH_REVIEW_FINDINGS`| **`PASSED_WITH_REVIEW_FINDINGS`** | 1 seed overlap retained |
| **Aggregate Synthesis Ready** | `true` | **true (SYNTHESIS_READY_WITH_REVIEW_FINDINGS)** | Ready for downstream synthesis |

---

## 3. Generic Segmentation & Demotion Evidence Ledger

### Demoted Proposals (Perpendicular Aperture Crossings)
1. `WALL-WALL-GEOM-146869C6` (length: 4,766.0 mm, primitives: 10): Crossed door `DOOR-9214D164`. Demoted; 10 primitives released to unassigned pool.
2. `WALL-WALL-GEOM-1E23A1A6` (length: 4,650.0 mm, primitives: 10): Crossed door `DOOR-32FD8AF9`. Demoted; 10 primitives released to unassigned pool.
3. `WALL-WALL-GEOM-B512CD82` (length: 4,750.0 mm, primitives: 9): Crossed door `DOOR-8BC7FD89`. Demoted; 9 primitives released to unassigned pool.

### Segmented Legitimate Host Walls (Collinear Aperture Flanking)
1. `WALL-WALL-GEOM-F03A30E9` (parent length: 11,185.0 mm, 20 primitives):
   - Spanned `WINDOW-023E28F8` (250.0 mm) and `WINDOW-5ACDB060` (250.0 mm).
   - Total opening gap length removed from centerline: 500.0 mm.
   - Child spans produced: 3 (`SPAN-01`: 4,875.0 mm, `SPAN-02`: 4,810.0 mm, `SPAN-03`: 1,000.0 mm; total: 10,685.0 mm).
2. `WALL-WALL-GEOM-DF391AF4` (parent length: 13,917.5 mm, 24 primitives):
   - Spanned `WINDOW-DCC8E490` (250.0 mm), `WINDOW-6878CE47` (502.5 mm), and `WINDOW-DCB03ED1` (250.0 mm).
   - Total opening gap length removed from centerline: 1,002.5 mm.
   - Child spans produced: 4 (`SPAN-01`: 1,000.0 mm, `SPAN-02`: 4,810.0 mm, `SPAN-03`: 4,805.0 mm, `SPAN-04`: 2,300.0 mm; total: 12,915.0 mm).

---

## 4. Verification & Testing

- **Focused R3R1 Unit Tests**: 17 tests in `tests/test_endpoint_incidence_and_wall_segmentation.py` all pass (100%).
- **Full Test Suite**: 334 tests run across the codebase, **334 passed**, 0 failed, 0 regressions.
- **Source DXF Integrity**:
  - `input/holdout_plan_02.dxf`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (UNTOUCHED)
  - `input/favour_ground_floor.dxf`: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` (UNTOUCHED)
- **Embargo Enforcement**: Neither Plan 03 DXF was opened, read, or modified; Holdout 02 remains unopened.
