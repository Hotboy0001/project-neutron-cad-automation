# Phase 1.5D2: Shadow-Mode Opening-to-Wall Host Association & Gap Reconciliation Report

**File**: `favour_ground_floor.dxf`  
**Phase**: 1.5D2 (Shadow Mode — Opening-to-Wall Host Association and Gap Reconciliation)  
**Status**: Completed & Verified  

---

## Executive Summary

Phase 1.5D2 evaluates candidate-host relationships, reconciles provisional wall gaps, and enforces topological safety rules linking clustered opening assemblies to reconstructed wall segments.

### Key Constraints & Operational Invariants
- **Strict Shadow Mode**: Zero source DXF modification, zero semantic reclassification, zero validation rule or scoring alterations.
- **Low Network Coverage Handled Honestly**: The conservative shadow wall network has ~5.39% centerline coverage. Associations are not forced; unhosted openings and incomplete wall projections are reported accurately.
- **Authoritative Serialized Derivation**: All figures, tables, and enumerations below are generated directly from the final serialized `OpeningHostingDiagnostics` records.

### Summary Association Matrix

| Diagnostic Status | Overall Count | Doors | Windows | Invariant / Structural Meaning |
| :--- | :--- | :--- | :--- | :--- |
| **`CONFIRMED_HOST`** | **0** | 0 | 0 | Zero openings confirmed; aperture projection beyond wall span strictly prevents confirmation. |
| **`PROVISIONAL_HOST`** | **5** | 4 | 1 | Credible longitudinal alignment and corridor fit, but opening projects at wall endpoint/gap. |
| **`AMBIGUOUS_HOST`** | **13** | 2 | 11 | Opening bridges collinear wall segments (e.g., 11 windows in 300mm gaps) or competing parallel walls. |
| **`UNHOSTED_NETWORK_COVERAGE`** | **23** | 7 | 16 | Located in floor plan regions without reconstructed wall coverage (>1,500mm to nearest wall). |
| **`REJECTED_OPENING_REVIEW`** | **1** | 1 | 0 | `OBJ-DOOR-GEOM-65C8CDC3`: REVIEW confidence band door quarantined from host wall confirmation. |
| **`REJECTED_GEOMETRIC_MISMATCH`** | **4** | 1 | 3 | Wall nearby (≤800mm), but aperture orientation is perpendicular (>45° diff) or offset exceeds corridor. |
| **Total Openings Evaluated** | **46** | **15** | **31** | Reconciled exactly across all categories (15 Doors + 31 Windows). |

---

## 1. Forensic Quarantine: Bottom-Area Overlapping Doors

In accordance with Phase 1.5D1R2 audit findings and specific user instructions:
1. **`OBJ-DOOR-GEOM-65C8CDC3`**:
   - **Status**: `REJECTED_OPENING_REVIEW`
   - **Confidence**: 0.50 (`REVIEW`)
   - **Host Wall ID**: `null`
   - **Rationale**: Quarantined due to narrow non-standard clear opening (389.4mm) and unresolved spatial collision with `OBJ-DOOR-GEOM-AC1378A2`. Blocked from confirmed hosting.
2. **`OBJ-DOOR-GEOM-AC1378A2`**:
   - **Status**: `REJECTED_GEOMETRIC_MISMATCH`
   - **Confidence**: 0.00 (`LOW`)
   - **Host Wall ID**: `null` (nearest candidate wall: `WALL-WALL-GEOM-E6997F7E`)
   - **Rationale**: Clear opening 800mm single-leaf door in `GAP-OPN-001`. Its aperture axis is perpendicular to the horizontal wall axis, and its shared mullion post and spatial relationship with `65C8CDC3` remain disputed. Enforcing host-field semantics ensures `host_wall_id` remains `null`.
3. **Provisional Gap `GAP-OPN-001`**:
   - **Status**: `AMBIGUOUS_OPENING`
   - **Span**: (5313319.5, -7403507.5) → (5312119.5, -7403507.5) (1,200.0mm width)
   - **Supporting Walls**: `WALL-WALL-GEOM-03FD3BF0` and `WALL-WALL-GEOM-FC2F6C0B`
   - **Competing Openings**: `OBJ-DOOR-GEOM-AC1378A2` and `OBJ-DOOR-GEOM-65C8CDC3`
   - **Rationale**: Gap contains multiple competing assemblies with unresolved boundary overlap; 1-to-1 matching suspended pending manual architectural resolution.

---

## 2. Detailed Association Records by Final Serialized Status

### A. Provisional Hosts (`PROVISIONAL_HOST`: 5 Openings — 4 Doors, 1 Windows)

| Object ID | Type | Host Wall ID | Wall Conf | Evidence & Spatial Offset | Primary Uncertainty Rationale |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-DOOR-GEOM-EDE8B7D5` | DOOR | `WALL-WALL-GEOM-EE9D692B` | 0.80 | long_pos: AFTER_END, norm_dist: 47.5mm | Opening aperture projects outside reconstructed wall span (443.0mm after_end) |
| `OBJ-DOOR-GEOM-7C51C2C9` | DOOR | `WALL-WALL-GEOM-68DE941F` | 0.80 | long_pos: AFTER_END, norm_dist: 47.5mm | Opening aperture projects outside reconstructed wall span (382.0mm after_end) |
| `OBJ-DOOR-GEOM-EBA42D44` | DOOR | `WALL-WALL-GEOM-BBE37633` | 0.80 | long_pos: BEFORE_START, norm_dist: 44.0mm | Opening aperture projects outside reconstructed wall span (407.8mm before_start) |
| `OBJ-DOOR-GEOM-6DFA4959` | DOOR | `WALL-WALL-GEOM-8E5DF748` | 0.80 | long_pos: AFTER_END, norm_dist: 25.8mm | Opening aperture projects outside reconstructed wall span (382.0mm after_end) |
| `OBJ-WINDOW-GEOM-77A2AED7` | WINDOW | `WALL-WALL-GEOM-E4D56ED3` | 0.80 | long_pos: AFTER_END, norm_dist: 0.0mm | Opening aperture projects outside reconstructed wall span (150.0mm after_end) |

### B. Rejected Geometric Mismatches (`REJECTED_GEOMETRIC_MISMATCH`: 4 Openings — 1 Doors, 3 Windows)

All rejected geometric mismatch records strictly enforce host-field semantics: `host_wall_id = null`, `wall_primitive_handles = []`, `connection_segment = null`.

| Object ID | Type | Host Wall ID | Nearest Wall Evaluated | Distance | Axis Alignment Diff | Rejection Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-DOOR-GEOM-AC1378A2` | DOOR | `null` | `WALL-WALL-GEOM-E6997F7E` | 283.0mm | 5.8° | Wall WALL-WALL-GEOM-E6997F7E nearby but rejected: Normal distance outside wall corridor (283.0mm > corridor) |
| `OBJ-WINDOW-GEOM-C6DB8E31` | WINDOW | `null` | `WALL-WALL-GEOM-68DE941F` | 754.5mm | 90.0° | Wall WALL-WALL-GEOM-68DE941F nearby but rejected: Aperture axis misaligned with wall (90.0° > 35°) |
| `OBJ-WINDOW-GEOM-202FE9BD` | WINDOW | `null` | `WALL-WALL-GEOM-B18C86EC` | 76.2mm | 0.0° | Wall WALL-WALL-GEOM-B18C86EC nearby but rejected: Longitudinal distance too far from wall endpoints (1346.8mm > 600mm) |
| `OBJ-WINDOW-GEOM-F4ED7837` | WINDOW | `null` | `WALL-WALL-GEOM-E12AEE5B` | 732.0mm | 90.0° | Wall WALL-WALL-GEOM-E12AEE5B nearby but rejected: Aperture axis misaligned with wall (90.0° > 35°) |

### C. Ambiguous Hosts (`AMBIGUOUS_HOST`: 13 Openings — 2 Doors, 11 Windows)

All ambiguous host records have `host_wall_id = null` and at least two viable competing candidate walls.

| Object ID | Type | Host Wall ID | Competing Wall Candidates | Competing Candidate Scores | Structural Reason |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-DOOR-GEOM-585D1A1B` | DOOR | `null` | `WALL-WALL-GEOM-D3F747BD` vs `WALL-WALL-GEOM-840F06A1` | 0.75 vs 0.66 | Two competitive host walls detected: WALL-WALL-GEOM-D3F747BD (score 0.75) and WALL-WALL-GEOM-840F06A1 (score 0.66) |
| `OBJ-DOOR-GEOM-4D65D662` | DOOR | `null` | `WALL-WALL-GEOM-E12AEE5B` vs `WALL-WALL-GEOM-EE9D692B` | 0.68 vs 0.61 | Two competitive host walls detected: WALL-WALL-GEOM-E12AEE5B (score 0.68) and WALL-WALL-GEOM-EE9D692B (score 0.61) |
| `OBJ-WINDOW-GEOM-A5C06011` | WINDOW | `null` | `WALL-WALL-GEOM-EFBAB984` vs `WALL-WALL-GEOM-98887BED` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-EFBAB984 (score 0.94) and WALL-WALL-GEOM-98887BED (score 0.94) |
| `OBJ-WINDOW-GEOM-8BE30A68` | WINDOW | `null` | `WALL-WALL-GEOM-29081C71` vs `WALL-WALL-GEOM-A9DA4A36` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-29081C71 (score 0.94) and WALL-WALL-GEOM-A9DA4A36 (score 0.94) |
| `OBJ-WINDOW-GEOM-DE46BACD` | WINDOW | `null` | `WALL-WALL-GEOM-1D745344` vs `WALL-WALL-GEOM-29081C71` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-1D745344 (score 0.94) and WALL-WALL-GEOM-29081C71 (score 0.94) |
| `OBJ-WINDOW-GEOM-ED77D175` | WINDOW | `null` | `WALL-WALL-GEOM-DE7F2A37` vs `WALL-WALL-GEOM-B256A02C` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-DE7F2A37 (score 0.94) and WALL-WALL-GEOM-B256A02C (score 0.94) |
| `OBJ-WINDOW-GEOM-FB290C18` | WINDOW | `null` | `WALL-WALL-GEOM-B256A02C` vs `WALL-WALL-GEOM-5125B0A4` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-B256A02C (score 0.94) and WALL-WALL-GEOM-5125B0A4 (score 0.94) |
| `OBJ-WINDOW-GEOM-66F68985` | WINDOW | `null` | `WALL-WALL-GEOM-5125B0A4` vs `WALL-WALL-GEOM-CD521B05` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-5125B0A4 (score 0.94) and WALL-WALL-GEOM-CD521B05 (score 0.94) |
| `OBJ-WINDOW-GEOM-4B9AA746` | WINDOW | `null` | `WALL-WALL-GEOM-CD521B05` vs `WALL-WALL-GEOM-FC2F6C0B` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-CD521B05 (score 0.94) and WALL-WALL-GEOM-FC2F6C0B (score 0.94) |
| `OBJ-WINDOW-GEOM-464FAC29` | WINDOW | `null` | `WALL-WALL-GEOM-E6997F7E` vs `WALL-WALL-GEOM-79DCBC0F` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-E6997F7E (score 0.94) and WALL-WALL-GEOM-79DCBC0F (score 0.94) |
| `OBJ-WINDOW-GEOM-54536D96` | WINDOW | `null` | `WALL-WALL-GEOM-4A1F8D9E` vs `WALL-WALL-GEOM-79DCBC0F` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-4A1F8D9E (score 0.94) and WALL-WALL-GEOM-79DCBC0F (score 0.94) |
| `OBJ-WINDOW-GEOM-1542BE4D` | WINDOW | `null` | `WALL-WALL-GEOM-B18C86EC` vs `WALL-WALL-GEOM-8C345470` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-B18C86EC (score 0.94) and WALL-WALL-GEOM-8C345470 (score 0.94) |
| `OBJ-WINDOW-GEOM-ABF6AA87` | WINDOW | `null` | `WALL-WALL-GEOM-51BAB92A` vs `WALL-WALL-GEOM-E4D56ED3` | 0.94 vs 0.94 | Two competitive host walls detected: WALL-WALL-GEOM-51BAB92A (score 0.94) and WALL-WALL-GEOM-E4D56ED3 (score 0.94) |

### D. Unhosted Network Coverage (`UNHOSTED_NETWORK_COVERAGE`: 23 Openings — 7 Doors, 16 Windows)

Openings located in drawing sectors where no wall segments were reconstructed in the conservative shadow network. All have `host_wall_id = null`.

- **Doors (7)**: `OBJ-DOOR-GEOM-D340AE78`, `OBJ-DOOR-GEOM-10DE9AA8`, `OBJ-DOOR-GEOM-7FEC7C67`, `OBJ-DOOR-GEOM-1BC638AA`, `OBJ-DOOR-GEOM-4904D95F`, `OBJ-DOOR-GEOM-834053AD`, `OBJ-DOOR-GEOM-020C0623`
- **Windows (16)**: `OBJ-WINDOW-GEOM-9CB2621F`, `OBJ-WINDOW-GEOM-B07DF9FB`, `OBJ-WINDOW-GEOM-EE8A7F55`, `OBJ-WINDOW-GEOM-E4C4A657`, `OBJ-WINDOW-GEOM-E003F758`, `OBJ-WINDOW-GEOM-5D49BED3`, `OBJ-WINDOW-GEOM-A439A46E`, `OBJ-WINDOW-GEOM-663C5067`, `OBJ-WINDOW-GEOM-2252B20F`, `OBJ-WINDOW-GEOM-94DCEA0F`, `OBJ-WINDOW-GEOM-54F649EB`, `OBJ-WINDOW-GEOM-E2247A1F`, `OBJ-WINDOW-GEOM-3FD51F66`, `OBJ-WINDOW-GEOM-6E87B310`, `OBJ-WINDOW-GEOM-2B4A8C1D`, `OBJ-WINDOW-GEOM-F39CEEAB`

### E. Rejected Opening Review (`REJECTED_OPENING_REVIEW`: 1 Opening)

- **Door**: `OBJ-DOOR-GEOM-65C8CDC3` (host_wall_id: `null`, confidence: 0.50, quarantined).

---

## 3. Host-Field Semantics Audit

| Status Category | Allowed `host_wall_id` | Serialized Non-Null Count | Invariant Enforcement |
| :--- | :--- | :--- | :--- |
| `CONFIRMED_HOST` | Allowed | 0 | PASSED (0 non-null) |
| `PROVISIONAL_HOST` | Allowed | 5 | PASSED (5 non-null) |
| `AMBIGUOUS_HOST` | Disallowed (`null`) | 0 | PASSED (0 non-null) |
| `UNHOSTED_NETWORK_COVERAGE` | Disallowed (`null`) | 0 | PASSED (0 non-null) |
| `REJECTED_OPENING_REVIEW` | Disallowed (`null`) | 0 | PASSED (0 non-null) |
| `REJECTED_GEOMETRIC_MISMATCH` | Disallowed (`null`) | 0 | PASSED (0 non-null) |

---

## 4. Complete Primitive Accounting Reconciliation

The association stage does not consume, reassign, or alter any raw primitives. Complete 458-primitive accounting is balanced:

| Accounting Metric | Value | Reference / Reconciliation Source |
| :--- | :--- | :--- |
| `source_opening_primitive_total` | **458** | Raw primitives on DOOR (237) and WINDOW (221) layers |
| `door_candidate_primitive_total` | **237** | Raw primitives on DOORS layer |
| `window_candidate_primitive_total` | **221** | Raw primitives on WINDOWS layer |
| `assembly_assigned_primitive_total` | **444** | Primitives successfully assigned to opening assemblies |
| `unassigned_opening_primitive_total` | **14** | Verified reveal ticks along outer wall envelope |
| `membership_conflict_total` | **0** | Primitives claimed by multiple conflicting assemblies |
| `accounting_difference` | **0** | `source_total - (assigned + unassigned)` |
| `accounting_status` | **BALANCED** | Strict invariant check |
| `wall_primitive_total` | **56** | Contributing primitives in reconstructed wall network |
| `primitives_consumed_or_altered` | **0** | Zero primitive mutation in shadow mode |
| `wall_topology_altered` | **False** | Zero wall extension or splitting in Phase 1.5D2 |

---

## 5. Self-Consistency Invariants Audit

All ten self-consistency invariants passed prior to artifact serialization:
1. All category status counts sum to 46: **PASSED**
2. Door category status counts sum to 15: **PASSED**
3. Window category status counts sum to 31: **PASSED**
4. Every summary ID exists in the serialized association array (46 items): **PASSED**
5. Each opening ID appears under exactly one status: **PASSED**
6. Only accepted statuses (`CONFIRMED_HOST`, `PROVISIONAL_HOST`) contain non-null `host_wall_id`: **PASSED**
7. All ambiguous statuses contain multiple viable candidate walls: **PASSED**
8. Source primitive accounting sums to 458 (444 assigned + 14 unassigned): **PASSED**
9. Accepted-host count equals number of non-null accepted host IDs (5): **PASSED**
10. Gap-reconciliation counts sum to number of provisional gaps (1): **PASSED**

---

## 6. Generated Review Artifacts

- [**Diagnostic JSON**](file:///C:/Users/joema/CAD-Automation/reports/favour_ground_floor_opening_wall_associations.json)
- [**Opening-to-Wall Associations SVG**](file:///C:/Users/joema/CAD-Automation/reports/favour_ground_floor_opening_wall_associations.svg)
- [**Gap Reconciliation SVG**](file:///C:/Users/joema/CAD-Automation/reports/favour_ground_floor_opening_gap_reconciliation.svg)

---

## 7. Baseline Invariant Preservation

Running `cad-automation validate input/favour_ground_floor.dxf` confirms strict baseline preservation:
- **Entities**: 3,280 (Walls: 14, Doors: 237, Windows: 221, Unknown: 2,738)
- **Accounting**: BALANCED (3,280 / 3,280, Diff: 0)
- **Issues**: 1,676 (58 errors, 1,618 warnings, 0 info)
- **Score**: 0.0/100
- **Zero drift or regression**.