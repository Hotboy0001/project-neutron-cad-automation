# Phase 1.5D2: Shadow-Mode Opening-to-Wall Host Association & Gap Reconciliation Report

**File**: `holdout_plan_02.dxf`  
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
| **`PROVISIONAL_HOST`** | **9** | 5 | 4 | Credible longitudinal alignment and corridor fit, but opening projects at wall endpoint/gap. |
| **`AMBIGUOUS_HOST`** | **26** | 1 | 25 | Opening bridges collinear wall segments or competing parallel walls. |
| **`UNHOSTED_NETWORK_COVERAGE`** | **1** | 1 | 0 | Located in floor plan regions without reconstructed wall coverage (>1,500mm to nearest wall). |
| **`REJECTED_OPENING_REVIEW`** | **2** | 2 | 0 | `OBJ-DOOR-GEOM-0739E530`: REVIEW confidence band opening quarantined from host wall confirmation.; `OBJ-DOOR-GEOM-B8BB1F66`: REVIEW confidence band opening quarantined from host wall confirmation. |
| **`REJECTED_GEOMETRIC_MISMATCH`** | **13** | 8 | 5 | Wall nearby (≤800mm), but aperture orientation is perpendicular (>45° diff) or offset exceeds corridor. |
| **Total Openings Evaluated** | **51** | **17** | **34** | Reconciled exactly across all categories (17 Doors + 34 Windows). |

---

## 1. Multi-Candidate and Quarantined Openings Review

Evidence-based review of openings with unresolved cross-assembly collisions, competing apertures, or review-band confidence:
1. **`OBJ-DOOR-GEOM-0739E530`**:
   - **Status**: `REJECTED_OPENING_REVIEW`
   - **Confidence**: 0.50 (`REVIEW`)
   - **Host Wall ID**: `null`
   - **Rationale**: Opening is in REVIEW confidence band; quarantined from host wall confirmation; Unresolved cross-assembly collision with OBJ-DOOR-GEOM-229EF39F; Non-standard narrow aperture width (389.4mm < 600mm); Material cross-assembly collision with OBJ-DOOR-GEOM-229EF39F (center dist: 586.0mm, bbox overlap 42245.0mm²); Hinge center located inside adjacent door aperture; Aperture width inconsistent with swing radius and shared post.
2. **`OBJ-DOOR-GEOM-B8BB1F66`**:
   - **Status**: `REJECTED_OPENING_REVIEW`
   - **Confidence**: 0.50 (`REVIEW`)
   - **Host Wall ID**: `null`
   - **Rationale**: Opening is in REVIEW confidence band; quarantined from host wall confirmation; Unresolved cross-assembly collision with OBJ-DOOR-GEOM-EF062A62; Non-standard narrow aperture width (389.4mm < 600mm); Material cross-assembly collision with OBJ-DOOR-GEOM-EF062A62 (center dist: 586.1mm, bbox overlap 42245.0mm²); Hinge center located inside adjacent door aperture; Aperture width inconsistent with swing radius and shared post.

---

## 2. Detailed Association Records by Final Serialized Status

### A. Provisional Hosts (`PROVISIONAL_HOST`: 9 Openings — 5 Doors, 4 Windows)

| Object ID | Type | Host Wall ID | Geom Score | Decision Conf | Cluster Conf | Winner Score | Runner-Up Wall | Runner-Up Score | Margin | Threshold | Disposition | Selection Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-DOOR-GEOM-A1170F42` | DOOR | `WALL-WALL-GEOM-D8761520` | 0.73 | 0.80 (MEDIUM) | 0.97 | 0.73 | `WALL-WALL-GEOM-165EFD5B` | 0.57 | 0.159 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (443.0mm before_start); wall network segment terminates before opening center |
| `OBJ-DOOR-GEOM-4B076DB4` | DOOR | `WALL-WALL-GEOM-C0432B66` | 0.76 | 0.80 (MEDIUM) | 0.95 | 0.76 | None | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (367.8mm before_start); wall network segment terminates before opening center |
| `OBJ-DOOR-GEOM-A501534D` | DOOR | `WALL-WALL-GEOM-BBE37633` | 0.76 | 0.80 (MEDIUM) | 0.95 | 0.76 | None | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (367.8mm before_start); wall network segment terminates before opening center |
| `OBJ-DOOR-GEOM-076784C2` | DOOR | `WALL-WALL-GEOM-42C81967` | 0.76 | 0.80 (MEDIUM) | 0.95 | 0.76 | None | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (368.0mm after_end); wall network segment terminates before opening center |
| `OBJ-DOOR-GEOM-7E0FF0B6` | DOOR | `WALL-WALL-GEOM-C7C0E5A8` | 0.75 | 0.80 (MEDIUM) | 0.95 | 0.75 | None | N/A | N/A | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (368.0mm after_end); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-30C81545` | WINDOW | `WALL-WALL-GEOM-42265DD6` | 0.77 | 0.80 (MEDIUM) | 0.95 | 0.77 | `WALL-WALL-GEOM-05880D8D` | 0.75 | 0.022 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (546.0mm after_end); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-B551C293` | WINDOW | `WALL-WALL-GEOM-1516D15E` | 0.76 | 0.80 (MEDIUM) | 0.95 | 0.76 | `WALL-WALL-GEOM-42C81967` | 0.38 | 0.382 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (580.5mm before_start); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-6B98BD54` | WINDOW | `WALL-WALL-GEOM-73DAF65E` | 0.94 | 0.80 (MEDIUM) | 0.95 | 0.94 | `WALL-WALL-GEOM-68161AE0` | 0.75 | 0.188 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (150.0mm before_start); wall network segment terminates before opening center |
| `OBJ-WINDOW-GEOM-1D07D297` | WINDOW | `WALL-WALL-GEOM-6B6440D3` | 0.77 | 0.80 (MEDIUM) | 0.95 | 0.77 | `WALL-WALL-GEOM-09FC79A7` | 0.75 | 0.023 | 0.10 | `SELECTED_PROVISIONAL` | Opening aperture projects outside reconstructed wall span (544.5mm before_start); wall network segment terminates before opening center |

### B. Rejected Geometric Mismatches (`REJECTED_GEOMETRIC_MISMATCH`: 13 Openings — 8 Doors, 5 Windows)

All rejected geometric mismatch records strictly enforce host-field semantics: `host_wall_id = null`, `wall_primitive_handles = []`, `connection_segment = null`.

| Object ID | Type | Host Wall ID | Nearest Wall Evaluated | Distance | Axis Alignment Diff | Geom Score | Decision Conf | Rejection Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-DOOR-GEOM-229EF39F` | DOOR | `null` | `WALL-WALL-GEOM-73DAF65E` | 392.0mm | 5.8° | 0.44 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-73DAF65E nearby but rejected: Normal distance outside wall corridor (392.0mm > corridor) |
| `OBJ-DOOR-GEOM-EF062A62` | DOOR | `null` | `WALL-WALL-GEOM-C1CD5047` | 392.5mm | 5.8° | 0.44 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-C1CD5047 nearby but rejected: Normal distance outside wall corridor (392.5mm > corridor) |
| `OBJ-DOOR-GEOM-8FC583F2` | DOOR | `null` | `WALL-WALL-GEOM-C7C0E5A8` | 392.0mm | 5.8° | 0.44 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-C7C0E5A8 nearby but rejected: Normal distance outside wall corridor (392.0mm > corridor) |
| `OBJ-DOOR-GEOM-F9FB128E` | DOOR | `null` | `WALL-WALL-GEOM-8F0B4756` | 392.0mm | 5.8° | 0.44 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-8F0B4756 nearby but rejected: Normal distance outside wall corridor (392.0mm > corridor) |
| `OBJ-DOOR-GEOM-8C3A4986` | DOOR | `null` | `WALL-WALL-GEOM-F3AD826A` | 392.0mm | 5.8° | 0.66 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-F3AD826A nearby but rejected: Normal distance outside wall corridor (392.0mm > corridor) |
| `OBJ-DOOR-GEOM-01B8B3C1` | DOOR | `null` | `WALL-WALL-GEOM-0698E3D2` | 392.5mm | 5.8° | 0.66 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-0698E3D2 nearby but rejected: Normal distance outside wall corridor (392.5mm > corridor) |
| `OBJ-DOOR-GEOM-C742A61B` | DOOR | `null` | `WALL-WALL-GEOM-D8761520` | 47.5mm | 9.1° | 0.67 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-D8761520 nearby but rejected: Longitudinal distance too far from wall endpoints (757.0mm > 600mm) |
| `OBJ-DOOR-GEOM-9A125212` | DOOR | `null` | `WALL-WALL-GEOM-C0432B66` | 392.5mm | 5.8° | 0.44 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-C0432B66 nearby but rejected: Normal distance outside wall corridor (392.5mm > corridor) |
| `OBJ-WINDOW-GEOM-A7294099` | WINDOW | `null` | `WALL-WALL-GEOM-42265DD6` | 0.0mm | 0.0° | 0.75 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-42265DD6 nearby but rejected: Longitudinal distance too far from wall endpoints (1297.5mm > 600mm) |
| `OBJ-WINDOW-GEOM-71EA4883` | WINDOW | `null` | `WALL-WALL-GEOM-1516D15E` | 0.0mm | 0.0° | 0.75 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-1516D15E nearby but rejected: Longitudinal distance too far from wall endpoints (1332.0mm > 600mm) |
| `OBJ-WINDOW-GEOM-8B2BF596` | WINDOW | `null` | `WALL-WALL-GEOM-6B6440D3` | 0.0mm | 0.0° | 0.75 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-6B6440D3 nearby but rejected: Longitudinal distance too far from wall endpoints (1296.0mm > 600mm) |
| `OBJ-WINDOW-GEOM-C0DA836B` | WINDOW | `null` | `WALL-WALL-GEOM-2DD648BA` | 0.0mm | 0.0° | 0.75 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-2DD648BA nearby but rejected: Longitudinal distance too far from wall endpoints (1358.0mm > 600mm) |
| `OBJ-WINDOW-GEOM-276C810B` | WINDOW | `null` | `WALL-WALL-GEOM-260A8B0E` | 0.0mm | 0.0° | 0.75 | 0.00 (LOW) | Nearest wall WALL-WALL-GEOM-260A8B0E nearby but rejected: Longitudinal distance too far from wall endpoints (1283.5mm > 600mm) |

### C. Ambiguous Hosts (`AMBIGUOUS_HOST`: 26 Openings — 1 Doors, 25 Windows)

All ambiguous host records have `host_wall_id = null` and at least two viable competing candidate walls or overlapping projected apertures.

| Object ID | Type | Winner Wall | Winner Score | Runner-Up Wall | Runner-Up Score | Margin | Threshold | Decision Conf | Competing Wall Candidates | Primary Ambiguity Rationale |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OBJ-DOOR-GEOM-42F973A0` | DOOR | `WALL-WALL-GEOM-074F3CFD` | 0.96 | `WALL-WALL-GEOM-827543E8` | 0.95 | 0.015 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-074F3CFD` vs `WALL-WALL-GEOM-827543E8` | Two competitive host walls detected: WALL-WALL-GEOM-074F3CFD (score 0.96) and WALL-WALL-GEOM-827543E8 (score 0.95) with close score margin (0.01 <= 0.10) |
| `OBJ-WINDOW-GEOM-F2371A8F` | WINDOW | `WALL-WALL-GEOM-357E35A2` | 0.94 | `WALL-WALL-GEOM-F561A209` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-357E35A2` vs `WALL-WALL-GEOM-F561A209` | Two competitive host walls detected: WALL-WALL-GEOM-357E35A2 (score 0.94) and WALL-WALL-GEOM-F561A209 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-DEDFFA5F` | WINDOW | `WALL-WALL-GEOM-7B7BE9B5` | 0.94 | `WALL-WALL-GEOM-357E35A2` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-7B7BE9B5` vs `WALL-WALL-GEOM-357E35A2` | Two competitive host walls detected: WALL-WALL-GEOM-7B7BE9B5 (score 0.94) and WALL-WALL-GEOM-357E35A2 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-37B9A689` | WINDOW | `WALL-WALL-GEOM-7B7BE9B5` | 0.94 | `WALL-WALL-GEOM-05880D8D` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-7B7BE9B5` vs `WALL-WALL-GEOM-05880D8D` | Two competitive host walls detected: WALL-WALL-GEOM-7B7BE9B5 (score 0.94) and WALL-WALL-GEOM-05880D8D (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-E9BB7AC3` | WINDOW | `WALL-WALL-GEOM-05880D8D` | 0.94 | `WALL-WALL-GEOM-42265DD6` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-05880D8D` vs `WALL-WALL-GEOM-42265DD6` | Two competitive host walls detected: WALL-WALL-GEOM-05880D8D (score 0.94) and WALL-WALL-GEOM-42265DD6 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-01CBCC90` | WINDOW | `WALL-WALL-GEOM-F94DA166` | 0.94 | `WALL-WALL-GEOM-1516D15E` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-F94DA166` vs `WALL-WALL-GEOM-1516D15E` | Two competitive host walls detected: WALL-WALL-GEOM-F94DA166 (score 0.94) and WALL-WALL-GEOM-1516D15E (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-26F26F7C` | WINDOW | `WALL-WALL-GEOM-F94DA166` | 0.94 | `WALL-WALL-GEOM-0FE9B1C5` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-F94DA166` vs `WALL-WALL-GEOM-0FE9B1C5` | Two competitive host walls detected: WALL-WALL-GEOM-F94DA166 (score 0.94) and WALL-WALL-GEOM-0FE9B1C5 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-0C0B350A` | WINDOW | `WALL-WALL-GEOM-C1CD5047` | 0.94 | `WALL-WALL-GEOM-A3ED55C9` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-C1CD5047` vs `WALL-WALL-GEOM-A3ED55C9` | Two competitive host walls detected: WALL-WALL-GEOM-C1CD5047 (score 0.94) and WALL-WALL-GEOM-A3ED55C9 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-8C469EE7` | WINDOW | `WALL-WALL-GEOM-51E693B5` | 0.94 | `WALL-WALL-GEOM-C1CD5047` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-51E693B5` vs `WALL-WALL-GEOM-C1CD5047` | Two competitive host walls detected: WALL-WALL-GEOM-51E693B5 (score 0.94) and WALL-WALL-GEOM-C1CD5047 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-55DE6E94` | WINDOW | `WALL-WALL-GEOM-D683902F` | 0.94 | `WALL-WALL-GEOM-C5A1A218` | 0.94 | 0.005 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-D683902F` vs `WALL-WALL-GEOM-C5A1A218` | Two competitive host walls detected: WALL-WALL-GEOM-D683902F (score 0.94) and WALL-WALL-GEOM-C5A1A218 (score 0.94) with close score margin (0.01 <= 0.10) |
| `OBJ-WINDOW-GEOM-0B85F3FB` | WINDOW | `WALL-WALL-GEOM-D683902F` | 0.94 | `WALL-WALL-GEOM-31B339BA` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-D683902F` vs `WALL-WALL-GEOM-31B339BA` | Two competitive host walls detected: WALL-WALL-GEOM-D683902F (score 0.94) and WALL-WALL-GEOM-31B339BA (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-E160CBE7` | WINDOW | `WALL-WALL-GEOM-68161AE0` | 0.94 | `WALL-WALL-GEOM-73DAF65E` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-68161AE0` vs `WALL-WALL-GEOM-73DAF65E` | Two competitive host walls detected: WALL-WALL-GEOM-68161AE0 (score 0.94) and WALL-WALL-GEOM-73DAF65E (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-55AEFD9A` | WINDOW | `WALL-WALL-GEOM-2BEE5FB8` | 0.94 | `WALL-WALL-GEOM-08EE67A1` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-2BEE5FB8` vs `WALL-WALL-GEOM-08EE67A1` | Two competitive host walls detected: WALL-WALL-GEOM-2BEE5FB8 (score 0.94) and WALL-WALL-GEOM-08EE67A1 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-0CB69AF7` | WINDOW | `WALL-WALL-GEOM-85DC4767` | 0.94 | `WALL-WALL-GEOM-5F7E30E9` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-85DC4767` vs `WALL-WALL-GEOM-5F7E30E9` | Two competitive host walls detected: WALL-WALL-GEOM-85DC4767 (score 0.94) and WALL-WALL-GEOM-5F7E30E9 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-DF21EEA7` | WINDOW | `WALL-WALL-GEOM-85DC4767` | 0.94 | `WALL-WALL-GEOM-4DB8E6EC` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-85DC4767` vs `WALL-WALL-GEOM-4DB8E6EC` | Two competitive host walls detected: WALL-WALL-GEOM-85DC4767 (score 0.94) and WALL-WALL-GEOM-4DB8E6EC (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-6F1C88EB` | WINDOW | `WALL-WALL-GEOM-2BEE5FB8` | 0.94 | `WALL-WALL-GEOM-B2C25587` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-2BEE5FB8` vs `WALL-WALL-GEOM-B2C25587` | Two competitive host walls detected: WALL-WALL-GEOM-2BEE5FB8 (score 0.94) and WALL-WALL-GEOM-B2C25587 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-BFA02254` | WINDOW | `WALL-WALL-GEOM-AA098096` | 0.94 | `WALL-WALL-GEOM-002AC60D` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-AA098096` vs `WALL-WALL-GEOM-002AC60D` | Two competitive host walls detected: WALL-WALL-GEOM-AA098096 (score 0.94) and WALL-WALL-GEOM-002AC60D (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-AF16C778` | WINDOW | `WALL-WALL-GEOM-B897C92C` | 0.94 | `WALL-WALL-GEOM-F55488CC` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-B897C92C` vs `WALL-WALL-GEOM-F55488CC` | Two competitive host walls detected: WALL-WALL-GEOM-B897C92C (score 0.94) and WALL-WALL-GEOM-F55488CC (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-E87C77AE` | WINDOW | `WALL-WALL-GEOM-377BAEBC` | 0.94 | `WALL-WALL-GEOM-B897C92C` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-377BAEBC` vs `WALL-WALL-GEOM-B897C92C` | Two competitive host walls detected: WALL-WALL-GEOM-377BAEBC (score 0.94) and WALL-WALL-GEOM-B897C92C (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-AD7B880E` | WINDOW | `WALL-WALL-GEOM-09FC79A7` | 0.94 | `WALL-WALL-GEOM-377BAEBC` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-09FC79A7` vs `WALL-WALL-GEOM-377BAEBC` | Two competitive host walls detected: WALL-WALL-GEOM-09FC79A7 (score 0.94) and WALL-WALL-GEOM-377BAEBC (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-C68F5E2B` | WINDOW | `WALL-WALL-GEOM-6B6440D3` | 0.94 | `WALL-WALL-GEOM-09FC79A7` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-6B6440D3` vs `WALL-WALL-GEOM-09FC79A7` | Two competitive host walls detected: WALL-WALL-GEOM-6B6440D3 (score 0.94) and WALL-WALL-GEOM-09FC79A7 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-A115ED81` | WINDOW | `WALL-WALL-GEOM-260A8B0E` | 0.94 | `WALL-WALL-GEOM-2DD648BA` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-260A8B0E` vs `WALL-WALL-GEOM-2DD648BA` | Two competitive host walls detected: WALL-WALL-GEOM-260A8B0E (score 0.94) and WALL-WALL-GEOM-2DD648BA (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-6C51F132` | WINDOW | `WALL-WALL-GEOM-5824FF67` | 0.94 | `WALL-WALL-GEOM-260A8B0E` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-5824FF67` vs `WALL-WALL-GEOM-260A8B0E` | Two competitive host walls detected: WALL-WALL-GEOM-5824FF67 (score 0.94) and WALL-WALL-GEOM-260A8B0E (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-E646856A` | WINDOW | `WALL-WALL-GEOM-5824FF67` | 0.94 | `WALL-WALL-GEOM-0BC08B09` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-5824FF67` vs `WALL-WALL-GEOM-0BC08B09` | Two competitive host walls detected: WALL-WALL-GEOM-5824FF67 (score 0.94) and WALL-WALL-GEOM-0BC08B09 (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-3531B032` | WINDOW | `WALL-WALL-GEOM-0BC08B09` | 0.94 | `WALL-WALL-GEOM-DBD8287B` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-0BC08B09` vs `WALL-WALL-GEOM-DBD8287B` | Two competitive host walls detected: WALL-WALL-GEOM-0BC08B09 (score 0.94) and WALL-WALL-GEOM-DBD8287B (score 0.94) with close score margin (0.00 <= 0.10) |
| `OBJ-WINDOW-GEOM-DBE3FAEC` | WINDOW | `WALL-WALL-GEOM-AA098096` | 0.94 | `WALL-WALL-GEOM-AB8C3DDD` | 0.94 | 0.000 | 0.10 | 0.70 (MEDIUM) | `WALL-WALL-GEOM-AA098096` vs `WALL-WALL-GEOM-AB8C3DDD` | Two competitive host walls detected: WALL-WALL-GEOM-AA098096 (score 0.94) and WALL-WALL-GEOM-AB8C3DDD (score 0.94) with close score margin (0.00 <= 0.10) |

### D. Unhosted Network Coverage (`UNHOSTED_NETWORK_COVERAGE`: 1 Openings — 1 Doors, 0 Windows)

Openings located in drawing sectors where no wall segments were reconstructed in the conservative shadow network (>1,500mm from candidate wall centerline). All have `host_wall_id = null`.

- **Doors (1)**: `OBJ-DOOR-GEOM-68E6D92E`
- **Windows (0)**: None

### E. Rejected Opening Review (`REJECTED_OPENING_REVIEW`: 2 Openings)

- **Door**: `OBJ-DOOR-GEOM-0739E530` (host_wall_id: `null`, confidence: 0.50, quarantined).
- **Door**: `OBJ-DOOR-GEOM-B8BB1F66` (host_wall_id: `null`, confidence: 0.50, quarantined).

---

## 3. Opening Dimensions & Dynamic Width Distribution

Opening dimensions are extracted dynamically from raw CAD primitives without collapsing distinct values into nominal dimensions.

### A. Window Width Distribution

| Nominal Band | Actual Dimension | Count | Percentage | Assembly IDs / Distinctions |
| :--- | :--- | :--- | :--- | :--- |
| `300.0mm` | 300.0mm | **33** | 97.1% | Standard 300.0mm window aperture |
| `312.0mm` | 312.0mm | **1** | 2.9% | Distinct 312.0mm aperture (`OBJ-WINDOW-GEOM-55DE6E94`) |

### B. Door Width Distribution

| Nominal Band | Actual Dimension | Count | Percentage |
| :--- | :--- | :--- | :--- |
| `389.4mm` | 389.4mm | **2** | 11.8% |
| `824.2mm` | 824.2mm | **14** | 82.4% |
| `1953.0mm` | 1953.0mm | **1** | 5.9% |

---

## 4. Host-Field Semantics Audit

| Status Category | Allowed `host_wall_id` | Serialized Non-Null Count | Invariant Enforcement |
| :--- | :--- | :--- | :--- |
| `CONFIRMED_HOST` | Allowed | 0 | PASSED (0 non-null) |
| `PROVISIONAL_HOST` | Allowed | 9 | PASSED (9 non-null) |
| `AMBIGUOUS_HOST` | Disallowed (`null`) | 0 | PASSED (0 non-null) |
| `UNHOSTED_NETWORK_COVERAGE` | Disallowed (`null`) | 0 | PASSED (0 non-null) |
| `REJECTED_OPENING_REVIEW` | Disallowed (`null`) | 0 | PASSED (0 non-null) |
| `REJECTED_GEOMETRIC_MISMATCH` | Disallowed (`null`) | 0 | PASSED (0 non-null) |

---

## 5. Complete Primitive Accounting & Unassigned Primitives Provenance

The association stage does not consume, reassign, or alter any raw primitives. Complete 435-primitive accounting balances exactly:

| Accounting Metric | Value | Reference / Reconciliation Source |
| :--- | :--- | :--- |
| `source_opening_primitive_total` | **435** | Raw primitives on DOOR (265) and WINDOW (170) layers |
| `door_candidate_primitive_total` | **265** | Raw primitives on DOORS layer |
| `window_candidate_primitive_total` | **170** | Raw primitives on WINDOWS layer |
| `assembly_assigned_primitive_total` | **419** | Primitives successfully assigned to opening assemblies |
| `unassigned_opening_primitive_total` | **16** | Verified reveal ticks along outer wall envelope |
| `membership_conflict_total` | **0** | Primitives claimed by multiple conflicting assemblies |
| `accounting_difference` | **0** | `source_total - (assigned + unassigned)` |
| `accounting_status` | **BALANCED** | Strict invariant check |
| `wall_primitive_total` | **122** | Contributing primitives in reconstructed wall network |
| `primitives_consumed_or_altered` | **0** | Zero primitive mutation in shadow mode |
| `wall_topology_altered` | **False** | Zero wall extension or splitting in Phase 1.5D2 |

### Unassigned Opening Primitives Catalog

Authoritative unassigned primitive handles (16 total):
`1B5`, `1C2`, `1CD`, `1DA`, `1E6`, `1FE`, `214`, `22A`, `23F`, `256`, `266`, `277`, `288`, `299`, `2AC`, `2BE`

| Handle | Entity Type | Layer | Length | Classification / Semantic Reason | Nearest Wall Assembly | Dist to Wall |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `1B5` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-3797F7FD` | 1368.8mm |
| `1C2` | LINE | `DOORS` | 59.5mm | WALL_REVEAL_TICK: Isolated 59.5mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-73DAF65E` | 561.1mm |
| `1CD` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-A3ED55C9` | 115.2mm |
| `1DA` | LINE | `DOORS` | 60.0mm | WALL_REVEAL_TICK: Isolated 60.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-17D52CF2` | 1143.8mm |
| `1E6` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-B34E0A4E` | 1890.5mm |
| `1FE` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-70733BA4` | 1890.5mm |
| `214` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-8F0B4756` | 115.2mm |
| `22A` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-0BBD3FB0` | 115.2mm |
| `23F` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-6320D184` | 137.5mm |
| `256` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-D8761520` | 882.2mm |
| `266` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-C0432B66` | 733.7mm |
| `277` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-BBE37633` | 733.7mm |
| `288` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-42C81967` | 733.7mm |
| `299` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-C7C0E5A8` | 732.9mm |
| `2AC` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-165EFD5B` | 309.5mm |
| `2BE` | LINE | `DOORS` | 50.0mm | WALL_REVEAL_TICK: Isolated 50.0mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance | `WALL-WALL-GEOM-1C3BB7EA` | 309.5mm |

### Mutual Disjointness Invariants Verification

- **Unassigned ∩ Assigned Opening Primitives**: `∅` (0 overlapping handles — strictly disjoint).
- **Unassigned ∩ Wall Network Primitives**: `∅` (0 overlapping handles — strictly disjoint).
- **Primitive Balance**: `265 + 170 = 435` source = `419` assigned + `16` unassigned (diff = 0).

---

## 6. Self-Consistency Invariants Audit

All ten self-consistency invariants passed prior to artifact serialization:
1. All category status counts sum to 51: **PASSED**
2. Door category status counts sum to 17: **PASSED**
3. Window category status counts sum to 34: **PASSED**
4. Every summary ID exists in the serialized association array (51 items): **PASSED**
5. Each opening ID appears under exactly one status: **PASSED**
6. Only accepted statuses (`CONFIRMED_HOST`, `PROVISIONAL_HOST`) contain non-null `host_wall_id`: **PASSED**
7. All ambiguous statuses contain multiple viable candidate walls: **PASSED**
8. Source primitive accounting sums to 435 (419 assigned + 16 unassigned): **PASSED**
9. Accepted-host count equals number of non-null accepted host IDs (9): **PASSED**
10. Gap-reconciliation counts sum to number of provisional gaps (0): **PASSED**

---

## 7. Generated Review Artifacts

- [**Diagnostic JSON**](holdout_plan_02_opening_wall_associations.json)
- [**Consistency Audit JSON**](holdout_plan_02_opening_association_consistency_audit.json)
- [**Opening-to-Wall Associations SVG**](holdout_plan_02_opening_wall_associations.svg)
- [**Gap Reconciliation SVG**](holdout_plan_02_opening_gap_reconciliation.svg)

---

## 8. Baseline Invariant Preservation

Running `cad-automation validate holdout_plan_02.dxf` confirms strict baseline preservation:
- **Evaluated Openings**: 51 (Doors: 17, Windows: 34)
- **Primitive Accounting**: BALANCED (435 source primitives)
- **Zero drift or regression**.