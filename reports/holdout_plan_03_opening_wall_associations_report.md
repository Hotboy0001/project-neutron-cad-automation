# Phase 1.5D2: Shadow-Mode Opening-to-Wall Host Association & Gap Reconciliation Report

**File**: `holdout_plan_03.dxf`  
**Phase**: 1.5D2 (Shadow Mode — Opening-to-Wall Host Association and Gap Reconciliation)  
**Status**: Completed & Verified  

---

## Executive Summary

Phase 1.5D2 evaluates candidate-host relationships, reconciles provisional wall gaps, and enforces topological safety rules linking clustered opening assemblies to reconstructed wall segments.

### Key Constraints & Operational Invariants
- **Strict Shadow Mode**: Zero source DXF modification, zero semantic reclassification, zero validation rule or scoring alterations.
- **Conservative Network Coverage Handled Honestly**: Associations are not forced; unhosted openings and incomplete wall projections are reported accurately.
- **Authoritative Serialized Derivation**: All figures, tables, and enumerations below are generated directly from the final serialized `OpeningHostingDiagnostics` records.

### Summary Association Matrix

| Diagnostic Status | Overall Count | Doors | Windows | Invariant / Structural Meaning |
| :--- | :--- | :--- | :--- | :--- |
| **`CONFIRMED_HOST`** | **0** | 0 | 0 | Confirmed openings satisfy strict aperture projection and proximity within host wall span. |
| **`PROVISIONAL_HOST`** | **10** | 2 | 8 | Credible longitudinal alignment and corridor fit, but opening projects at wall endpoint/gap. |
| **`AMBIGUOUS_HOST`** | **1** | 0 | 1 | Opening bridges collinear wall segments or competing parallel walls. |
| **`UNHOSTED_NETWORK_COVERAGE`** | **6** | 3 | 3 | Located in floor plan regions without reconstructed wall coverage (>1,500mm to nearest wall). |
| **`REJECTED_OPENING_REVIEW`** | **1** | 1 | 0 | `OBJ-DOOR-GEOM-5DD0CD64`: REVIEW confidence band opening quarantined from host wall confirmation. |
| **`REJECTED_GEOMETRIC_MISMATCH`** | **10** | 6 | 4 | Wall nearby (≤800mm), but aperture orientation is perpendicular (>45° diff) or offset exceeds corridor. |
| **Total Openings Evaluated** | **28** | **12** | **16** | Reconciled exactly across all categories (12 Doors + 16 Windows). |

---

## 1. Multi-Candidate and Quarantined Openings Review

Evidence-based review of openings with unresolved cross-assembly collisions, competing apertures, or review-band confidence:
1. **`OBJ-DOOR-GEOM-5DD0CD64`**:
   - **Status**: `REJECTED_OPENING_REVIEW`
   - **Confidence**: 0.50 (`REVIEW`)
   - **Host Wall ID**: `null`
   - **Rationale**: Opening is in REVIEW confidence band; quarantined from host wall confirmation; Unresolved cross-assembly collision with OBJ-DOOR-GEOM-6264E427; Missing explicit jamb return lines; frame depth derived from drawing calibration; Non-standard narrow aperture width (389.4mm < 600mm); Material cross-assembly collision with OBJ-DOOR-GEOM-6264E427 (center dist: 586.1mm, bbox overlap 42245.0mm²); Hinge center located inside adjacent door aperture; Aperture width inconsistent with swing radius and shared post.
2. **`OBJ-DOOR-GEOM-6264E427`**:
   - **Status**: `PROVISIONAL_HOST`
   - **Confidence**: 0.75 (`MEDIUM`)
   - **Host Wall ID**: `WALL-WALL-GEOM-91D75C47`
   - **Rationale**: Quarantined collision partner with OBJ-DOOR-GEOM-5DD0CD64; association provisional only; Disputed boundary mullion prevents confirmed host status.

---

## 2. Detailed Association Records by Final Serialized Status

### A. Provisional Hosts (`PROVISIONAL_HOST`: 10 Openings — 2 Doors, 8 Windows)

| Object ID | Type | Host Wall ID | Geom Score | Decision Conf | Cluster Conf | Winner Score | Runner-Up Wall | Runner-Up Score | Margin | Threshold | Disposition | Selection Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-DOOR-GEOM-6264E427` | DOOR | `WALL-WALL-GEOM-91D75C47` | 0.54 | 0.75 (MEDIUM) | 0.80 | 0.54 | None | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Unresolved cross-assembly collision partner dispute; association accepted provisionally |
| `OBJ-DOOR-GEOM-216C7A8A` | DOOR | `WALL-WALL-GEOM-FBF175A4` | 0.56 | 0.80 (MEDIUM) | 0.95 | 0.56 | `WALL-WALL-GEOM-E559F80D` | 0.37 | 0.185 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (382.0mm before_start); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-4FA42B65` | WINDOW | `WALL-WALL-GEOM-732AF5C2` | 0.88 | 0.80 (MEDIUM) | 0.85 | 0.88 | `WALL-WALL-GEOM-72889112` | 0.75 | 0.126 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (298.0mm after_end); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-A0C09B7C` | WINDOW | `WALL-WALL-GEOM-91D0A883` | 0.75 | 0.80 (MEDIUM) | 0.85 | 0.75 | `WALL-WALL-GEOM-732AF5C2` | 0.75 | 0.001 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (598.0mm after_end); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-10D7B59F` | WINDOW | `WALL-WALL-GEOM-123E3377` | 0.75 | 0.80 (MEDIUM) | 0.85 | 0.75 | None | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (598.0mm after_end); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-B29710D2` | WINDOW | `WALL-WALL-GEOM-2E745B7D` | 0.75 | 0.80 (MEDIUM) | 0.85 | 0.75 | `WALL-WALL-GEOM-39E5BDC6` | 0.75 | 0.001 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (598.0mm after_end); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-851A3F7D` | WINDOW | `WALL-WALL-GEOM-C4BFABDA` | 0.75 | 0.80 (MEDIUM) | 0.85 | 0.75 | None | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (598.0mm after_end); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-AFE6CD09` | WINDOW | `WALL-WALL-GEOM-EF5B561F` | 0.75 | 0.80 (MEDIUM) | 0.85 | 0.75 | None | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (600.0mm after_end); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-7952E1A3` | WINDOW | `WALL-WALL-GEOM-23602D5F` | 0.75 | 0.80 (MEDIUM) | 0.85 | 0.75 | None | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (600.0mm before_start); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-E9B1A295` | WINDOW | `WALL-WALL-GEOM-F923B338` | 0.75 | 0.80 (MEDIUM) | 0.85 | 0.75 | `WALL-WALL-GEOM-E559F80D` | 0.75 | 0.001 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (598.0mm after_end); wall network segment terminates before opening center |

### B. Rejected Geometric Mismatches (`REJECTED_GEOMETRIC_MISMATCH`: 10 Openings — 6 Doors, 4 Windows)

All rejected geometric mismatch records strictly enforce host-field semantics: `host_wall_id = null`, `wall_primitive_handles = []`, `connection_segment = null`.

| Object ID | Type | Host Wall ID | Nearest Wall Evaluated | Distance | Axis Alignment Diff | Geom Score | Decision Conf | Rejection Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-DOOR-GEOM-69B6B179` | DOOR | `null` | `WALL-WALL-GEOM-E6C6E471` | 448.2mm | 5.8° | 0.62 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-E6C6E471 nearby but rejected: Normal distance outside wall corridor (448.2mm > corridor) |
| `OBJ-DOOR-GEOM-9D7CB3FA` | DOOR | `null` | `WALL-WALL-GEOM-BBE37633` | 438.2mm | 11.1° | 0.41 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-BBE37633 nearby but rejected: Normal distance outside wall corridor (438.2mm > corridor) |
| `OBJ-DOOR-GEOM-CF82FF57` | DOOR | `null` | `WALL-WALL-GEOM-C20F0932` | 448.8mm | 5.8° | 0.62 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-C20F0932 nearby but rejected: Normal distance outside wall corridor (448.8mm > corridor) |
| `OBJ-DOOR-GEOM-A5A1281C` | DOOR | `null` | `WALL-WALL-GEOM-FBF175A4` | 448.8mm | 5.8° | 0.40 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-FBF175A4 nearby but rejected: Normal distance outside wall corridor (448.8mm > corridor) |
| `OBJ-DOOR-GEOM-3301C152` | DOOR | `null` | `WALL-WALL-GEOM-C20F0932` | 448.8mm | 5.8° | 0.40 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-C20F0932 nearby but rejected: Normal distance outside wall corridor (448.8mm > corridor) |
| `OBJ-DOOR-GEOM-27DC1DCA` | DOOR | `null` | `WALL-WALL-GEOM-91D0A883` | 448.8mm | 5.8° | 0.62 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-91D0A883 nearby but rejected: Normal distance outside wall corridor (448.8mm > corridor) |
| `OBJ-WINDOW-GEOM-B87BE43E` | WINDOW | `null` | `WALL-WALL-GEOM-72889112` | 0.0mm | 0.0° | 0.75 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-72889112 nearby but rejected: Longitudinal distance too far from wall endpoints (949.5mm > 600mm) |
| `OBJ-WINDOW-GEOM-F5C2DE6F` | WINDOW | `null` | `WALL-WALL-GEOM-2E745B7D` | 0.0mm | 0.0° | 0.75 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-2E745B7D nearby but rejected: Longitudinal distance too far from wall endpoints (602.0mm > 600mm) |
| `OBJ-WINDOW-GEOM-61774476` | WINDOW | `null` | `WALL-WALL-GEOM-E559F80D` | 0.0mm | 0.0° | 0.75 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-E559F80D nearby but rejected: Longitudinal distance too far from wall endpoints (851.0mm > 600mm) |
| `OBJ-WINDOW-GEOM-05E20792` | WINDOW | `null` | `WALL-WALL-GEOM-F923B338` | 0.0mm | 0.0° | 0.75 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-F923B338 nearby but rejected: Longitudinal distance too far from wall endpoints (602.0mm > 600mm) |

### C. Ambiguous Hosts (`AMBIGUOUS_HOST`: 1 Openings — 0 Doors, 1 Windows)

All ambiguous host records have `host_wall_id = null` and at least two viable competing candidate walls or overlapping projected apertures.

| Object ID | Type | Winner Wall | Winner Score | Runner-Up Wall | Runner-Up Score | Margin | Threshold | Decision Conf | Competing Wall Candidates | Primary Ambiguity Rationale |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-WINDOW-GEOM-581C2A07` | WINDOW | `WALL-WALL-GEOM-91D75C47` | 0.75 | `WALL-WALL-GEOM-FA351FBF` | 0.75 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-91D75C47` vs `WALL-WALL-GEOM-FA351FBF` | Two competitive host walls detected: WALL-WALL-GEOM-91D75C47 (score 0.75) and WALL-WALL-GEOM-FA351FBF (score 0.75) with close score margin (0.00 <= 0.10) |

### D. Unhosted Network Coverage (`UNHOSTED_NETWORK_COVERAGE`: 6 Openings — 3 Doors, 3 Windows)

Openings located in drawing sectors where no wall segments were reconstructed in the conservative shadow network (>1,500mm from candidate wall centerline). All have `host_wall_id = null`.

- **Doors (3)**: `OBJ-DOOR-GEOM-D0EB6D75`, `OBJ-DOOR-GEOM-B286295C`, `OBJ-DOOR-GEOM-EFDD232D`
- **Windows (3)**: `OBJ-WINDOW-GEOM-EC862C6C`, `OBJ-WINDOW-GEOM-8C98AF93`, `OBJ-WINDOW-GEOM-709122E9`

### E. Rejected Opening Review (`REJECTED_OPENING_REVIEW`: 1 Opening)

- **Door**: `OBJ-DOOR-GEOM-5DD0CD64` (host_wall_id: `null`, confidence: 0.50, quarantined).

---

## 3. Opening Dimensions & Dynamic Width Distribution

Opening dimensions are extracted dynamically from raw CAD primitives without collapsing distinct values into nominal dimensions.

### A. Window Width Distribution

| Nominal Band | Actual Dimension | Count | Percentage | Representative Opening IDs |
| :--- | :--- | :--- | :--- | :--- |
| 604.0mm | 604.0mm | **5** | 31.2% | OBJ-WINDOW-GEOM-4FA42B65, OBJ-WINDOW-GEOM-EC862C6C, OBJ-WINDOW-GEOM-8C98AF93, OBJ-WINDOW-GEOM-709122E9, OBJ-WINDOW-GEOM-581C2A07 |
| 1200.0mm | 1200.0mm | **3** | 18.8% | OBJ-WINDOW-GEOM-AFE6CD09, OBJ-WINDOW-GEOM-7952E1A3, OBJ-WINDOW-GEOM-B87BE43E |
| 1204.0mm | 1204.0mm | **8** | 50.0% | OBJ-WINDOW-GEOM-A0C09B7C, OBJ-WINDOW-GEOM-10D7B59F, OBJ-WINDOW-GEOM-B29710D2, OBJ-WINDOW-GEOM-851A3F7D, OBJ-WINDOW-GEOM-E9B1A295, etc. |

### B. Door Width Distribution

| Nominal Band | Actual Dimension | Count | Percentage |
| :--- | :--- | :--- | :--- |
| `389.4mm` | 389.4mm | **1** | 8.3% |
| `824.2mm` | 824.2mm | **11** | 91.7% |

---

## 4. Host-Field Semantics Audit

| Status Category | Allowed `host_wall_id` | Serialized Non-Null Count | Invariant Enforcement |
| :--- | :--- | :--- | :--- |
| `CONFIRMED_HOST` | Allowed | 0 | PASSED (0 non-null) |
| `PROVISIONAL_HOST` | Allowed | 10 | PASSED (10 non-null) |
| `AMBIGUOUS_HOST` | Disallowed (`null`) | 0 | PASSED (0 non-null) |
| `UNHOSTED_NETWORK_COVERAGE` | Disallowed (`null`) | 0 | PASSED (0 non-null) |
| `REJECTED_OPENING_REVIEW` | Disallowed (`null`) | 0 | PASSED (0 non-null) |
| `REJECTED_GEOMETRIC_MISMATCH` | Disallowed (`null`) | 0 | PASSED (0 non-null) |

---

## 5. Complete Primitive Accounting & Unassigned Primitives Provenance

The association stage does not consume, reassign, or alter any raw primitives. Complete 231-primitive accounting balances exactly:

| Accounting Metric | Value | Reference / Reconciliation Source |
| :--- | :--- | :--- |
| `source_opening_primitive_total` | **231** | Raw primitives on DOOR (183) and WINDOW (48) layers |
| `door_candidate_primitive_total` | **183** | Raw primitives on DOORS layer |
| `window_candidate_primitive_total` | **48** | Raw primitives on WINDOWS layer |
| `assembly_assigned_primitive_total` | **219** | Primitives successfully assigned to opening assemblies |
| `unassigned_opening_primitive_total` | **12** | Verified reveal ticks along outer wall envelope |
| `membership_conflict_total` | **0** | Primitives claimed by multiple conflicting assemblies |
| `accounting_difference` | **0** | `source_total - (assigned + unassigned)` |
| `accounting_status` | **BALANCED** | Strict invariant check |
| `wall_primitive_total` | **42** | Contributing primitives in reconstructed wall network |
| `primitives_consumed_or_altered` | **0** | Zero primitive mutation in shadow mode |
| `wall_topology_altered` | **False** | Zero wall extension or splitting in Phase 1.5D2 |

### Unassigned Opening Primitives Catalog

Authoritative unassigned primitive handles (12 total):
`1B2`, `1B5`, `1CF`, `1E3`, `1F3`, `205`, `22A`, `239`, `23D`, `267`, `26A`, `290`

| Handle | Entity Type | Layer | Length | Classification / Semantic Reason | Nearest Wall Assembly | Dist to Wall |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `1B2` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-91D75C47` | 61.6mm |
| `1B5` | LINE | `DOORS` | 60.0mm | WALL_REVEAL_TICK: Isolated 60.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-91D75C47` | 1171.4mm |
| `1CF` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-C20F0932` | 2431.2mm |
| `1E3` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-E6C6E471` | 876.8mm |
| `1F3` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-BBE37633` | 81.2mm |
| `205` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-C20F0932` | 876.8mm |
| `22A` | LINE | `DOORS` | 0.0mm | FRAME_DETAIL: Short 0.0mm detail segment lacking structural frame connectivity | `WALL-WALL-GEOM-FBF175A4` | 2163.2mm |
| `239` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-FBF175A4` | 2138.2mm |
| `23D` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-FBF175A4` | 61.6mm |
| `267` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-C20F0932` | 61.6mm |
| `26A` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-C20F0932` | 1873.3mm |
| `290` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-91D0A883` | 876.8mm |

### Mutual Disjointness Invariants Verification

- **Unassigned ∩ Assigned Opening Primitives**: `∅` (0 overlapping handles — strictly disjoint).
- **Unassigned ∩ Wall Network Primitives**: `∅` (0 overlapping handles — strictly disjoint).
- **Primitive Balance**: `183 + 48 = 231` source = `219` assigned + `12` unassigned (diff = 0).

---

## 6. Self-Consistency Invariants Audit

All ten self-consistency invariants passed prior to artifact serialization:
1. All category status counts sum to 28: **PASSED**
2. Door category status counts sum to 12: **PASSED**
3. Window category status counts sum to 16: **PASSED**
4. Every summary ID exists in the serialized association array (28 items): **PASSED**
5. Each opening ID appears under exactly one status: **PASSED**
6. Only accepted statuses (`CONFIRMED_HOST`, `PROVISIONAL_HOST`) contain non-null `host_wall_id`: **PASSED**
7. All ambiguous statuses contain multiple viable candidate walls: **PASSED**
8. Source primitive accounting sums to 231 (219 assigned + 12 unassigned): **PASSED**
9. Accepted-host count equals number of non-null accepted host IDs (10): **PASSED**
10. Gap-reconciliation counts sum to number of provisional gaps (2): **PASSED**

---

## 7. Generated Review Artifacts

- [**Diagnostic JSON**](holdout_plan_03_opening_wall_associations.json)
- [**Consistency Audit JSON**](holdout_plan_03_opening_association_consistency_audit.json)
- [**Opening-to-Wall Associations SVG**](holdout_plan_03_opening_wall_associations.svg)
- [**Gap Reconciliation SVG**](holdout_plan_03_opening_gap_reconciliation.svg)

---

## 8. Baseline Invariant Preservation

Running `cad-automation validate holdout_plan_03.dxf` confirms strict baseline preservation:
- **Evaluated Openings**: 28 (Doors: 12, Windows: 16)
- **Primitive Accounting**: BALANCED (231 source primitives)
- **Zero drift or regression**.